#!/usr/bin/env python3

import copy
import importlib.util
import json
import unittest
from pathlib import Path


SKILL_ROOT = Path(__file__).resolve().parents[1]
SPEC = importlib.util.spec_from_file_location("validate_plan", SKILL_ROOT / "scripts" / "validate_plan.py")
MODULE = importlib.util.module_from_spec(SPEC)
assert SPEC and SPEC.loader
SPEC.loader.exec_module(MODULE)


class ValidatePlanTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.schema = MODULE.load_json(SKILL_ROOT / "schemas" / "plan.schema.json")
        cls.policy = MODULE.load_json(SKILL_ROOT / "schemas" / "quality-policy.json")
        cls.fixture = MODULE.load_json(SKILL_ROOT / "tests" / "fixtures" / "valid-plan.json")

    def validate(self, plan, strict=False):
        return MODULE.validate_plan(plan, self.schema, self.policy, strict=strict)

    def test_valid_fixture_passes_strict(self):
        report = self.validate(copy.deepcopy(self.fixture), strict=True)
        self.assertTrue(report["passed"], json.dumps(report, ensure_ascii=False, indent=2))

    def test_excluded_entity_cannot_be_scheduled(self):
        plan = copy.deepcopy(self.fixture)
        plan["constraints"]["exclude"] = ["attraction-museum"]
        report = self.validate(plan)
        codes = {item["code"] for item in report["errors"]}
        self.assertIn("CONSTRAINT_CONFLICT", codes)
        self.assertIn("CONSTRAINT_EXCLUDED_SCHEDULED", codes)

    def test_modified_verified_value_breaks_digest(self):
        plan = copy.deepcopy(self.fixture)
        plan["claims"][1]["value"]["adult"] = 120
        report = self.validate(plan)
        self.assertIn("EVIDENCE_VALUE_MISMATCH", {item["code"] for item in report["errors"]})

    def test_route_must_fit_between_stops(self):
        plan = copy.deepcopy(self.fixture)
        plan["days"][0]["legs"][0]["minutes"] = 45
        report = self.validate(plan)
        self.assertIn("ROUTE_TIME_DOES_NOT_FIT", {item["code"] for item in report["errors"]})

    def test_sensitive_field_is_rejected(self):
        plan = copy.deepcopy(self.fixture)
        plan["api_key"] = "secret"
        report = self.validate(plan)
        self.assertIn("SECURITY_SENSITIVE_FIELD", {item["code"] for item in report["errors"]})

    def test_unavailable_adapter_warns_and_strict_mode_fails(self):
        plan = copy.deepcopy(self.fixture)
        plan["capability_checks"][0]["status"] = "unavailable"
        normal = self.validate(plan)
        strict = self.validate(plan, strict=True)
        self.assertTrue(normal["passed"])
        self.assertFalse(strict["passed"])
        self.assertIn("CAPABILITY_UNAVAILABLE", {item["code"] for item in normal["warnings"]})

    def test_map_api_is_optional_when_routes_use_documented_estimates(self):
        plan = copy.deepcopy(self.fixture)
        map_check = next(item for item in plan["capability_checks"] if item["capability"] == "map.route")
        map_check["status"] = "unavailable"
        map_check["note"] = "map API is not configured"
        for leg in plan["days"][0]["legs"]:
            leg["status"] = "estimated"
            leg["method"] = "按坐标、道路性质和保守速度区间估算"
            leg["evidence_ids"] = []

        report = self.validate(plan)

        self.assertTrue(report["passed"], json.dumps(report, ensure_ascii=False, indent=2))
        self.assertEqual(report["metrics"]["estimated_legs"], 3)
        self.assertIn("CAPABILITY_UNAVAILABLE", {item["code"] for item in report["warnings"]})
        self.assertIn("ROUTE_ESTIMATED", {item["code"] for item in report["warnings"]})

    def test_visual_artifact_must_reference_current_plan(self):
        plan = copy.deepcopy(self.fixture)
        plan["artifacts"] = [{
            "type": "image",
            "location": "trip.png",
            "plan_id": plan["plan_id"],
            "plan_version": 0,
            "validated_against_plan": False,
        }]
        report = self.validate(plan)
        self.assertIn("ARTIFACT_PLAN_MISMATCH", {item["code"] for item in report["errors"]})
        self.assertIn("ARTIFACT_NOT_VALIDATED", {item["code"] for item in report["warnings"]})

    def test_every_candidate_needs_an_explainable_decision(self):
        plan = copy.deepcopy(self.fixture)
        plan["candidate_decisions"] = plan["candidate_decisions"][:-1]
        report = self.validate(plan)
        self.assertIn("CANDIDATE_DECISION_MISSING", {item["code"] for item in report["errors"]})

    def test_rejected_candidate_cannot_be_scheduled(self):
        plan = copy.deepcopy(self.fixture)
        plan["candidate_decisions"][1]["disposition"] = "rejected"
        report = self.validate(plan)
        codes = {item["code"] for item in report["errors"]}
        self.assertIn("CANDIDATE_SCHEDULED_NOT_SELECTED", codes)
        self.assertIn("CANDIDATE_MUST_GO_REJECTED", codes)

    def test_selected_entity_without_coordinates_is_visible(self):
        plan = copy.deepcopy(self.fixture)
        plan["entities"][1]["latitude"] = None
        plan["entities"][1]["longitude"] = None
        report = self.validate(plan)
        self.assertIn("SPATIAL_COORDINATES_MISSING", {item["code"] for item in report["warnings"]})

    def test_stop_times_must_be_chronological(self):
        plan = copy.deepcopy(self.fixture)
        plan["days"][0]["stops"][2]["arrival_time"] = "11:00"
        report = self.validate(plan)
        self.assertIn("SCHEDULE_TIME_ORDER", {item["code"] for item in report["errors"]})

    def test_higher_risk_party_needs_safety_guidance(self):
        plan = copy.deepcopy(self.fixture)
        plan["trip"]["party"]["profiles"] = ["adult", "older_adult"]
        report = self.validate(plan)
        self.assertIn("SAFETY_PARTY_GUIDANCE_MISSING", {item["code"] for item in report["errors"]})
        self.assertIn("BACKUP_FATIGUE_MISSING", {item["code"] for item in report["warnings"]})

    def test_outdoor_day_needs_dated_weather_claim(self):
        plan = copy.deepcopy(self.fixture)
        plan["entities"][1]["outdoor"] = True
        plan["days"][0]["backup_ids"] = ["backup-weather"]
        plan["backups"] = [{"id": "backup-weather", "trigger": "weather", "action": "改为室内活动", "replacement_entity_ids": []}]
        report = self.validate(plan)
        self.assertIn("WEATHER_COVERAGE_MISSING", {item["code"] for item in report["warnings"]})

    def test_current_revision_must_have_been_revalidated(self):
        plan = copy.deepcopy(self.fixture)
        plan["audit"]["revision_history"][0]["revalidated"] = False
        report = self.validate(plan)
        self.assertIn("REVISION_NOT_REVALIDATED", {item["code"] for item in report["errors"]})

    def test_closure_status_cannot_be_estimated(self):
        plan = copy.deepcopy(self.fixture)
        plan["claims"][3]["status"] = "estimated"
        plan["claims"][3]["method"] = "根据旧公告推测"
        plan["claims"][3]["evidence_ids"] = []
        report = self.validate(plan)
        self.assertIn("EVIDENCE_CLAIM_NOT_ESTIMABLE", {item["code"] for item in report["errors"]})

    def test_user_provided_dynamic_fact_does_not_count_as_verified(self):
        plan = copy.deepcopy(self.fixture)
        plan["claims"][0]["status"] = "user_provided"
        plan["claims"][0]["evidence_ids"] = []
        report = self.validate(plan)
        self.assertIn("EVIDENCE_USER_PROVIDED_DYNAMIC", {item["code"] for item in report["warnings"]})

    def test_repeated_degradation_uses_one_warning_code_penalty(self):
        plan = copy.deepcopy(self.fixture)
        for leg in plan["days"][0]["legs"]:
            leg["status"] = "estimated"
            leg["method"] = "直线距离和保守速度区间"
            leg["evidence_ids"] = []
        report = self.validate(plan)
        self.assertEqual(report["score"], 97)
        self.assertEqual(report["metrics"]["warnings"], 3)
        self.assertEqual(report["metrics"]["warning_codes"], 1)

    def test_self_drive_uses_roadtrip_daily_limit(self):
        plan = copy.deepcopy(self.fixture)
        plan["trip"]["transport_mode"] = "self_drive"
        plan["days"][0]["legs"][2]["mode"] = "self_drive"
        plan["days"][0]["legs"][2]["minutes"] = 180
        report = self.validate(plan)
        self.assertNotIn("INTENSITY_TRAVEL_LIMIT", {item["code"] for item in report["warnings"]})


if __name__ == "__main__":
    unittest.main()
