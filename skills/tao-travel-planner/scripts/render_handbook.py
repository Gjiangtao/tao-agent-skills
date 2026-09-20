#!/usr/bin/env python3
"""Render a self-contained, themed travel handbook from a validated plan."""

from __future__ import annotations

import argparse
import importlib.util
import json
import math
import re
from collections import Counter, defaultdict
from datetime import date, timedelta
from pathlib import Path
from typing import Any


SKILL_ROOT = Path(__file__).resolve().parents[1]
TEMPLATE_PATH = SKILL_ROOT / "assets" / "handbook" / "template.html"
THEMES_ROOT = SKILL_ROOT / "assets" / "handbook" / "themes"
DEFAULT_THEME = "kimi-ticket"
THEME_ID_PATTERN = re.compile(r"^[a-z0-9]+(?:-[a-z0-9]+)*$")


def load_json(path: Path) -> Any:
    with path.open("r", encoding="utf-8") as handle:
        return json.load(handle)


def load_validator():
    path = SKILL_ROOT / "scripts" / "validate_plan.py"
    spec = importlib.util.spec_from_file_location("tao_validate_plan", path)
    if spec is None or spec.loader is None:
        raise RuntimeError("cannot load plan validator")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def validate_for_render(plan: dict[str, Any]) -> dict[str, Any]:
    validator = load_validator()
    schema = load_json(SKILL_ROOT / "schemas" / "plan.schema.json")
    policy = load_json(SKILL_ROOT / "schemas" / "quality-policy.json")
    report = validator.validate_plan(plan, schema, policy, strict=False)
    if report["errors"]:
        codes = ", ".join(item["code"] for item in report["errors"][:5])
        raise ValueError(f"plan has validation errors and cannot be rendered: {codes}")
    return report


def discover_themes() -> dict[str, dict[str, Any]]:
    themes: dict[str, dict[str, Any]] = {}
    for manifest_path in sorted(THEMES_ROOT.glob("*/theme.json")):
        manifest = load_json(manifest_path)
        theme_id = manifest.get("id")
        if not isinstance(theme_id, str) or not THEME_ID_PATTERN.fullmatch(theme_id):
            raise ValueError(f"invalid theme id in {manifest_path}")
        if manifest_path.parent.name != theme_id:
            raise ValueError(f"theme folder and id differ: {manifest_path}")
        css_path = manifest_path.parent / "theme.css"
        if not css_path.is_file():
            raise ValueError(f"theme is missing theme.css: {theme_id}")
        css = css_path.read_text(encoding="utf-8")
        if f'html[data-theme="{theme_id}"]' not in css:
            raise ValueError(f"theme CSS is not scoped to its id: {theme_id}")
        if re.search(r"@import|url\s*\(\s*['\"]?https?://|<script", css, re.IGNORECASE):
            raise ValueError(f"theme contains a remote or executable resource: {theme_id}")
        themes[theme_id] = {**manifest, "css": css}
    if DEFAULT_THEME not in themes:
        raise ValueError(f"default theme is missing: {DEFAULT_THEME}")
    return themes


def date_range_text(trip: dict[str, Any]) -> str:
    start_value = trip.get("start_date")
    days = int(trip.get("days") or 0)
    if not start_value:
        return f"{days} 天"
    start = date.fromisoformat(start_value)
    end = start + timedelta(days=max(0, days - 1))
    return f"{start:%Y.%m.%d} 至 {end:%m.%d} · {days} 天"


def format_minutes(minutes: int) -> str:
    hours, remainder = divmod(minutes, 60)
    if hours and remainder:
        return f"{hours}h {remainder:02d}m"
    if hours:
        return f"{hours}h"
    return f"{remainder}m"


