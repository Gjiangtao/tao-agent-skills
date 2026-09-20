import importlib.util
import json
import tempfile
import unittest
from pathlib import Path


SKILL_ROOT = Path(__file__).resolve().parents[1]
SCRIPT = SKILL_ROOT / "scripts" / "build_static_site.py"
FIXTURE = SKILL_ROOT / "tests" / "fixtures" / "valid-plan.json"
SPEC = importlib.util.spec_from_file_location("build_static_site", SCRIPT)
MODULE = importlib.util.module_from_spec(SPEC)
assert SPEC.loader is not None
SPEC.loader.exec_module(MODULE)


class BuildStaticSiteTests(unittest.TestCase):
    def test_builds_self_contained_entrypoint_and_manifest(self):
        with tempfile.TemporaryDirectory() as directory:
            output = Path(directory) / "site"
            result = MODULE.build_static_site(FIXTURE, output)
            html = (output / "index.html").read_text(encoding="utf-8")
            manifest = json.loads((output / "deployment.json").read_text(encoding="utf-8"))
        self.assertTrue(result["ok"])
        self.assertEqual(manifest["entrypoint"], "index.html")
        self.assertEqual(manifest["plan_version"], 1)
        self.assertEqual(manifest["data_mode"], "static_snapshot")
        self.assertEqual(manifest["checklist_storage"], "per_browser_local_storage")
        self.assertIn("const DATA =", html)
        self.assertNotIn("__VIEW_MODEL__", html)

    def test_manifest_requires_privacy_review_for_real_trip_details(self):
        with tempfile.TemporaryDirectory() as directory:
            output = Path(directory) / "site"
            MODULE.build_static_site(FIXTURE, output)
            manifest = json.loads((output / "deployment.json").read_text(encoding="utf-8"))
        review = manifest["privacy_review"]
        self.assertTrue(review["required_before_public_release"])
        self.assertIn("travel_dates", {item["type"] for item in review["exposures"]})
        self.assertIn("party_profile", {item["type"] for item in review["exposures"]})

    def test_rejects_local_only_urls(self):
        with self.assertRaisesRegex(ValueError, "local-only URL"):
            MODULE.verify_static_html('<a href="http://127.0.0.1:8000">local</a>')


if __name__ == "__main__":
    unittest.main()
