#!/usr/bin/env python3
"""Validate a normalized travel request before research and scheduling."""

from __future__ import annotations

import argparse
import json
import sys
from datetime import date
from pathlib import Path
from typing import Any

from validate_plan import SKILL_ROOT, check_sensitive_fields, finding, load_json, validate_schema


DEFAULT_SCHEMA = SKILL_ROOT / "schemas" / "request.schema.json"


def validate_request(request: dict[str, Any], schema: dict[str, Any]) -> dict[str, Any]:
    findings = validate_schema(request, schema, schema)
    findings.extend(check_sensitive_fields(request))
    trip = request.get("trip") or {}
    constraints = request.get("constraints") or {}

    profiles = ((trip.get("party") or {}).get("profiles") or [])
    declared_size = (trip.get("party") or {}).get("size")
    counted_size = sum(item.get("count", 0) for item in profiles if isinstance(item, dict))
    if isinstance(declared_size, int) and declared_size != counted_size:
        findings.append(finding("REQUEST_PARTY_SIZE_MISMATCH", "error", "party.size does not equal profile counts", "$.trip.party"))

    start_value, end_value = trip.get("start_date"), trip.get("end_date")
    if isinstance(start_value, str) and isinstance(end_value, str):
        try:
            start, end = date.fromisoformat(start_value), date.fromisoformat(end_value)
            actual_days = (end - start).days + 1
            if actual_days != trip.get("days"):
                findings.append(finding("REQUEST_DAY_COUNT_MISMATCH", "error", "trip.days does not match inclusive date range", "$.trip.days", {"actual": actual_days}))
        except ValueError:
            pass

    must_go = set(constraints.get("must_go") or [])
    optional = set(constraints.get("optional") or [])
    excluded = set(constraints.get("exclude") or [])
    overlap = sorted((must_go & excluded) | (optional & excluded))
    if overlap:
        findings.append(finding("REQUEST_CONSTRAINT_CONFLICT", "error", "included and excluded requests overlap", "$.constraints", overlap))

    return_requirement = trip.get("return_requirement") or {}
    latest_value = return_requirement.get("latest_arrival_date")
    if isinstance(end_value, str) and isinstance(latest_value, str):
        try:
            if date.fromisoformat(latest_value) < date.fromisoformat(end_value):
                findings.append(finding("REQUEST_RETURN_CONFLICT", "error", "required return date is earlier than trip end date", "$.trip.return_requirement.latest_arrival_date"))
        except ValueError:
            pass

    question_ids = [item.get("id") for item in request.get("open_questions") or [] if isinstance(item, dict)]
    if len(question_ids) != len(set(question_ids)):
        findings.append(finding("REQUEST_DUPLICATE_QUESTION", "error", "open question ids must be unique", "$.open_questions"))
    assumption_ids = [item.get("id") for item in request.get("assumptions") or [] if isinstance(item, dict)]
    if len(assumption_ids) != len(set(assumption_ids)):
        findings.append(finding("REQUEST_DUPLICATE_ASSUMPTION", "error", "assumption ids must be unique", "$.assumptions"))

    errors = [item for item in findings if item["severity"] == "error"]
    warnings = [item for item in findings if item["severity"] == "warning"]
    return {
        "validator_version": "0.1",
        "request_id": request.get("request_id"),
        "passed": not errors,
        "errors": errors,
        "warnings": warnings,
        "metrics": {
            "party_size": declared_size,
            "must_go": len(must_go),
            "optional": len(optional),
            "excluded": len(excluded),
            "open_questions": len(question_ids),
            "blocking_questions": sum(bool(item.get("blocking")) for item in request.get("open_questions") or [] if isinstance(item, dict)),
            "assumptions": len(assumption_ids),
        },
    }


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("request", type=Path)
    parser.add_argument("--schema", type=Path, default=DEFAULT_SCHEMA)
    parser.add_argument("--output", type=Path)
    args = parser.parse_args()
    try:
        request = load_json(args.request)
        schema = load_json(args.schema)
    except (OSError, json.JSONDecodeError) as exc:
        print(json.dumps({"passed": False, "error": str(exc)}, ensure_ascii=False, indent=2), file=sys.stderr)
        return 2
    if not isinstance(request, dict):
        print(json.dumps({"passed": False, "error": "request root must be an object"}, ensure_ascii=False, indent=2), file=sys.stderr)
        return 2
    report = validate_request(request, schema)
    rendered = json.dumps(report, ensure_ascii=False, indent=2) + "\n"
    if args.output:
        args.output.parent.mkdir(parents=True, exist_ok=True)
        args.output.write_text(rendered, encoding="utf-8")
    print(rendered, end="")
    return 0 if report["passed"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