def food_view_for_day(
    day: dict[str, Any],
    entities: dict[str, dict[str, Any]],
    claims_by_subject: dict[str, list[dict[str, Any]]],
    community_by_entity: dict[str, list[dict[str, Any]]],
) -> dict[str, Any]:
    """Project the optional daily food plan without inventing restaurant facts."""
    food_plan = day.get("food") or {}
    meals: list[dict[str, Any]] = []
    for meal in food_plan.get("meals", []):
        candidates: list[dict[str, Any]] = []
        for entity_id in meal.get("candidate_entity_ids", []):
            entity = entities.get(entity_id)
            if not entity:
                continue
            profile = entity.get("food_profile") or {}
            candidates.append(
                {
                    "id": entity_id,
                    "name": entity.get("name"),
                    "city": entity.get("city"),
                    "zone": entity.get("zone"),
                    "address": entity.get("address"),
                    "latitude": entity.get("latitude"),
                    "longitude": entity.get("longitude"),
                    "coordinate_system": entity.get("coordinate_system"),
                    "has_location": entity.get("latitude") is not None and entity.get("longitude") is not None,
                    "profile": profile,
                    "claims": claims_by_subject.get(entity_id, []),
                    "community_signals": community_by_entity.get(entity_id, []),
                }
            )
        meals.append(
            {
                "meal_type": meal.get("meal_type", "用餐"),
                "time": meal.get("time"),
                "zone": meal.get("zone"),
                "status": meal.get("status", "fallback"),
                "strategy": meal.get("strategy"),
                "note": meal.get("note"),
                "primary": candidates[0] if candidates else None,
                "backup": candidates[1] if len(candidates) > 1 else None,
            }
        )
    return {
        "coverage": food_plan.get("coverage", "P0"),
        "summary": food_plan.get("summary"),
        "meals": meals,
    }


def project_nodes(entities: list[dict[str, Any]], width: int = 1000, height: int = 620) -> list[dict[str, Any]]:
    if not entities:
        return []
    pad_x, pad_y = 84, 76
    latitudes = [float(item["latitude"]) for item in entities]
    longitudes = [float(item["longitude"]) for item in entities]
    mean_latitude = sum(latitudes) / len(latitudes)
    corrected_longitudes = [value * math.cos(math.radians(mean_latitude)) for value in longitudes]
    min_x, max_x = min(corrected_longitudes), max(corrected_longitudes)
    min_y, max_y = min(latitudes), max(latitudes)
    span_x = max(max_x - min_x, 0.01)
    span_y = max(max_y - min_y, 0.01)
    projected: list[dict[str, Any]] = []
    occupied: list[tuple[float, float]] = []
    for index, item in enumerate(entities):
        corrected = float(item["longitude"]) * math.cos(math.radians(mean_latitude))
        anchor_x = pad_x + (corrected - min_x) / span_x * (width - 2 * pad_x)
        anchor_y = pad_y + (max_y - float(item["latitude"])) / span_y * (height - 2 * pad_y)
        candidates = [(anchor_x, anchor_y)]
        for radius in (42, 72, 104, 136):
            for slot in range(16):
                angle = index * 1.17 + slot * (2 * math.pi / 16)
                candidates.append(
                    (
                        min(width - pad_x, max(pad_x, anchor_x + math.cos(angle) * radius)),
                        min(height - pad_y, max(pad_y, anchor_y + math.sin(angle) * radius)),
                    )
                )
        if occupied:
            distances = [
                min(math.hypot(candidate_x - prior_x, candidate_y - prior_y) for prior_x, prior_y in occupied)
                for candidate_x, candidate_y in candidates
            ]
            acceptable = next((position for position, distance in enumerate(distances) if distance >= 46), None)
            chosen = acceptable if acceptable is not None else max(range(len(candidates)), key=distances.__getitem__)
            x, y = candidates[chosen]
        else:
            x, y = anchor_x, anchor_y
        occupied.append((x, y))
        label_side = "left" if x > width * 0.76 else "right" if x < width * 0.24 else ("above" if index % 2 else "below")
        projected.append(
            {
                **item,
                "x": round(x, 2),
                "y": round(y, 2),
                "anchor_x": round(anchor_x, 2),
                "anchor_y": round(anchor_y, 2),
                "label_side": label_side,
            }
        )
    return projected


def _temperature_text(value: Any) -> str:
    if value is None:
        return "待确认"
    return f"{float(value):.1f}°C"


