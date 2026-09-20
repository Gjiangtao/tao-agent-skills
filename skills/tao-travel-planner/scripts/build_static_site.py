#!/usr/bin/env python3
"""Build a provider-neutral static travel handbook deployment bundle."""

from __future__ import annotations

import argparse
import hashlib
import importlib.util
import json
import tempfile
from datetime import datetime, timezone
from pathlib import Path
from typing import Any


SKILL_ROOT = Path(__file__).resolve().parents[1]
RENDERER_PATH = SKILL_ROOT / "scripts" / "render_handbook.py"


def load_renderer():
    spec = importlib.util.spec_from_file_location("tao_render_handbook", RENDERER_PATH)
    if spec is None or spec.loader is None:
        raise RuntimeError("cannot load handbook renderer")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def load_plan(path: Path) -> dict[str, Any]:
    with path.open("r", encoding="utf-8") as handle:
        plan = json.load(handle)
    if not isinstance(plan, dict):
        raise ValueError("plan root must be an object")
    return plan


def privacy_exposures(plan: dict[str, Any]) -> list[dict[str, Any]]:
    exposures: list[dict[str, Any]] = []
    trip = plan.get("trip") or {}
    if trip.get("start_date"):
        exposures.append({"type": "travel_dates", "label": "准确出行日期"})
    party = trip.get("party") or {}
    if party.get("size") or party.get("profiles"):
        exposures.append({"type": "party_profile", "label": "同行人数或成员类型"})
    lodging = [
        entity
        for entity in plan.get("entities") or []
        if entity.get("kind") in {"hotel", "lodging", "lodging_area"}
        and (entity.get("name") or entity.get("address"))
    ]
    if lodging:
        exposures.append({"type": "lodging_locations", "label": "住宿名称或地点", "count": len(lodging)})
    return exposures


def verify_static_html(html: str) -> None:
    unresolved = [token for token in ("__VIEW_MODEL__", "__THEME_STYLES__", "__THEME_REGISTRY__", "__INITIAL_THEME__") if token in html]
    if unresolved:
        raise ValueError(f"rendered handbook still contains placeholders: {', '.join(unresolved)}")
    lowered = html.lower()
    if "file://" in lowered or "http://localhost" in lowered or "http://127.0.0.1" in lowered:
        raise ValueError("rendered handbook contains a local-only URL")
    if "<script src=" in lowered or "<link rel=\"stylesheet\" href=" in lowered:
        raise ValueError("rendered handbook is not self-contained")


def build_static_site(plan_path: Path, output_dir: Path, theme: str = "kimi-ticket") -> dict[str, Any]:
    renderer = load_renderer()
    plan = load_plan(plan_path)
    with tempfile.TemporaryDirectory() as directory:
        staging = Path(directory)
        staged_html = staging / "index.html"
        render_result = renderer.render_handbook(plan_path, staged_html, theme)
        html = staged_html.read_text(encoding="utf-8")
        verify_static_html(html)
        digest = hashlib.sha256(html.encode("utf-8")).hexdigest()
        exposures = privacy_exposures(plan)
        manifest = {
            "schema_version": 1,
            "built_at": datetime.now(timezone.utc).isoformat(),
            "entrypoint": "index.html",
            "plan_id": render_result.get("plan_id"),
            "plan_version": render_result.get("plan_version"),
            "theme": render_result.get("theme"),
            "quality_score": render_result.get("quality_score"),
            "sha256": digest,
            "data_mode": "static_snapshot",
            "checklist_storage": "per_browser_local_storage",
            "privacy_review": {
                "required_before_public_release": bool(exposures),
                "exposures": exposures,
            },
        }
        staged_manifest = staging / "deployment.json"
        staged_manifest.write_text(json.dumps(manifest, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
        output_dir.mkdir(parents=True, exist_ok=True)
        staged_html.replace(output_dir / "index.html")
        staged_manifest.replace(output_dir / "deployment.json")
    return {"ok": True, "output": str(output_dir), **manifest}


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("plan", type=Path)
    parser.add_argument("--output-dir", type=Path, required=True)
    parser.add_argument("--theme", default="kimi-ticket")
    args = parser.parse_args()
    try:
        result = build_static_site(args.plan, args.output_dir, args.theme)
    except (OSError, ValueError, json.JSONDecodeError) as exc:
        print(json.dumps({"ok": False, "error": str(exc)}, ensure_ascii=False, indent=2))
        return 1
    print(json.dumps(result, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
