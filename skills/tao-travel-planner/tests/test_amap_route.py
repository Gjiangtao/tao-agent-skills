#!/usr/bin/env python3

import importlib.util
import io
import json
import os
import stat
import tempfile
import threading
import unittest
from contextlib import redirect_stdout
from pathlib import Path
from unittest.mock import patch
from urllib.error import HTTPError
from urllib.request import Request as HttpRequest
from urllib.request import urlopen as http_open


SKILL_ROOT = Path(__file__).resolve().parents[1]
SCRIPTS = SKILL_ROOT / "scripts"
SPEC = importlib.util.spec_from_file_location("amap_route", SCRIPTS / "amap_route.py")
MODULE = importlib.util.module_from_spec(SPEC)
assert SPEC and SPEC.loader
SPEC.loader.exec_module(MODULE)


class FakeResponse:
    def __init__(self, payload):
        self.payload = json.dumps(payload).encode("utf-8")

    def __enter__(self):
        return self

    def __exit__(self, exc_type, exc, traceback):
        return False

    def read(self):
        return self.payload


GEOCODE_ORIGIN = {
    "status": "1",
    "info": "OK",
    "infocode": "10000",
    "count": "1",
    "geocodes": [
        {
            "formatted_address": "甘肃省兰州市兰州西站",
            "adcode": "620103",
            "location": "103.751024,36.068274",
            "level": "兴趣点",
        }
    ],
}

GEOCODE_DESTINATION = {
    "status": "1",
    "info": "OK",
    "infocode": "10000",
    "count": "1",
    "geocodes": [
        {
            "formatted_address": "青海省海南藏族自治州青海湖二郎剑景区",
            "adcode": "632521",
            "location": "100.201159,36.584003",
            "level": "兴趣点",
        }
    ],
}

ROUTE_RESULT = {
    "status": "1",
    "info": "OK",
    "infocode": "10000",
    "count": "2",
    "route": {
        "origin": "103.751024,36.068274",
        "destination": "100.201159,36.584003",
        "paths": [
            {"distance": "365432", "restriction": "0", "cost": {"duration": "15301", "tolls": "88.5"}},
            {"distance": "389000", "restriction": "0", "cost": {"duration": "16200", "tolls": "62"}},
        ],
    },
}


