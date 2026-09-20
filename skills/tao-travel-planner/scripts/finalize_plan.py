#!/usr/bin/env python3
"""Finalize a travel-plan draft and run the deterministic quality gate."""

from __future__ import annotations

import argparse
import copy
import json
import sys
from datetime import date, datetime, timedelta, timezone
from pathlib import Path
from typing import Any

from validate_plan import DEFAULT_POLICY, DEFAULT_SCHEMA, load_json, time_to_minutes, validate_plan, value_digest


def iso_now() -> str:
    return datetime.now(timezone.utc).replace(microsecond=0).isoformat()


def fill_day_dates(plan: dict[str, Any]) -> None:
    start_value = (plan.get("trip") or {}).get("start_date")
    if not start_value:
        return
    try:
        start = date.fromisoformat(start_value)
    except (TypeError, ValueError):
        return
    for position, day in enumerate(plan.get("days") or []):
        if isinstance(day, dict) and not day.get("date"):
            day["date"] = (start + timedelta(days=position)).isoformat()


def fill_stop_durations(plan: dict[str, Any]) -> None:
    for day in plan.get("days") or []:
        if not isinstance(day, dict):
            continue
        for stop in day.get("stops") or []:
            if not isinstance(stop, dict):
                continue
            arrival = time_to_minutes(stop.get("arrival_time"))
            departure = time_to_minutes(stop.get("departure_time"))
            if arrival is not None and departure is not None and departure >= arrival:
                stop["duration_minutes"] = departure - arrival


def link_claims(plan: dict[str, Any]) -> None:
    claims = {
        item.get("id"): item
        for item in plan.get("claims") or []
        if isinstance(item, dict) and isinstance(item.get("id"), str)
    }
    claims_by_subject: dict[str, list[str]] = {}
    for claim_id, claim in claims.items():
        claims_by_subject.setdefault(str(claim.get("subject_id")), []).append(claim_id)
    for entity in plan.get("entities") or []:
        if isinstance(entity, dict) and isinstance(entity.get("id"), str):
            entity["claim_ids"] = sorted(claims_by_subject.get(entity["id"], []))

    supports_by_evidence: dict[str, list[dict[str, str]]] = {}
    for claim_id, claim in claims.items():
        for evidence_id in claim.get("evidence_ids") or []:
            supports_by_evidence.setdefault(evidence_id, []).append(
                {"claim_id": claim_id, "value_digest": value_digest(claim.get("value"))}
            )
    for evidence in plan.get("evidence") or []:
        if isinstance(evidence, dict) and isinstance(evidence.get("id"), str):
            evidence["supports"] = sorted(
                supports_by_evidence.get(evidence["id"], []), key=lambda item: item["claim_id"]
            )


def total_budget(plan: dict[str, Any]) -> None:
    categories = (plan.get("budget") or {}).get("categories") or []
    minimum = sum(float(item.get("min") or 0) for item in categories if isinstance(item, dict))
    maximum = sum(float(item.get("max") or 0) for item in categories if isinstance(item, dict))
    plan.setdefault("budget", {})["total"] = {
        "min": round(minimum, 2),
        "max": round(maximum, 2),
    }


def prepare_revision(plan: dict[str, Any], changed_at: str, increment: bool, reason: str | None) -> None:
    audit = plan.setdefault("audit", {})
    history = audit.setdefault("revision_history", [])
    if increment:
        previous_artifacts = plan.get("artifacts") or []
        if previous_artifacts:
            audit.setdefault("invalidated_artifacts", []).extend(previous_artifacts)
            plan["artifacts"] = []
        plan["plan_version"] = int(plan.get("plan_version") or 0) + 1
        history.append(
            {
                "version": plan["plan_version"],
                "changed_at": changed_at,
                "reason": reason or "更新计划",
                "revalidated": False,
            }
        )
    elif not history:
        version = int(plan.get("plan_version") or 1)
        history.append(
            {
                "version": version,
                "changed_at": changed_at,
                "reason": reason or "创建计划",
                "revalidated": False,
            }
        )
    else:
        history[-1]["revalidated"] = False


def finalize_plan(
    draft: dict[str, Any],
    schema: dict[str, Any],
    policy: dict[str, Any],
    *,
    strict: bool = False,
    increment_version: bool = False,
    revision_reason: str | None = None,
    generated_at: str | None = None,
) -> tuple[dict[str, Any], dict[str, Any]]:
    plan = copy.deepcopy(draft)
    timestamp = generated_at or iso_now()
    plan["generated_at"] = timestamp
    plan.setdefault("plan_version", 1)
    fill_day_dates(plan)
    fill_stop_durations(plan)
    link_claims(plan)
    total_budget(plan)
    prepare_revision(plan, timestamp, increment_version, revision_reason)

    audit = plan.setdefault("audit", {})
    audit["quality_state"] = "validating"
    first_report = validate_plan(plan, schema, policy, strict=strict)
    non_revision_errors = [
        item for item in first_report["errors"] if item["code"] != "REVISION_NOT_REVALIDATED"
    ]
    if not non_revision_errors and (not strict or not first_report["warnings"]):
        audit["revision_history"][-1]["revalidated"] = True
    report = validate_plan(plan, schema, policy, strict=strict)
    audit["quality_state"] = "verified" if report["passed"] and not report["warnings"] else (
        "usable_with_warnings" if report["passed"] else "blocked"
    )
    return plan, report


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("draft", type=Path)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--quality-report", type=Path, required=True)
    parser.add_argument("--schema", type=Path, default=DEFAULT_SCHEMA)
    parser.add_argument("--policy", type=Path, default=DEFAULT_POLICY)
    parser.add_argument("--strict", action="store_true")
    parser.add_argument("--increment-version", action="store_true")
    parser.add_argument("--revision-reason")
    parser.add_argument("--generated-at", help="ISO 8601 timestamp for reproducible tests")
    args = parser.parse_args()

    if args.increment_version and not args.revision_reason:
        parser.error("--increment-version requires --revision-reason")
    try:
        draft = load_json(args.draft)
        schema = load_json(args.schema)
        policy = load_json(args.policy)
    except (OSError, json.JSONDecodeError) as exc:
        print(json.dumps({"passed": False, "error": str(exc)}, ensure_ascii=False, indent=2), file=sys.stderr)
        return 2
    if not isinstance(draft, dict):
        print(json.dumps({"passed": False, "error": "plan root must be an object"}, ensure_ascii=False, indent=2), file=sys.stderr)
        return 2

    plan, report = finalize_plan(
        draft,
        schema,
        policy,
        strict=args.strict,
        increment_version=args.increment_version,
        revision_reason=args.revision_reason,
        generated_at=args.generated_at,
    )
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.quality_report.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(plan, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    args.quality_report.write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(report, ensure_ascii=False, indent=2))
    return 0 if report["passed"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