def _trip_mode_data(
    day_number: int,
    day: dict[str, Any],
    entities: dict[str, dict[str, Any]],
    claims_by_subject: dict[str, list[dict[str, Any]]],
    claims_by_day: dict[int, list[dict[str, Any]]],
    backups_by_id: dict[str, dict[str, Any]],
) -> dict[str, Any]:
    reminders: list[dict[str, Any]] = []
    seen_reminders: set[str] = set()
    reservation_required = False

    def add_reminder(tone: str, icon: str, text: str) -> None:
        if text and text not in seen_reminders:
            seen_reminders.add(text)
            reminders.append({"tone": tone, "icon": icon, "text": text})

    for stop in day.get("stops", []):
        entity_id = stop.get("entity_id")
        entity = entities.get(entity_id) if entity_id else None
        if not entity:
            continue
        stop_label = (stop.get("name") or "行程地点").replace("预约参观", "").replace("住宿区", "住宿").strip()
        for claim in claims_by_subject.get(entity_id, []):
            value = claim.get("value") or {}
            claim_type = claim.get("type")
            if claim_type == "reservation" and isinstance(value, dict) and value.get("required"):
                reservation_required = True
                advance = value.get("arrival_advance_minutes")
                arrival = stop.get("arrival_time")
                timing = f"，建议提前 {advance} 分钟到达" if advance else ""
                arrival_note = f"（计划 {arrival} 到达）" if arrival else ""
                suffix = "；没有官方预约票不买第三方代购。" if claim.get("status") == "verified" else "。"
                add_reminder(
                    "critical" if claim.get("status") == "verified" else "warning",
                    "!",
                    f"{stop_label}需官方预约{timing}{arrival_note}{suffix}",
                )
            elif claim_type == "opening_hours" and isinstance(value, dict) and value.get("open"):
                close = value.get("close") or ""
                last_entry = value.get("last_entry")
                hours = f"{value['open']}–{close}" if close else value["open"]
                last = f"，最后入场 {last_entry}" if last_entry else ""
                add_reminder("info", "≈", f"{stop_label}开放 {hours}{last}，出发前复核当天状态。")
        if entity.get("priority") == "optional":
            add_reminder("optional", "?", f"{stop_label}为可选项，时间或体力不足时优先取消。")

    weather_claims = claims_by_day.get(day_number) or []
    if not weather_claims and day_number > 1:
        weather_claims = claims_by_day.get(day_number - 1) or []
    for claim in weather_claims:
        if claim.get("type") != "weather" or not isinstance(claim.get("value"), dict):
            continue
        value = claim["value"]
        prefix = "今日" if claim.get("subject_id") == f"day-{day_number}" else "前一日"
        add_reminder(
            "weather",
            "☁",
            f"{prefix}{value.get('location') or '沿线'} {_temperature_text(value.get('max_c'))} / {_temperature_text(value.get('min_c'))}，备好防风保暖层与防晒。",
        )

    if not reminders:
        for backup_id in day.get("backup_ids", []):
            backup = backups_by_id.get(backup_id)
            if backup:
                add_reminder("warning", "!", backup.get("action", ""))

    checklist = [{"id": "id-carry", "label": "身份证全员携带"}]
    if reservation_required:
        checklist.append({"id": "reservation-proof", "label": "官方预约码已截图"})
    checklist.extend(
        [
            {"id": "water", "label": "饮用水与保温杯已带上"},
            {"id": "warm-layer", "label": "防风保暖层已带上"},
            {"id": "sun-protection", "label": "防晒用品已确认"},
            {"id": "vehicle", "label": "车辆检查已完成"},
        ]
    )
    reminder_priority = {"critical": 0, "warning": 1, "info": 2, "optional": 3, "weather": 4}
    reminders.sort(key=lambda item: reminder_priority.get(item["tone"], 9))
    return {"reminders": reminders, "checklist": checklist}


