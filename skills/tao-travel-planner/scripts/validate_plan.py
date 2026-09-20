#!/usr/bin/env python3
"""Dependency-free structural and semantic validator for travel plans."""

from __future__ import annotations

import argparse
import hashlib
import json
import re
import sys
from collections import Counter, defaultdict
from datetime import datetime, timezone
from pathlib import Path
from typing import Any
from urllib.parse import urlparse


SKILL_ROOT = Path(__file__).resolve().parents[1]
DEFAULT_SCHEMA = SKILL_ROOT / "schemas" / "plan.schema.json"
DEFAULT_POLICY = SKILL_ROOT / "schemas" / "quality-policy.json"


def load_json(path: Path) -> Any:
    with path.open("r", encoding="utf-8") as handle:
        return json.load(handle)


def canonical_json(value: Any) -> str:
    return json.dumps(value, ensure_ascii=False, sort_keys=True, separators=(",", ":"))


def value_digest(value: Any) -> str:
    payload = canonical_json(value).encode("utf-8")
    return "sha256:" + hashlib.sha256(payload).hexdigest()


def finding(code: str, severity: str, message: str, path: str, details: Any = None) -> dict[str, Any]:
    item: dict[str, Any] = {"code": code, "severity": severity, "message": message, "path": path}
    if details is not None:
        item["details"] = details
    return item


def parse_datetime(value: Any) -> datetime | None:
    if not isinstance(value, str) or not value:
        return None
    try:
        parsed = datetime.fromisoformat(value.replace("Z", "+00:00"))
    except ValueError:
        return None
    if parsed.tzinfo is None:
        return None
    return parsed.astimezone(timezone.utc)


def time_to_minutes(value: Any) -> int | None:
    if not isinstance(value, str) or not re.fullmatch(r"(?:[01]\d|2[0-3]):[0-5]\d", value):
        return None
    hour, minute = value.split(":")
    return int(hour) * 60 + int(minute)


def format_valid(value: Any, name: str) -> bool:
    if not isinstance(value, str):
        return False
    if name == "date-time":
        return parse_datetime(value) is not None
    if name == "date":
        try:
            datetime.strptime(value, "%Y-%m-%d")
            return True
        except ValueError:
            return False
    if name == "time":
        return time_to_minutes(value) is not None
    if name == "uri":
        parsed = urlparse(value)
        return parsed.scheme in {"http", "https"} and bool(parsed.netloc)
    return True


def resolve_ref(root: dict[str, Any], reference: str) -> dict[str, Any]:
    if not reference.startswith("#/"):
        raise ValueError(f"unsupported schema reference: {reference}")
    current: Any = root
    for token in reference[2:].split("/"):
        current = current[token.replace("~1", "/").replace("~0", "~")]
    if not isinstance(current, dict):
        raise ValueError(f"schema reference is not an object: {reference}")
    return current


def type_matches(value: Any, expected: str) -> bool:
    checks = {
        "object": lambda item: isinstance(item, dict),
        "array": lambda item: isinstance(item, list),
        "string": lambda item: isinstance(item, str),
        "integer": lambda item: isinstance(item, int) and not isinstance(item, bool),
        "number": lambda item: isinstance(item, (int, float)) and not isinstance(item, bool),
        "boolean": lambda item: isinstance(item, bool),
        "null": lambda item: item is None,
    }
    return checks.get(expected, lambda _item: True)(value)


def validate_schema(instance: Any, schema: dict[str, Any], root: dict[str, Any], path: str = "$") -> list[dict[str, Any]]:
    errors: list[dict[str, Any]] = []
    if "$ref" in schema:
        return validate_schema(instance, resolve_ref(root, schema["$ref"]), root, path)

    expected = schema.get("type")
    if expected is not None:
        allowed = expected if isinstance(expected, list) else [expected]
        if not any(type_matches(instance, item) for item in allowed):
            return [finding("SCHEMA_TYPE", "error", f"expected type {allowed}", path)]

    if "const" in schema and instance != schema["const"]:
        errors.append(finding("SCHEMA_CONST", "error", f"must equal {schema['const']!r}", path))
    if "enum" in schema and instance not in schema["enum"]:
        errors.append(finding("SCHEMA_ENUM", "error", f"must be one of {schema['enum']!r}", path))

    if isinstance(instance, str):
        if len(instance) < int(schema.get("minLength", 0)):
            errors.append(finding("SCHEMA_MIN_LENGTH", "error", "string is too short", path))
        if schema.get("pattern") and not re.search(schema["pattern"], instance):
            errors.append(finding("SCHEMA_PATTERN", "error", "string does not match required pattern", path))
        if schema.get("format") and not format_valid(instance, schema["format"]):
            errors.append(finding("SCHEMA_FORMAT", "error", f"invalid {schema['format']}", path))

    if isinstance(instance, (int, float)) and not isinstance(instance, bool):
        if "minimum" in schema and instance < schema["minimum"]:
            errors.append(finding("SCHEMA_MINIMUM", "error", f"must be >= {schema['minimum']}", path))
        if "maximum" in schema and instance > schema["maximum"]:
            errors.append(finding("SCHEMA_MAXIMUM", "error", f"must be <= {schema['maximum']}", path))

    if isinstance(instance, list):
        if len(instance) < int(schema.get("minItems", 0)):
            errors.append(finding("SCHEMA_MIN_ITEMS", "error", "array has too few items", path))
        if schema.get("uniqueItems"):
            values = [canonical_json(item) for item in instance]
            if len(values) != len(set(values)):
                errors.append(finding("SCHEMA_UNIQUE_ITEMS", "error", "array items must be unique", path))
        if isinstance(schema.get("items"), dict):
            for index, item in enumerate(instance):
                errors.extend(validate_schema(item, schema["items"], root, f"{path}[{index}]"))

    if isinstance(instance, dict):
        for key in schema.get("required", []):
            if key not in instance:
                errors.append(finding("SCHEMA_REQUIRED", "error", f"missing required property: {key}", f"{path}.{key}"))
        properties = schema.get("properties", {})
        for key, value in instance.items():
            if key in properties:
                errors.extend(validate_schema(value, properties[key], root, f"{path}.{key}"))
            elif schema.get("additionalProperties") is False:
                errors.append(finding("SCHEMA_ADDITIONAL_PROPERTY", "error", f"unexpected property: {key}", f"{path}.{key}"))
    return errors


