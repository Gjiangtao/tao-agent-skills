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
SPEC = importlib.util.spec_from_file_location("validate_request", SCRIPTS / "validate_request.py")
MODULE = importlib.util.module_from_spec(SPEC)
assert SPEC and SPEC.loader
SPEC.loader.exec_module(MODULE)


class ValidateRequestTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.schema = MODULE.load_json(SKILL_ROOT / "schemas" / "request.schema.json")
        cls.request = MODULE.load_json(SKILL_ROOT / "tests" / "fixtures" / "valid-request.json")

    def test_valid_request_passes(self):
        report = MODULE.validate_request(copy.deepcopy(self.request), self.schema)
        self.assertTrue(report["passed"], json.dumps(report, ensure_ascii=False, indent=2))
        self.assertEqual(report["metrics"]["party_size"], 2)
        self.assertEqual(report["metrics"]["blocking_questions"], 0)

    def test_inclusive_date_range_must_match_days(self):
        request = copy.deepcopy(self.request)
        request["trip"]["days"] = 7
        report = MODULE.validate_request(request, self.schema)
        self.assertIn("REQUEST_DAY_COUNT_MISMATCH", {item["code"] for item in report["errors"]})

    def test_profile_counts_must_match_party_size(self):
        request = copy.deepcopy(self.request)
        request["trip"]["party"]["profiles"][0]["count"] = 1
        report = MODULE.validate_request(request, self.schema)
        self.assertIn("REQUEST_PARTY_SIZE_MISMATCH", {item["code"] for item in report["errors"]})

    def test_included_and_excluded_place_cannot_overlap(self):
        request = copy.deepcopy(self.request)
        request["constraints"]["exclude"].append("测试博物馆")
        report = MODULE.validate_request(request, self.schema)
        self.assertIn("REQUEST_CONSTRAINT_CONFLICT", {item["code"] for item in report["errors"]})


if __name__ == "__main__":
    unittest.main()