def build_view_model(plan: dict[str, Any], report: dict[str, Any]) -> dict[str, Any]:
    trip = plan["trip"]
    entities = {item["id"]: item for item in plan.get("entities", [])}
    media_production = plan.get("media_production") or {}
    media_days = {
        int(item["day"]): item
        for item in media_production.get("days", [])
        if isinstance(item, dict) and str(item.get("day", "")).isdigit()
    }
    backups_by_id = {item["id"]: item for item in plan.get("backups", [])}
    must_id_list = list((plan.get("constraints") or {}).get("must_go") or [])
    must_ids = set(must_id_list)
    claims_by_subject: dict[str, list[dict[str, Any]]] = defaultdict(list)
    claims_by_day: dict[int, list[dict[str, Any]]] = defaultdict(list)
    for claim in plan.get("claims", []):
        normalized_claim = {
            "subject_id": claim.get("subject_id"),
            "type": claim.get("type"),
            "value": claim.get("value"),
            "status": claim.get("status"),
            "as_of": claim.get("as_of"),
        }
        claims_by_subject[claim.get("subject_id")].append(normalized_claim)
        subject_id = claim.get("subject_id") or ""
        if subject_id.startswith("day-") and subject_id[4:].isdigit():
            claims_by_day[int(subject_id[4:])].append(normalized_claim)

    community_by_entity: dict[str, list[dict[str, Any]]] = defaultdict(list)
    for signal in plan.get("community_signals", []):
        entity_id = signal.get("entity_id")
        if entity_id:
            community_by_entity[entity_id].append(signal)

    activities_by_entity: dict[str, list[dict[str, Any]]] = defaultdict(list)
    day_cards: list[dict[str, Any]] = []
    plotted_entity_ids: list[str] = []
    plotted_seen: set[str] = set()
    segments: list[dict[str, Any]] = []
    leg_statuses: Counter[str] = Counter()

    for day in plan.get("days", []):
        day_number = int(day["day"])
        stops = day.get("stops", [])
        stop_by_id = {stop["id"]: stop for stop in stops}
        located_stops: list[dict[str, Any]] = []
        timeline_stops: list[dict[str, Any]] = []
        travel_minutes = 0
        distance_km = 0.0
        day_leg_statuses: Counter[str] = Counter()
        must_names: list[str] = []
        for stop in day.get("stops", []):
            entity_id = stop.get("entity_id")
            entity = entities.get(entity_id) if entity_id else None
            timeline_stops.append(
                {
                    "id": stop.get("id"),
                    "entity_id": entity_id,
                    "name": stop.get("name"),
                    "kind": stop.get("kind"),
                    "zone": stop.get("zone"),
                    "arrival_time": stop.get("arrival_time"),
                    "departure_time": stop.get("departure_time"),
                    "duration_minutes": stop.get("duration_minutes"),
                    "has_location": bool(
                        entity
                        and entity.get("latitude") is not None
                        and entity.get("longitude") is not None
                    ),
                }
            )
            if entity:
                if entity_id in must_ids and entity.get("name") not in must_names:
                    must_names.append(entity.get("name"))
                activities_by_entity[entity_id].append(
                    {
                        "day": day_number,
                        "date": day.get("date"),
                        "arrival_time": stop.get("arrival_time"),
                        "departure_time": stop.get("departure_time"),
                        "duration_minutes": stop.get("duration_minutes"),
                        "name": stop.get("name"),
                        "kind": stop.get("kind"),
                        "zone": stop.get("zone"),
                    }
                )
                if entity.get("latitude") is not None and entity.get("longitude") is not None:
                    located_stops.append(stop)
                    if entity_id not in plotted_seen:
                        plotted_seen.add(entity_id)
                        plotted_entity_ids.append(entity_id)
        for leg in day.get("legs", []):
            travel_minutes += int(leg.get("minutes") or 0)
            distance_km += float(leg.get("distance_km") or 0)
            leg_status = leg.get("status", "unverified")
            leg_statuses[leg_status] += 1
            day_leg_statuses[leg_status] += 1
        stop_positions = {stop["id"]: index for index, stop in enumerate(stops)}
        leg_by_pair = {(leg.get("from"), leg.get("to")): leg for leg in day.get("legs", [])}
        for from_stop, to_stop in zip(located_stops, located_stops[1:]):
            from_entity = from_stop["entity_id"]
            to_entity = to_stop["entity_id"]
            if from_entity == to_entity:
                continue
            start = stop_positions[from_stop["id"]]
            end = stop_positions[to_stop["id"]]
            bridged_legs = [
                leg_by_pair[(stops[index]["id"], stops[index + 1]["id"])]
                for index in range(start, end)
                if (stops[index]["id"], stops[index + 1]["id"]) in leg_by_pair
            ]
            statuses = {leg.get("status", "unverified") for leg in bridged_legs}
            status = "unverified" if "unverified" in statuses else ("estimated" if "estimated" in statuses else "verified")
            segments.append(
                {
                    "day": day_number,
                    "from": from_entity,
                    "to": to_entity,
                    "status": status,
                    "mode": bridged_legs[0].get("mode") if bridged_legs else "unknown",
                    "minutes": sum(int(leg.get("minutes") or 0) for leg in bridged_legs),
                    "distance_km": round(sum(float(leg.get("distance_km") or 0) for leg in bridged_legs), 1),
                    "bridges_unlocated_stops": end - start > 1,
                }
            )
        start_name = located_stops[0]["name"] if located_stops else day["stops"][0]["name"]
        end_name = located_stops[-1]["name"] if located_stops else day["stops"][-1]["name"]
        day_cards.append(
            {
                "day": day_number,
                "date": day.get("date"),
                "route": f"{start_name} → {end_name}",
                "zones": day.get("zone_focus", []),
                "travel_minutes": travel_minutes,
                "travel_text": format_minutes(travel_minutes),
                "distance_km": round(distance_km, 1),
                "status": "unverified" if any(leg.get("status") == "unverified" for leg in day.get("legs", [])) else ("estimated" if any(leg.get("status") == "estimated" for leg in day.get("legs", [])) else "verified"),
                "leg_statuses": dict(day_leg_statuses),
                "must_names": must_names,
                "pace": "long" if travel_minutes >= 420 else ("easy" if travel_minutes <= 180 else "standard"),
                "stops": timeline_stops,
                "legs": [
                    {
                        "from": leg.get("from"),
                        "to": leg.get("to"),
                        "from_name": (stop_by_id.get(leg.get("from")) or {}).get("name"),
                        "to_name": (stop_by_id.get(leg.get("to")) or {}).get("name"),
                        "mode": leg.get("mode"),
                        "minutes": int(leg.get("minutes") or 0),
                        "travel_text": format_minutes(int(leg.get("minutes") or 0)),
                        "distance_km": round(float(leg.get("distance_km") or 0), 1),
                        "status": leg.get("status", "unverified"),
                        "method": leg.get("method"),
                    }
                    for leg in day.get("legs", [])
                ],
                "backups": [
                    {
                        "id": backup_id,
                        "trigger": backups_by_id[backup_id].get("trigger"),
                        "action": backups_by_id[backup_id].get("action"),
                    }
                    for backup_id in day.get("backup_ids", [])
                    if backup_id in backups_by_id
                ],
                "food": food_view_for_day(day, entities, claims_by_subject, community_by_entity),
                "trip_mode": _trip_mode_data(
                    day_number,
                    day,
                    entities,
                    claims_by_subject,
                    claims_by_day,
                    backups_by_id,
                ),
                "shooting": media_days.get(day_number, {}),
            }
        )

    plot_entities = []
    for entity_id in plotted_entity_ids:
        entity = entities[entity_id]
        plot_entities.append(
            {
                "id": entity_id,
                "name": entity.get("name"),
                "kind": entity.get("kind"),
                "city": entity.get("city"),
                "zone": entity.get("zone"),
                "address": entity.get("address"),
                "latitude": entity.get("latitude"),
                "longitude": entity.get("longitude"),
                "coordinate_system": entity.get("coordinate_system"),
                "priority": entity.get("priority"),
                "days": sorted({item["day"] for item in activities_by_entity[entity_id]}),
                "activities": activities_by_entity[entity_id],
                "claims": claims_by_subject.get(entity_id, []),
            }
        )
    nodes = project_nodes(plot_entities)

    total_minutes = sum(item["travel_minutes"] for item in day_cards)
    total_distance = sum(item["distance_km"] for item in day_cards)
    budget_total = (plan.get("budget") or {}).get("total") or {}
    unresolved = (plan.get("audit") or {}).get("unresolved") or []
    assumptions = (plan.get("audit") or {}).get("assumptions") or []
    safety_notes = (plan.get("audit") or {}).get("safety_notes") or []
    must_names = [entities[item_id].get("name") for item_id in must_id_list if item_id in entities]
    candidate_decisions = []
    for decision in plan.get("candidate_decisions", []):
        if decision.get("disposition") == "selected":
            continue
        entity = entities.get(decision.get("entity_id"), {})
        candidate_decisions.append(
            {
                "name": entity.get("name") or decision.get("entity_id"),
                "disposition": decision.get("disposition"),
                "reasons": decision.get("reasons") or [],
            }
        )
    destination_label = " · ".join(trip.get("destinations") or [])
    title = trip.get("title") or destination_label or "旅行计划"
    return {
        "plan": {
            "id": plan.get("plan_id"),
            "version": plan.get("plan_version"),
            "generated_at": plan.get("generated_at"),
            "quality_score": report.get("score"),
            "warnings": (report.get("metrics") or {}).get("warning_codes", len(report.get("warnings", []))),
        },
        "trip": {
            "title": title,
            "route": f"{trip.get('origin') or '出发地待定'} → {destination_label}",
            "date_range": date_range_text(trip),
            "days": trip.get("days"),
            "party_size": (trip.get("party") or {}).get("size"),
            "intensity": trip.get("intensity"),
            "timezone": trip.get("timezone") or "Asia/Shanghai",
        },
        "media_production": {
            "title": media_production.get("title"),
            "format": media_production.get("format"),
            "devices": media_production.get("devices") or [],
            "global_rules": media_production.get("global_rules") or [],
            "opening": media_production.get("opening") or {},
            "ending": media_production.get("ending") or {},
        },
        "summary": {
            "distance_km": round(total_distance, 1),
            "travel_minutes": total_minutes,
            "travel_text": format_minutes(total_minutes),
            "budget_min": budget_total.get("min"),
            "budget_max": budget_total.get("max"),
            "verified_legs": leg_statuses["verified"],
            "estimated_legs": leg_statuses["estimated"],
            "unverified_legs": leg_statuses["unverified"],
            "unresolved": len(unresolved),
            "assumptions": len(assumptions),
            "must_count": len(must_names),
            "must_names": must_names,
        },
        "days": day_cards,
        "map": {"width": 1000, "height": 620, "nodes": nodes, "segments": segments},
        "details": {
            "candidate_decisions": candidate_decisions,
            "budget": plan.get("budget") or {},
            "lodging_areas": plan.get("lodging_areas") or [],
            "backups": plan.get("backups") or [],
            "packing_items": plan.get("packing_items") or [],
            "safety_notes": safety_notes,
        },
        "notices": {
            "unresolved": unresolved,
            "assumptions": assumptions,
            "caption": "行程关系示意图，仅表达地点空间关系和路线先后；不是街道级导航地图。",
        },
    }