def unique_index(items: Any, collection_path: str) -> tuple[dict[str, dict[str, Any]], list[dict[str, Any]]]:
    index: dict[str, dict[str, Any]] = {}
    findings: list[dict[str, Any]] = []
    if not isinstance(items, list):
        return index, findings
    for position, item in enumerate(items):
        if not isinstance(item, dict) or not isinstance(item.get("id"), str):
            continue
        item_id = item["id"]
        if item_id in index:
            findings.append(finding("ID_DUPLICATE", "error", f"duplicate id: {item_id}", f"{collection_path}[{position}].id"))
        else:
            index[item_id] = item
    return index, findings


SENSITIVE_KEYS = {
    "api_key",
    "apikey",
    "access_token",
    "refresh_token",
    "token",
    "cookie",
    "cookies",
    "passport_number",
    "id_number",
    "identity_number",
    "bank_card",
    "booking_code",
    "verification_code",
    "order_number",
}


def check_sensitive_fields(value: Any, path: str = "$") -> list[dict[str, Any]]:
    findings: list[dict[str, Any]] = []
    if isinstance(value, dict):
        for key, child in value.items():
            child_path = f"{path}.{key}"
            normalized = re.sub(r"[^a-z0-9]+", "_", key.lower()).strip("_")
            if normalized in SENSITIVE_KEYS:
                findings.append(finding("SECURITY_SENSITIVE_FIELD", "error", f"sensitive field is not allowed: {key}", child_path))
            findings.extend(check_sensitive_fields(child, child_path))
    elif isinstance(value, list):
        for index, child in enumerate(value):
            findings.extend(check_sensitive_fields(child, f"{path}[{index}]"))
    return findings


def check_capabilities(plan: dict[str, Any]) -> tuple[list[dict[str, Any]], dict[str, Any]]:
    findings: list[dict[str, Any]] = []
    seen: set[str] = set()
    statuses = Counter()
    for position, item in enumerate(plan.get("capability_checks") or []):
        if not isinstance(item, dict):
            continue
        capability = item.get("capability")
        status = item.get("status")
        statuses[status] += 1
        if capability in seen:
            findings.append(finding("CAPABILITY_DUPLICATE", "error", f"duplicate capability check: {capability}", f"$.capability_checks[{position}]"))
        seen.add(capability)
        if status == "unavailable":
            findings.append(finding("CAPABILITY_UNAVAILABLE", "warning", f"capability is unavailable: {capability}", f"$.capability_checks[{position}]"))
        elif status == "degraded":
            findings.append(finding("CAPABILITY_DEGRADED", "warning", f"capability is degraded: {capability}", f"$.capability_checks[{position}]"))
    return findings, {"capability_statuses": dict(statuses)}


def check_constraints(plan: dict[str, Any], entities: dict[str, dict[str, Any]]) -> tuple[list[dict[str, Any]], dict[str, Any]]:
    findings: list[dict[str, Any]] = []
    constraints = plan.get("constraints") or {}
    must_go = set(constraints.get("must_go") or [])
    excluded = set(constraints.get("exclude") or [])
    overlap = sorted(must_go & excluded)
    if overlap:
        findings.append(finding("CONSTRAINT_CONFLICT", "error", "items appear in both must_go and exclude", "$.constraints", overlap))

    scheduled = {
        stop.get("entity_id")
        for day in plan.get("days") or []
        if isinstance(day, dict)
        for stop in day.get("stops") or []
        if isinstance(stop, dict) and stop.get("entity_id")
    }
    for entity_id in sorted(must_go - scheduled):
        findings.append(finding("CONSTRAINT_MUST_GO_MISSING", "error", f"must-go entity is not scheduled: {entity_id}", "$.constraints.must_go"))
    for entity_id in sorted(excluded & scheduled):
        findings.append(finding("CONSTRAINT_EXCLUDED_SCHEDULED", "error", f"excluded entity is scheduled: {entity_id}", "$.constraints.exclude"))
    for label, values in (("must_go", must_go), ("exclude", excluded)):
        for entity_id in sorted(values):
            if entity_id not in entities:
                findings.append(finding("CONSTRAINT_UNKNOWN_ENTITY", "error", f"{label} references unknown entity: {entity_id}", f"$.constraints.{label}"))
    return findings, {"scheduled_entities": len(scheduled), "must_go": len(must_go), "excluded": len(excluded)}


