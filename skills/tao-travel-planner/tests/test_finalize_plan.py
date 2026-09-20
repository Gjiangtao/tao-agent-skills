#!/usr/bin/env python3

import copy
import importlib.util
import json
import sys
import unittest
from pathlib import Path


SKILL_ROOT = Path(__file__).resolve().parents[1]
SCRIPTS = SKILL_ROOT / "scripts"
sys.path.insert(0, str(SCRIPTS))
SPEC = importlib.util.spec_from_file_location("finalize_plan", SCRIPTS / "finalize_plan.py")
MODULE = importlib.util.module_from_spec(SPEC)
assert SPEC and SPEC.loader
SPEC.loader.exec_module(MODULE)


class FinalizePlanTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.schema = MODULE.load_json(SKILL_ROOT / "schemas" / "plan.schema.json")
        cls.policy = MODULE.load_json(SKILL_ROOT / "schemas" / "quality-policy.json")
        cls.fixture = MODULE.load_json(SKILL_ROOT / "tests" / "fixtures" / "valid-plan.json")

    def test_finalizer_rebuilds_derived_fields(self):
        draft = copy.deepcopy(self.fixture)
        draft["days"][0]["date"] = None
        draft["days"][0]["stops"][1]["duration_minutes"] = 1
        draft["budget"]["total"] = {"min": 0, "max": 0}
        draft["entities"][1]["claim_ids"] = []
        draft["evidence"][0]["supports"] = []
        draft["audit"]["revision_history"] = []

        plan, report = MODULE.finalize_plan(
            draft,
            self.schema,
            self.policy,
            strict=True,
            generated_at="2026-09-10T12:00:00+08:00",
        )

        self.assertTrue(report["passed"], json.dumps(report, ensure_ascii=False, indent=2))
        self.assertEqual(plan["days"][0]["date"], "2026-09-20")
        self.assertEqual(plan["days"][0]["stops"][1]["duration_minutes"], 120)
        self.assertEqual(plan["budget"]["total"], {"min": 198.0, "max": 260.0})
        self.assertEqual(len(plan["entities"][1]["claim_ids"]), 4)
        self.assertEqual(len(plan["evidence"][0]["supports"]), 4)
        self.assertTrue(plan["audit"]["revision_history"][-1]["revalidated"])
        self.assertEqual(plan["audit"]["quality_state"], "verified")

    def test_increment_invalidates_old_artifacts(self):
        draft = copy.deepcopy(self.fixture)
        draft["artifacts"] = [{
            "type": "text",
            "location": "old.md",
            "plan_id": draft["plan_id"],
            "plan_version": 1,
            "validated_against_plan": True,
        }]
        plan, report = MODULE.finalize_plan(
            draft,
            self.schema,
            self.policy,
            strict=True,
            increment_version=True,
            revision_reason="天气变化后重排",
            generated_at="2026-09-11T12:00:00+08:00",
        )
        self.assertTrue(report["passed"], json.dumps(report, ensure_ascii=False, indent=2))
        self.assertEqual(plan["plan_version"], 2)
        self.assertEqual(plan["artifacts"], [])
        self.assertEqual(plan["audit"]["invalidated_artifacts"][0]["location"], "old.md")
        self.assertEqual(plan["audit"]["revision_history"][-1]["reason"], "天气变化后重排")


if __name__ == "__main__":
    unittest.main()