def render_handbook(plan_path: Path, output_path: Path, theme_id: str = DEFAULT_THEME) -> dict[str, Any]:
    plan = load_json(plan_path)
    if not isinstance(plan, dict):
        raise ValueError("plan root must be an object")
    report = validate_for_render(plan)
    themes = discover_themes()
    if theme_id not in themes:
        theme_id = DEFAULT_THEME
    view_model = build_view_model(plan, report)
    ordered_themes = sorted(themes.values(), key=lambda item: (int(item.get("order", 999)), item["id"]))
    theme_registry = [
        {key: value for key, value in theme.items() if key != "css"}
        for theme in ordered_themes
    ]
    styles = "\n\n".join(theme["css"] for theme in themes.values())
    template = TEMPLATE_PATH.read_text(encoding="utf-8")
    payload = json.dumps(view_model, ensure_ascii=False, separators=(",", ":")).replace("</", "<\\/")
    registry_payload = json.dumps(theme_registry, ensure_ascii=False, separators=(",", ":")).replace("</", "<\\/")
    rendered = (
        template.replace("__THEME_STYLES__", styles)
        .replace("__INITIAL_THEME__", theme_id)
        .replace("__VIEW_MODEL__", payload)
        .replace("__THEME_REGISTRY__", registry_payload)
    )
    output_path.parent.mkdir(parents=True, exist_ok=True)
    output_path.write_text(rendered, encoding="utf-8")
    return {
        "output": str(output_path),
        "plan_id": plan.get("plan_id"),
        "plan_version": plan.get("plan_version"),
        "theme": theme_id,
        "themes": [item["id"] for item in theme_registry],
        "nodes": len(view_model["map"]["nodes"]),
        "segments": len(view_model["map"]["segments"]),
        "quality_score": report.get("score"),
    }


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("plan", type=Path)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--theme", default=DEFAULT_THEME)
    args = parser.parse_args()
    try:
        result = render_handbook(args.plan, args.output, args.theme)
    except (OSError, ValueError, json.JSONDecodeError) as exc:
        print(json.dumps({"ok": False, "error": str(exc)}, ensure_ascii=False, indent=2))
        return 1
    print(json.dumps({"ok": True, **result}, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