def check_candidate_decisions(plan: dict[str, Any], entities: dict[str, dict[str, Any]]) -> tuple[list[dict[str, Any]], dict[str, Any]]:
    findings: list[dict[str, Any]] = []
    decisions: dict[str, dict[str, Any]] = {}
    for position, item in enumerate(plan.get("candidate_decisions") or []):
        if not isinstance(item, dict):
            continue
        path = f"$.candidate_decisions[{position}]"
        entity_id = item.get("entity_id")
        if entity_id in decisions:
            findings.append(finding("CANDIDATE_DECISION_DUPLICATE", "error", f"duplicate candidate decision: {entity_id}", path))
        elif isinstance(entity_id, str):
            decisions[entity_id] = item
        if entity_id not in entities:
            findings.append(finding("CANDIDATE_UNKNOWN_ENTITY", "error", f"candidate decision references unknown entity: {entity_id}", path))
        for alternative_id in item.get("alternative_entity_ids") or []:
            if alternative_id not in entities:
                findings.append(finding("CANDIDATE_UNKNOWN_ALTERNATIVE", "error", f"unknown alternative entity: {alternative_id}", path))

    for entity_id in sorted(set(entities) - set(decisions)):
        findings.append(finding("CANDIDATE_DECISION_MISSING", "error", f"entity lacks a candidate decision: {entity_id}", "$.candidate_decisions"))

    scheduled = {
        stop.get("entity_id")
        for day in plan.get("days") or []
        if isinstance(day, dict)
        for stop in day.get("stops") or []
        if isinstance(stop, dict) and stop.get("entity_id")
    }
    must_go = set((plan.get("constraints") or {}).get("must_go") or [])
    excluded = set((plan.get("constraints") or {}).get("exclude") or [])
    for entity_id, item in decisions.items():
        disposition = item.get("disposition")
        path = f"$.candidate_decisions[{entity_id}]"
        if entity_id in scheduled and disposition != "selected":
            findings.append(finding("CANDIDATE_SCHEDULED_NOT_SELECTED", "error", "scheduled entity must be selected", path))
        if entity_id in must_go and disposition != "selected":
            findings.append(finding("CANDIDATE_MUST_GO_REJECTED", "error", "must-go entity must be selected", path))
        if entity_id in excluded and disposition == "selected":
            findings.append(finding("CANDIDATE_EXCLUDED_SELECTED", "error", "excluded entity cannot be selected", path))
    return findings, {
        "candidate_decisions": len(decisions),
        "selected_candidates": sum(item.get("disposition") == "selected" for item in decisions.values()),
        "rejected_candidates": sum(item.get("disposition") == "rejected" for item in decisions.values()),
        "reference_only_candidates": sum(item.get("disposition") == "reference_only" for item in decisions.values()),
    }


def check_spatial_model(plan: dict[str, Any], entities: dict[str, dict[str, Any]]) -> tuple[list[dict[str, Any]], dict[str, Any]]:
    findings: list[dict[str, Any]] = []
    located = 0
    selected = {
        item.get("entity_id")
        for item in plan.get("candidate_decisions") or []
        if isinstance(item, dict) and item.get("disposition") == "selected"
    }
    for entity_id in sorted(selected):
        entity = entities.get(entity_id)
        if not entity:
            continue
        latitude, longitude = entity.get("latitude"), entity.get("longitude")
        if (latitude is None) != (longitude is None):
            findings.append(finding("SPATIAL_PARTIAL_COORDINATES", "error", "latitude and longitude must be provided together", f"$.entities[{entity_id}]"))
        elif latitude is None:
            findings.append(finding("SPATIAL_COORDINATES_MISSING", "warning", "selected entity has no coordinates", f"$.entities[{entity_id}]"))
        else:
            located += 1

    for position, day in enumerate(plan.get("days") or []):
        if not isinstance(day, dict):
            continue
        declared = set(day.get("zone_focus") or [])
        actual = {
            stop.get("zone")
            for stop in day.get("stops") or []
            if isinstance(stop, dict) and stop.get("kind") not in {"hub", "hotel", "meal", "rest"} and stop.get("zone")
        }
        missing = sorted(actual - declared)
        if missing:
            findings.append(finding("SPATIAL_ZONE_FOCUS_MISMATCH", "error", "day zone_focus omits scheduled zones", f"$.days[{position}].zone_focus", missing))
    return findings, {"selected_entities_with_coordinates": located}