class AmapRouteTests(unittest.TestCase):
    def test_missing_key_probe_is_unavailable(self):
        payload, exit_code = MODULE.run_probe(None, 1, "2026-09-10T00:00:00+00:00")
        self.assertEqual(exit_code, 2)
        self.assertEqual(payload["status"], "unavailable")
        self.assertEqual(payload["provider"], "amap")
        self.assertIn(MODULE.KEY_ENV, payload["note"])

    def test_saved_key_uses_private_permissions(self):
        with tempfile.TemporaryDirectory() as directory:
            target = Path(directory) / "config" / "credentials.json"
            MODULE.save_key("secret", target)
            self.assertEqual(MODULE.load_saved_key(target), "secret")
            self.assertEqual(stat.S_IMODE(target.stat().st_mode), 0o600)
            self.assertEqual(stat.S_IMODE(target.parent.stat().st_mode), 0o700)

    def test_environment_key_takes_precedence_over_saved_key(self):
        with patch.dict(os.environ, {MODULE.KEY_ENV: "environment-secret"}), patch.object(
            MODULE, "load_saved_key", return_value="saved-secret"
        ):
            key, source = MODULE.resolve_key()
        self.assertEqual(key, "environment-secret")
        self.assertEqual(source, "environment")

    def test_configure_validates_before_saving(self):
        capability = MODULE.capability_check("available", "2026-09-10T00:00:00+00:00", "ok")
        with tempfile.TemporaryDirectory() as directory:
            target = Path(directory) / "credentials.json"
            with patch.object(MODULE.getpass, "getpass", return_value="secret"), patch.object(
                MODULE, "run_probe", return_value=(capability, 0)
            ), patch.object(MODULE, "default_config_path", return_value=target):
                payload, exit_code = MODULE.configure_key(3)
            self.assertEqual(exit_code, 0)
            self.assertTrue(payload["configured"])
            self.assertEqual(MODULE.load_saved_key(target), "secret")
            self.assertNotIn("secret", json.dumps(payload, ensure_ascii=False))

    def test_configure_does_not_save_rejected_key(self):
        capability = MODULE.capability_check("unavailable", "2026-09-10T00:00:00+00:00", "invalid key")
        with patch.object(MODULE.getpass, "getpass", return_value="wrong"), patch.object(
            MODULE, "run_probe", return_value=(capability, 2)
        ), patch.object(MODULE, "save_key") as save:
            payload, exit_code = MODULE.configure_key(3)
        self.assertEqual(exit_code, 2)
        self.assertFalse(payload["configured"])
        save.assert_not_called()

    def test_web_config_page_is_local_and_saves_valid_key(self):
        capability = MODULE.capability_check("available", "2026-09-10T00:00:00+00:00", "ok")
        server, url = MODULE.create_config_server(3)
        thread = threading.Thread(target=server.serve_forever, daemon=True)
        thread.start()
        try:
            with http_open(url, timeout=3) as response:
                page = response.read().decode("utf-8")
            self.assertIn('type="password"', page)
            self.assertIn("网页仅提交到本机", page)
            self.assertNotIn("{{CSRF_TOKEN}}", page)
            request = HttpRequest(
                f"{url}configure",
                data=json.dumps({"token": server.csrf_token, "key": "secret"}).encode("utf-8"),
                headers={"Content-Type": "application/json"},
                method="POST",
            )
            with patch.object(MODULE, "run_probe", return_value=(capability, 0)), patch.object(
                MODULE, "save_key", return_value=Path("/tmp/credentials.json")
            ) as save, http_open(request, timeout=3) as response:
                payload = json.loads(response.read().decode("utf-8"))
            self.assertTrue(payload["configured"])
            save.assert_called_once_with("secret")
            self.assertNotIn("secret", json.dumps(payload, ensure_ascii=False))
        finally:
            server.shutdown()
            server.server_close()
            thread.join(timeout=3)

    def test_web_config_rejects_invalid_page_token(self):
        server, url = MODULE.create_config_server(3)
        thread = threading.Thread(target=server.serve_forever, daemon=True)
        thread.start()
        request = HttpRequest(
            f"{url}configure",
            data=json.dumps({"token": "wrong", "key": "secret"}).encode("utf-8"),
            headers={"Content-Type": "application/json"},
            method="POST",
        )
        try:
            with self.assertRaises(HTTPError) as raised:
                http_open(request, timeout=3)
            self.assertEqual(raised.exception.code, 403)
        finally:
            server.shutdown()
            server.server_close()
            thread.join(timeout=3)

    def test_geocode_parses_first_match(self):
        with patch.object(MODULE, "urlopen", return_value=FakeResponse(GEOCODE_ORIGIN)) as mocked:
            result = MODULE.geocode("兰州西站", "兰州", "secret", 3)
        self.assertEqual(result["formatted_address"], "甘肃省兰州市兰州西站")
        self.assertEqual(result["longitude"], 103.751024)
        self.assertEqual(result["latitude"], 36.068274)
        self.assertEqual(result["resolution"], "geocoded")
        request = mocked.call_args.args[0]
        self.assertIn("address=%E5%85%B0%E5%B7%9E%E8%A5%BF%E7%AB%99", request.full_url)
        self.assertIn("city=%E5%85%B0%E5%B7%9E", request.full_url)

    def test_build_route_result_maps_to_plan_leg(self):
        responses = [FakeResponse(GEOCODE_ORIGIN), FakeResponse(GEOCODE_DESTINATION), FakeResponse(ROUTE_RESULT)]
        with patch.object(MODULE, "urlopen", side_effect=responses):
            result = MODULE.build_route_result(
                "兰州西站",
                "青海湖二郎剑景区",
                "兰州",
                "海南州",
                "secret",
                3,
                32,
                "2026-09-10T00:00:00+00:00",
            )
        self.assertEqual(result["capability_check"]["status"], "available")
        self.assertEqual(result["routes"][0]["distance_km"], 365.4)
        self.assertEqual(result["routes"][0]["minutes"], 256)
        self.assertEqual(result["routes"][0]["tolls_cny"], 88.5)
        self.assertEqual(result["leg"]["status"], "verified")
        self.assertEqual(result["leg"]["evidence_ids"], [result["evidence"]["id"]])
        self.assertNotIn("secret", json.dumps(result, ensure_ascii=False))

    def test_coordinate_route_skips_geocoding(self):
        with patch.object(MODULE, "urlopen", return_value=FakeResponse(ROUTE_RESULT)) as mocked:
            result = MODULE.build_route_result(
                "103.751024,36.068274",
                "100.201159,36.584003",
                None,
                None,
                "secret",
                3,
                32,
                "2026-09-10T00:00:00+00:00",
            )
        self.assertEqual(mocked.call_count, 1)
        self.assertEqual(result["origin"]["resolution"], "provided_coordinates")
        self.assertIn("show_fields=cost", mocked.call_args.args[0].full_url)
        self.assertIn("strategy=32", mocked.call_args.args[0].full_url)

    def test_ambiguous_geocode_requires_refinement(self):
        payload = {**GEOCODE_ORIGIN, "count": "2", "geocodes": GEOCODE_ORIGIN["geocodes"] * 2}
        with patch.object(MODULE, "urlopen", return_value=FakeResponse(payload)):
            with self.assertRaisesRegex(MODULE.AmapError, "multiple matches"):
                MODULE.geocode("火车站", None, "secret", 3)

    def test_invalid_coordinate_is_rejected(self):
        with self.assertRaisesRegex(MODULE.AmapInputError, "longitude"):
            MODULE.parse_coordinate("181,36")

    def test_http_error_does_not_leak_key(self):
        secret = "do-not-print-this-key"
        error = HTTPError(f"{MODULE.DRIVING_ENDPOINT}?key={secret}", 403, "Forbidden", {}, None)
        with patch.object(MODULE, "urlopen", side_effect=error):
            with self.assertRaises(MODULE.AmapError) as raised:
                MODULE.request_json(MODULE.DRIVING_ENDPOINT, {"origin": "1,1"}, secret, 3)
        self.assertNotIn(secret, str(raised.exception))

    def test_main_missing_key_returns_json_without_network(self):
        output = io.StringIO()
        with patch.dict(os.environ, {}, clear=True), patch.object(MODULE, "load_saved_key", return_value=None), patch.object(
            MODULE, "urlopen"
        ) as mocked, redirect_stdout(output):
            exit_code = MODULE.main(["route", "--origin", "1,1", "--destination", "2,2"])
        self.assertEqual(exit_code, 2)
        payload = json.loads(output.getvalue())
        self.assertEqual(payload["error"]["code"], "AMAP_KEY_MISSING")
        self.assertEqual(payload["capability_check"]["status"], "unavailable")
        self.assertIn("core planning can continue", payload["error"]["message"])
        mocked.assert_not_called()


if __name__ == "__main__":
    unittest.main()
