#!/usr/bin/env python3

import importlib.util
import io
import json
import unittest
from contextlib import redirect_stdout
from datetime import date
from pathlib import Path
from unittest.mock import patch
from urllib.error import URLError


SKILL_ROOT = Path(__file__).resolve().parents[1]
SCRIPT = SKILL_ROOT / "scripts" / "weather_forecast.py"
SPEC = importlib.util.spec_from_file_location("weather_forecast", SCRIPT)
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


FORECAST_RESULT = {
    "latitude": 40.14,
    "longitude": 94.66,
    "elevation": 1138.0,
    "timezone": "Asia/Shanghai",
    "daily": {
        "time": ["2026-09-12", "2026-09-13"],
        "weather_code": [1, 61],
        "temperature_2m_max": [28.4, 22.1],
        "temperature_2m_min": [12.3, 9.8],
        "precipitation_probability_max": [5, 65],
        "wind_speed_10m_max": [18.2, 25.1],
        "wind_gusts_10m_max": [31.0, 42.3],
        "sunrise": ["2026-09-12T07:08", "2026-09-13T07:09"],
        "sunset": ["2026-09-12T19:48", "2026-09-13T19:46"],
    },
}


class WeatherForecastTests(unittest.TestCase):
    def test_forecast_is_normalized_without_api_key(self):
        with patch.object(MODULE, "urlopen", return_value=FakeResponse(FORECAST_RESULT)) as mocked:
            result = MODULE.build_forecast(
                40.14,
                94.66,
                "2026-09-12",
                "2026-09-13",
                "敦煌",
                3,
                checked_at="2026-09-10T00:00:00+00:00",
                today=date(2026, 9, 10),
            )
        self.assertEqual(result["capability_check"]["status"], "available")
        self.assertEqual(result["days"][1]["precipitation_probability_max"], 65)
        self.assertEqual(result["days"][1]["wind_gust_kmh_max"], 42.3)
        self.assertEqual(result["timezone"], "Asia/Shanghai")
        request = mocked.call_args.args[0]
        self.assertNotIn("apikey=", request.full_url.lower())
        self.assertIn("timezone=auto", request.full_url)

    def test_outside_forecast_window_degrades_without_network(self):
        with patch.object(MODULE, "urlopen") as mocked:
            result = MODULE.build_forecast(
                40.14,
                94.66,
                "2026-10-01",
                "2026-10-02",
                "敦煌",
                3,
                checked_at="2026-09-10T00:00:00+00:00",
                today=date(2026, 9, 10),
            )
        self.assertEqual(result["capability_check"]["status"], "degraded")
        self.assertEqual(result["days"], [])
        self.assertEqual(result["fallback"]["status"], "seasonal_context_required")
        mocked.assert_not_called()

    def test_range_is_limited_to_sixteen_inclusive_days(self):
        with self.assertRaisesRegex(MODULE.WeatherInputError, "at most 16 days"):
            MODULE.parse_window("2026-09-10", "2026-09-26", today=date(2026, 9, 10))

    def test_invalid_coordinate_is_rejected(self):
        with self.assertRaisesRegex(MODULE.WeatherInputError, "latitude"):
            MODULE.build_forecast(
                91,
                94.66,
                "2026-09-12",
                "2026-09-13",
                None,
                3,
                today=date(2026, 9, 10),
            )

    def test_probe_reports_network_failure_as_unavailable(self):
        with patch.object(MODULE, "urlopen", side_effect=URLError("offline")):
            payload, exit_code = MODULE.run_probe(
                3,
                checked_at="2026-09-10T00:00:00+00:00",
                today=date(2026, 9, 10),
            )
        self.assertEqual(exit_code, 2)
        self.assertEqual(payload["status"], "unavailable")
        self.assertIn("network", payload["note"])

    def test_cli_returns_degraded_success_for_future_trip(self):
        output = io.StringIO()
        with patch.object(MODULE, "date") as mocked_date, patch.object(MODULE, "urlopen") as mocked_url, redirect_stdout(output):
            mocked_date.today.return_value = date(2026, 9, 10)
            mocked_date.fromisoformat.side_effect = date.fromisoformat
            exit_code = MODULE.main(
                [
                    "forecast",
                    "--lat",
                    "40.14",
                    "--lon",
                    "94.66",
                    "--start-date",
                    "2026-10-01",
                    "--end-date",
                    "2026-10-02",
                ]
            )
        payload = json.loads(output.getvalue())
        self.assertEqual(exit_code, 0)
        self.assertEqual(payload["capability_check"]["status"], "degraded")
        mocked_url.assert_not_called()


if __name__ == "__main__":
    unittest.main()