def check_days(plan: dict[str, Any], entities: dict[str, dict[str, Any]], evidence_ids: set[str], policy: dict[str, Any]) -> tuple[list[dict[str, Any]], dict[str, Any]]:
    findings: list[dict[str, Any]] = []
    totals = {"visit_minutes": 0, "travel_minutes": 0, "estimated_legs": 0, "attraction_stops": 0}
    days = plan.get("days") or []
    declared_days = (plan.get("trip") or {}).get("days")
    if isinstance(declared_days, int) and declared_days != len(days):
        findings.append(finding("SCHEDULE_DAY_COUNT", "error", "trip.days does not match days length", "$.trip.days"))
    expected_numbers = list(range(1, len(days) + 1))
    actual_numbers = [day.get("day") for day in days if isinstance(day, dict)]
    if actual_numbers != expected_numbers:
        findings.append(finding("SCHEDULE_DAY_ORDER", "error", "day numbers must be sequential", "$.days"))

    intensity = (plan.get("trip") or {}).get("intensity", "normal")
    limits = (policy.get("intensity_limits") or {}).get(intensity, {})
    all_stop_ids: set[str] = set()
    backup_ids = {item.get("id") for item in plan.get("backups") or [] if isinstance(item, dict)}

    for day_position, day in enumerate(days):
        if not isinstance(day, dict):
            continue
        path = f"$.days[{day_position}]"
        stops = day.get("stops") or []
        legs = day.get("legs") or []
        stop_index: dict[str, dict[str, Any]] = {}
        visit_minutes = 0
        attraction_stops = 0
        day_start: int | None = None
        day_end: int | None = None

        for stop_position, stop in enumerate(stops):
            if not isinstance(stop, dict):
                continue
            stop_path = f"{path}.stops[{stop_position}]"
            stop_id = stop.get("id")
            if stop_id in all_stop_ids:
                findings.append(finding("SCHEDULE_DUPLICATE_STOP_ID", "error", f"duplicate stop id: {stop_id}", stop_path))
            if isinstance(stop_id, str):
                all_stop_ids.add(stop_id)
                stop_index[stop_id] = stop
            entity_id = stop.get("entity_id")
            if entity_id and entity_id not in entities:
                findings.append(finding("SCHEDULE_UNKNOWN_ENTITY", "error", f"stop references unknown entity: {entity_id}", stop_path))

            arrival = time_to_minutes(stop.get("arrival_time"))
            departure = time_to_minutes(stop.get("departure_time"))
            if arrival is not None and departure is not None:
                if departure < arrival:
                    findings.append(finding("SCHEDULE_NEGATIVE_DURATION", "error", "departure is before arrival", stop_path))
                else:
                    actual = departure - arrival
                    declared = stop.get("duration_minutes")
                    if isinstance(declared, int) and abs(actual - declared) > 10:
                        findings.append(finding("SCHEDULE_DURATION_MISMATCH", "warning", "declared duration differs from clock time by more than 10 minutes", stop_path))
                    day_start = arrival if day_start is None else min(day_start, arrival)
                    day_end = departure if day_end is None else max(day_end, departure)
            if stop.get("kind") == "attraction":
                attraction_stops += 1
                visit_minutes += int(stop.get("duration_minutes") or 0)
                entity = entities.get(entity_id) if entity_id else None
                if entity and entity.get("outdoor") and not (set(stop.get("backup_ids") or []) | set(day.get("backup_ids") or [])):
                    findings.append(finding("BACKUP_OUTDOOR_MISSING", "warning", "outdoor attraction has no linked backup", stop_path))
            for backup_id in stop.get("backup_ids") or []:
                if backup_id not in backup_ids:
                    findings.append(finding("BACKUP_UNKNOWN", "error", f"unknown backup id: {backup_id}", f"{stop_path}.backup_ids"))

            if stop_position:
                previous = stops[stop_position - 1]
                previous_departure = time_to_minutes(previous.get("departure_time")) if isinstance(previous, dict) else None
                if previous_departure is not None and arrival is not None and arrival < previous_departure:
                    findings.append(finding("SCHEDULE_TIME_ORDER", "error", "stop begins before the previous stop ends", stop_path))

        for backup_id in day.get("backup_ids") or []:
            if backup_id not in backup_ids:
                findings.append(finding("BACKUP_UNKNOWN", "error", f"unknown backup id: {backup_id}", f"{path}.backup_ids"))

        for position in range(len(stops) - 1):
            current = stops[position]
            following = stops[position + 1]
            if not isinstance(current, dict) or not isinstance(following, dict):
                continue
            matches = [leg for leg in legs if isinstance(leg, dict) and leg.get("from") == current.get("id") and leg.get("to") == following.get("id")]
            if not matches:
                findings.append(finding("ROUTE_LEG_MISSING", "error", "consecutive stops have no connecting leg", f"{path}.legs", {"from": current.get("id"), "to": following.get("id")}))
                continue
            departure = time_to_minutes(current.get("departure_time"))
            arrival = time_to_minutes(following.get("arrival_time"))
            if departure is not None and arrival is not None and int(matches[0].get("minutes") or 0) > arrival - departure:
                findings.append(finding("ROUTE_TIME_DOES_NOT_FIT", "error", "travel time exceeds the gap between stops", f"{path}.legs"))

        travel_minutes = 0
        estimated_legs = 0
        for leg_position, leg in enumerate(legs):
            if not isinstance(leg, dict):
                continue
            leg_path = f"{path}.legs[{leg_position}]"
            if leg.get("from") not in stop_index or leg.get("to") not in stop_index:
                findings.append(finding("ROUTE_UNKNOWN_STOP", "error", "leg references a stop outside the day", leg_path))
            travel_minutes += int(leg.get("minutes") or 0)
            status = leg.get("status")
            if status == "verified" and not leg.get("evidence_ids"):
                findings.append(finding("ROUTE_VERIFIED_WITHOUT_EVIDENCE", "error", "verified route leg needs evidence", leg_path))
            if status == "estimated":
                estimated_legs += 1
                if not leg.get("method"):
                    findings.append(finding("ROUTE_ESTIMATE_METHOD_REQUIRED", "error", "estimated route leg needs a method", leg_path))
                findings.append(finding("ROUTE_ESTIMATED", "warning", "route leg is estimated", leg_path))
            if status == "unverified":
                findings.append(finding("ROUTE_UNVERIFIED", "warning", "route leg is unverified", leg_path))
            for evidence_id in leg.get("evidence_ids") or []:
                if evidence_id not in evidence_ids:
                    findings.append(finding("ROUTE_EVIDENCE_NOT_FOUND", "error", f"unknown evidence id: {evidence_id}", leg_path))

        zone_sequence: list[str] = []
        for stop in stops:
            if not isinstance(stop, dict) or stop.get("kind") in {"hub", "hotel", "meal", "rest"}:
                continue
            zone = stop.get("zone")
            if zone and (not zone_sequence or zone_sequence[-1] != zone):
                zone_sequence.append(zone)
        if len(zone_sequence) != len(set(zone_sequence)):
            findings.append(finding("ROUTE_BACKTRACK", "error", "day returns to a previously visited zone", f"{path}.stops", zone_sequence))
        if max(0, len(zone_sequence) - 1) > 1:
            findings.append(finding("ROUTE_ZONE_TRANSITIONS", "warning", "day changes zones more than once", f"{path}.stops", zone_sequence))

        if visit_minutes > int(limits.get("visit_minutes", 10**9)):
            findings.append(finding("INTENSITY_VISIT_LIMIT", "warning", "visit time exceeds intensity guideline", path))
        transport_mode = (plan.get("trip") or {}).get("transport_mode")
        if transport_mode == "self_drive":
            travel_limit = int((policy.get("self_drive_daily_minutes") or {}).get(intensity, 10**9))
        else:
            travel_limit = int(limits.get("travel_minutes", 10**9))
        if travel_minutes > travel_limit:
            findings.append(finding("INTENSITY_TRAVEL_LIMIT", "warning", "travel time exceeds intensity guideline", path))
        single_drive_limit = int(policy.get("maximum_single_drive_minutes", 10**9))
        if any(
            isinstance(leg, dict)
            and leg.get("mode") == "self_drive"
            and int(leg.get("minutes") or 0) > single_drive_limit
            for leg in legs
        ):
            findings.append(finding("INTENSITY_SINGLE_DRIVE_LIMIT", "warning", "a continuous driving leg exceeds the break guideline", f"{path}.legs"))
        if attraction_stops > int(limits.get("attraction_stops", 10**9)):
            findings.append(finding("INTENSITY_STOP_LIMIT", "warning", "attraction count exceeds intensity guideline", path))
        if day_start is not None and day_end is not None and day_end - day_start >= 360 and not any(isinstance(stop, dict) and stop.get("kind") == "meal" for stop in stops):
            findings.append(finding("SCHEDULE_MEAL_MISSING", "warning", "long day has no meal stop", f"{path}.stops"))

        totals["visit_minutes"] += visit_minutes
        totals["travel_minutes"] += travel_minutes
        totals["estimated_legs"] += estimated_legs
        totals["attraction_stops"] += attraction_stops
    return findings, totals


def check_risk_coverage(plan: dict[str, Any], entities: dict[str, dict[str, Any]]) -> tuple[list[dict[str, Any]], dict[str, Any]]:
    findings: list[dict[str, Any]] = []
    claims = [item for item in plan.get("claims") or [] if isinstance(item, dict)]
    backups = [item for item in plan.get("backups") or [] if isinstance(item, dict)]
    profiles = set(((plan.get("trip") or {}).get("party") or {}).get("profiles") or [])
    higher_risk_profiles = {"older_adult", "child", "pregnant", "limited_mobility", "high_altitude_sensitive"}
    if profiles & higher_risk_profiles:
        safety_notes = (plan.get("audit") or {}).get("safety_notes") or []
        if not safety_notes:
            findings.append(finding("SAFETY_PARTY_GUIDANCE_MISSING", "error", "higher-risk party needs explicit safety guidance", "$.audit.safety_notes"))
        if not any(item.get("trigger") == "fatigue" for item in backups):
            findings.append(finding("BACKUP_FATIGUE_MISSING", "warning", "higher-risk party needs a fatigue fallback", "$.backups"))

    outdoor_days = []
    for day in plan.get("days") or []:
        if not isinstance(day, dict):
            continue
        outdoor = any(
            isinstance(stop, dict)
            and stop.get("entity_id") in entities
            and entities[stop["entity_id"]].get("outdoor")
            for stop in day.get("stops") or []
        )
        if outdoor:
            outdoor_days.append(day)
            day_date = day.get("date")
            has_weather = any(
                claim.get("type") == "weather"
                and (claim.get("applicable_date") == day_date or claim.get("subject_id") == f"day-{day.get('day')}")
                for claim in claims
            )
            if not has_weather:
                findings.append(finding("WEATHER_COVERAGE_MISSING", "warning", "outdoor day lacks a dated weather claim", f"$.days[{day.get('day')}]"))
    return findings, {"outdoor_days": len(outdoor_days), "higher_risk_profiles": sorted(profiles & higher_risk_profiles)}


def check_revision(plan: dict[str, Any]) -> tuple[list[dict[str, Any]], dict[str, Any]]:
    findings: list[dict[str, Any]] = []
    version = plan.get("plan_version")
    history = (plan.get("audit") or {}).get("revision_history") or []
    versions = [item.get("version") for item in history if isinstance(item, dict)]
    if not history:
        findings.append(finding("REVISION_HISTORY_MISSING", "error", "revision history is required", "$.audit.revision_history"))
    elif versions != list(range(1, int(version or 0) + 1)):
        findings.append(finding("REVISION_HISTORY_INVALID", "error", "revision history must cover every plan version in order", "$.audit.revision_history", versions))
    elif not history[-1].get("revalidated"):
        findings.append(finding("REVISION_NOT_REVALIDATED", "error", "current plan version has not been revalidated", "$.audit.revision_history"))
    return findings, {"revision_entries": len(history)}


def check_evidence(plan: dict[str, Any], policy: dict[str, Any], entities: dict[str, dict[str, Any]]) -> tuple[list[dict[str, Any]], dict[str, Any]]:
    findings: list[dict[str, Any]] = []
    claims, claim_findings = unique_index(plan.get("claims"), "$.claims")
    evidence, evidence_findings = unique_index(plan.get("evidence"), "$.evidence")
    findings.extend(claim_findings + evidence_findings)
    generated_at = parse_datetime(plan.get("generated_at"))
    critical = set(policy.get("critical_claim_types") or [])
    non_estimable = set(policy.get("non_estimable_claim_types") or [])
    allowed_by_type = policy.get("allowed_source_types_by_claim") or {}
    max_ages = policy.get("max_evidence_age_days") or {}

    support_index: dict[str, list[tuple[dict[str, Any], dict[str, Any]]]] = defaultdict(list)
    for evidence_item in evidence.values():
        accessed = parse_datetime(evidence_item.get("accessed_at"))
        if generated_at and accessed and accessed > generated_at:
            findings.append(finding("EVIDENCE_FUTURE", "error", "evidence was accessed after plan generation", "$.evidence"))
        for support in evidence_item.get("supports") or []:
            if not isinstance(support, dict):
                continue
            claim_id = support.get("claim_id")
            if claim_id not in claims:
                findings.append(finding("EVIDENCE_UNKNOWN_CLAIM", "error", f"evidence supports unknown claim: {claim_id}", "$.evidence"))
            support_index[claim_id].append((evidence_item, support))

    verified = 0
    for claim_id, claim in claims.items():
        claim_type = claim.get("type", "other")
        status = claim.get("status")
        path = f"$.claims[{claim_id}]"
        if claim_type in critical and not claim.get("as_of"):
            findings.append(finding("EVIDENCE_AS_OF_REQUIRED", "error", "critical claim needs as_of", path))
        if status == "estimated" and not claim.get("method"):
            findings.append(finding("EVIDENCE_ESTIMATE_METHOD_REQUIRED", "error", "estimated claim needs a method", path))
        if status == "estimated" and claim_type in non_estimable:
            findings.append(finding("EVIDENCE_CLAIM_NOT_ESTIMABLE", "error", f"{claim_type} cannot be treated as an estimate", path))
        if status == "user_provided" and claim_type in critical:
            findings.append(finding("EVIDENCE_USER_PROVIDED_DYNAMIC", "warning", "user-provided dynamic fact still needs external verification", path))
        if status in {"unverified", "conflicting"} and claim_type in critical:
            findings.append(finding("EVIDENCE_CRITICAL_NOT_VERIFIED", "warning", f"critical claim status is {status}", path))
        if status != "verified":
            continue
        verified += 1
        evidence_ids = claim.get("evidence_ids") or []
        if not evidence_ids:
            findings.append(finding("EVIDENCE_REQUIRED", "error", "verified claim has no evidence", path))
            continue
        expected_digest = value_digest(claim.get("value"))
        matching_sources: list[dict[str, Any]] = []
        for evidence_id in evidence_ids:
            source = evidence.get(evidence_id)
            if source is None:
                findings.append(finding("EVIDENCE_SOURCE_NOT_FOUND", "error", f"unknown evidence id: {evidence_id}", path))
                continue
            supports = [pair for pair in support_index.get(claim_id, []) if pair[0].get("id") == evidence_id]
            if not supports:
                findings.append(finding("EVIDENCE_BACKLINK_MISSING", "error", "evidence does not link back to claim", path))
                continue
            matching_sources.append(source)
            if not any(pair[1].get("value_digest") == expected_digest for pair in supports):
                findings.append(finding("EVIDENCE_VALUE_MISMATCH", "error", "evidence digest does not match claim value", path))
            accessed = parse_datetime(source.get("accessed_at"))
            max_age = max_ages.get(claim_type, max_ages.get("other"))
            if generated_at and accessed and max_age is not None:
                age_days = (generated_at - accessed).total_seconds() / 86400
                if age_days > float(max_age):
                    severity = "error" if claim_type in {"closure_status", "weather"} else "warning"
                    findings.append(finding("EVIDENCE_STALE", severity, f"evidence is {age_days:.1f} days old", path, {"maximum_days": max_age}))
        allowed = set(allowed_by_type.get(claim_type) or [])
        if allowed and matching_sources and not any(source.get("source_type") in allowed for source in matching_sources):
            findings.append(finding("EVIDENCE_AUTHORITY_LOW", "error", "claim lacks an allowed authoritative source", path, sorted(allowed)))

    grouped: dict[tuple[Any, Any], set[str]] = defaultdict(set)
    for claim in claims.values():
        if claim.get("status") == "verified":
            grouped[(claim.get("subject_id"), claim.get("type"))].add(canonical_json(claim.get("value")))
    for key, values in grouped.items():
        if len(values) > 1:
            findings.append(finding("EVIDENCE_CONFLICT", "error", "conflicting verified claims", "$.claims", {"subject_id": key[0], "type": key[1]}))

    scheduled_attractions = {
        stop.get("entity_id")
        for day in plan.get("days") or []
        if isinstance(day, dict)
        for stop in day.get("stops") or []
        if isinstance(stop, dict)
        and stop.get("kind") == "attraction"
        and stop.get("entity_id") in entities
    }
    claims_by_subject: dict[str, set[str]] = defaultdict(set)
    for claim in claims.values():
        claims_by_subject[claim.get("subject_id")].add(claim.get("type"))
    required = set(policy.get("required_claims_per_scheduled_attraction") or [])
    for entity_id in sorted(scheduled_attractions):
        missing = sorted(required - claims_by_subject.get(entity_id, set()))
        if missing:
            findings.append(finding("EVIDENCE_COVERAGE_MISSING", "error", "scheduled attraction lacks required claims", "$.claims", {"entity_id": entity_id, "missing": missing}))

    return findings, {"claims": len(claims), "verified_claims": verified, "evidence_sources": len(evidence)}


def check_budget(plan: dict[str, Any], policy: dict[str, Any]) -> tuple[list[dict[str, Any]], dict[str, Any]]:
    findings: list[dict[str, Any]] = []
    budget = plan.get("budget") or {}
    categories = budget.get("categories") or []
    names = [item.get("name") for item in categories if isinstance(item, dict)]
    for name, count in Counter(names).items():
        if count > 1:
            findings.append(finding("BUDGET_DUPLICATE_CATEGORY", "error", f"duplicate budget category: {name}", "$.budget.categories"))
    missing = sorted(set(policy.get("required_budget_categories") or []) - set(names))
    if missing:
        findings.append(finding("BUDGET_CATEGORY_MISSING", "error", "required budget categories are missing", "$.budget.categories", missing))
    minimum = 0.0
    maximum = 0.0
    for position, item in enumerate(categories):
        if not isinstance(item, dict):
            continue
        low, high = item.get("min"), item.get("max")
        if isinstance(low, (int, float)) and isinstance(high, (int, float)):
            if low > high:
                findings.append(finding("BUDGET_RANGE_REVERSED", "error", "minimum exceeds maximum", f"$.budget.categories[{position}]"))
            minimum += float(low)
            maximum += float(high)
    total = budget.get("total") or {}
    if isinstance(total.get("min"), (int, float)) and abs(float(total["min"]) - minimum) > 0.01:
        findings.append(finding("BUDGET_TOTAL_MISMATCH", "error", "total minimum does not equal category sum", "$.budget.total.min", minimum))
    if isinstance(total.get("max"), (int, float)) and abs(float(total["max"]) - maximum) > 0.01:
        findings.append(finding("BUDGET_TOTAL_MISMATCH", "error", "total maximum does not equal category sum", "$.budget.total.max", maximum))
    contingency = next((item for item in categories if isinstance(item, dict) and item.get("name") == "contingency"), None)
    if contingency:
        base = minimum - float(contingency.get("min") or 0)
        required = base * float(policy.get("minimum_contingency_ratio", 0.1))
        if float(contingency.get("min") or 0) + 0.01 < required:
            findings.append(finding("BUDGET_CONTINGENCY_LOW", "warning", "contingency is below policy ratio", "$.budget.categories", {"required_min": round(required, 2)}))
    ceiling = (plan.get("constraints") or {}).get("budget_ceiling")
    if isinstance(ceiling, (int, float)) and minimum > float(ceiling):
        findings.append(finding("BUDGET_CEILING_EXCEEDED", "error", "minimum budget exceeds user ceiling", "$.constraints.budget_ceiling"))
    return findings, {"budget_min": minimum, "budget_max": maximum}


def check_return(plan: dict[str, Any], policy: dict[str, Any]) -> tuple[list[dict[str, Any]], dict[str, Any]]:
    findings: list[dict[str, Any]] = []
    return_plan = (plan.get("audit") or {}).get("return_plan")
    if not return_plan:
        findings.append(finding("RETURN_DETAILS_MISSING", "warning", "return details were not provided", "$.audit.return_plan"))
        return findings, {"return_buffer_minutes": None}
    departure = time_to_minutes(return_plan.get("departure_time"))
    final_end = time_to_minutes(return_plan.get("final_activity_end"))
    if departure is None or final_end is None:
        return findings, {"return_buffer_minutes": None}
    if departure < final_end:
        departure += 1440
    remaining = departure - final_end - int(return_plan.get("final_leg_minutes") or 0) - int(return_plan.get("luggage_pickup_minutes") or 0)
    kind = return_plan.get("transport_kind", "other")
    policy_min = (policy.get("minimum_return_buffer_minutes") or {}).get(kind, (policy.get("minimum_return_buffer_minutes") or {}).get("default", 90))
    required = max(int(return_plan.get("required_buffer_minutes") or 0), int(policy_min))
    if remaining < required:
        findings.append(finding("RETURN_BUFFER_LOW", "error", "return buffer is below the required minimum", "$.audit.return_plan", {"actual": remaining, "required": required}))
    last_day = (plan.get("days") or [])[-1] if plan.get("days") else {}
    stop_ids = {stop.get("id") for stop in last_day.get("stops") or [] if isinstance(stop, dict)}
    if return_plan.get("hub_stop_id") not in stop_ids:
        findings.append(finding("RETURN_HUB_NOT_SCHEDULED", "error", "return hub is not a stop on the last day", "$.audit.return_plan.hub_stop_id"))
    return findings, {"return_buffer_minutes": remaining, "required_return_buffer_minutes": required}


def check_artifacts(plan: dict[str, Any]) -> tuple[list[dict[str, Any]], dict[str, Any]]:
    findings: list[dict[str, Any]] = []
    artifacts = plan.get("artifacts") or []
    for position, artifact in enumerate(artifacts):
        if not isinstance(artifact, dict):
            continue
        path = f"$.artifacts[{position}]"
        if artifact.get("plan_id") != plan.get("plan_id") or artifact.get("plan_version") != plan.get("plan_version"):
            findings.append(finding("ARTIFACT_PLAN_MISMATCH", "error", "artifact references a different plan version", path))
        if not artifact.get("validated_against_plan"):
            findings.append(finding("ARTIFACT_NOT_VALIDATED", "warning", "artifact has not been checked against the plan", path))
    return findings, {"artifacts": len(artifacts)}


def validate_plan(plan: dict[str, Any], schema: dict[str, Any], policy: dict[str, Any], strict: bool = False) -> dict[str, Any]:
    findings = validate_schema(plan, schema, schema)
    findings.extend(check_sensitive_fields(plan))
    entities, entity_findings = unique_index(plan.get("entities"), "$.entities")
    findings.extend(entity_findings)
    evidence_ids = {item.get("id") for item in plan.get("evidence") or [] if isinstance(item, dict)}

    metrics: dict[str, Any] = {}
    for checker in (
        lambda: check_capabilities(plan),
        lambda: check_constraints(plan, entities),
        lambda: check_candidate_decisions(plan, entities),
        lambda: check_spatial_model(plan, entities),
        lambda: check_days(plan, entities, evidence_ids, policy),
        lambda: check_risk_coverage(plan, entities),
        lambda: check_evidence(plan, policy, entities),
        lambda: check_budget(plan, policy),
        lambda: check_return(plan, policy),
        lambda: check_revision(plan),
        lambda: check_artifacts(plan),
    ):
        checker_findings, checker_metrics = checker()
        findings.extend(checker_findings)
        metrics.update(checker_metrics)

    errors = [item for item in findings if item["severity"] == "error"]
    warnings = [item for item in findings if item["severity"] == "warning"]
    scoring = policy.get("scoring") or {}
    warning_codes = {item["code"] for item in warnings}
    score = max(0, 100 - len(errors) * int(scoring.get("error_penalty", 12)) - len(warning_codes) * int(scoring.get("warning_code_penalty", 3)))
    passed = not errors and score >= int(policy.get("passing_score", 80)) and (not strict or not warnings)
    metrics.update({"errors": len(errors), "warnings": len(warnings), "warning_codes": len(warning_codes)})
    return {
        "validator_version": "0.1",
        "plan_id": plan.get("plan_id"),
        "plan_version": plan.get("plan_version"),
        "strict": strict,
        "passed": passed,
        "score": score,
        "errors": errors,
        "warnings": warnings,
        "metrics": metrics,
    }


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("plan", type=Path)
    parser.add_argument("--schema", type=Path, default=DEFAULT_SCHEMA)
    parser.add_argument("--policy", type=Path, default=DEFAULT_POLICY)
    parser.add_argument("--output", type=Path)
    parser.add_argument("--strict", action="store_true")
    args = parser.parse_args()

    try:
        plan = load_json(args.plan)
        schema = load_json(args.schema)
        policy = load_json(args.policy)
    except (OSError, json.JSONDecodeError) as exc:
        print(json.dumps({"passed": False, "error": str(exc)}, ensure_ascii=False, indent=2), file=sys.stderr)
        return 2
    if not isinstance(plan, dict):
        print(json.dumps({"passed": False, "error": "plan root must be an object"}, ensure_ascii=False, indent=2), file=sys.stderr)
        return 2

    report = validate_plan(plan, schema, policy, strict=args.strict)
    rendered = json.dumps(report, ensure_ascii=False, indent=2) + "\n"
    if args.output:
        args.output.parent.mkdir(parents=True, exist_ok=True)
        args.output.write_text(rendered, encoding="utf-8")
    print(rendered, end="")
    return 0 if report["passed"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
