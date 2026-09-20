#!/usr/bin/env python3

"""Fetch normalized daily forecasts without requiring user configuration."""

from __future__ import annotations

import argparse
import hashlib
import json
import math
import sys
from datetime import date, datetime, timedelta, timezone
from typing import Any
from urllib.error import HTTPError, URLError
from urllib.parse import urlencode
from urllib.request import Request, urlopen


FORECAST_ENDPOINT = "https://api.open-meteo.com/v1/forecast"
MAX_FORECAST_DAYS = 16
DAILY_FIELDS = (
    "weather_code",
    "temperature_2m_max",
    "temperature_2m_min",
    "precipitation_probability_max",
    "wind_speed_10m_max",
    "wind_gusts_10m_max",
    "sunrise",
    "sunset",
)


class WeatherError(RuntimeError):
    """Base error for safe, user-facing weather failures."""


class WeatherInputError(WeatherError):
    """Raised when a weather request is invalid."""


def checked_at_now() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def capability_check(status: str, checked_at: str, note: str) -> dict[str, Any]:
    return {
        "capability": "weather.forecast",
        "provider": "open-meteo",
        "status": status,
        "checked_at": checked_at,
        "note": note,
    }


def coordinate(value: Any, field: str, minimum: float, maximum: float) -> float:
    try:
        parsed = float(value)
    except (TypeError, ValueError):
        raise WeatherInputError(f"{field} must be numeric") from None
    if not math.isfinite(parsed) or not minimum <= parsed <= maximum:
        raise WeatherInputError(f"{field} must be between {minimum:g} and {maximum:g}")
    return parsed


def parse_window(start_text: str, end_text: str, today: date | None = None) -> tuple[date, date, bool]:
    try:
        start = date.fromisoformat(start_text)
        end = date.fromisoformat(end_text)
    except ValueError:
        raise WeatherInputError("dates must use YYYY-MM-DD") from None
    if end < start:
        raise WeatherInputError("end date must not be before start date")
    if (end - start).days >= MAX_FORECAST_DAYS:
        raise WeatherInputError(f"date range must contain at most {MAX_FORECAST_DAYS} days")
    current = today or date.today()
    horizon_end = current + timedelta(days=MAX_FORECAST_DAYS - 1)
    outside = start < current or end > horizon_end
    return start, end, outside


def request_json(params: dict[str, Any], timeout: float) -> tuple[dict[str, Any], str]:
    source_url = f"{FORECAST_ENDPOINT}?{urlencode(params)}"
    request = Request(source_url, headers={"User-Agent": "tao-travel-planner/0.1"})
    try:
        with urlopen(request, timeout=timeout) as response:
            payload = response.read()
    except HTTPError as exc:
        raise WeatherError(f"weather request failed with HTTP {exc.code}") from None
    except (URLError, TimeoutError):
        raise WeatherError("weather request failed because the network was unavailable") from None
    try:
        data = json.loads(payload.decode("utf-8"))
    except (json.JSONDecodeError, UnicodeDecodeError):
        raise WeatherError("weather provider returned invalid JSON") from None
    if not isinstance(data, dict):
        raise WeatherError("weather provider returned an unexpected response shape")
    if data.get("error"):
        reason = str(data.get("reason") or "unknown provider error")
        raise WeatherError(f"weather provider error: {reason}")
    return data, source_url


def list_value(mapping: dict[str, Any], key: str, index: int) -> Any:
    values = mapping.get(key)
    if not isinstance(values, list) or index >= len(values):
        return None
    return values[index]


def normalize_days(payload: dict[str, Any]) -> list[dict[str, Any]]:
    daily = payload.get("daily")
    if not isinstance(daily, dict) or not isinstance(daily.get("time"), list) or not daily["time"]:
        raise WeatherError("weather provider returned no daily forecast")
    days = []
    for index, day_text in enumerate(daily["time"]):
        days.append(
            {
                "date": day_text,
                "weather_code": list_value(daily, "weather_code", index),
                "max_c": list_value(daily, "temperature_2m_max", index),
                "min_c": list_value(daily, "temperature_2m_min", index),
                "precipitation_probability_max": list_value(daily, "precipitation_probability_max", index),
                "wind_kmh_max": list_value(daily, "wind_speed_10m_max", index),
                "wind_gust_kmh_max": list_value(daily, "wind_gusts_10m_max", index),
                "sunrise": list_value(daily, "sunrise", index),
                "sunset": list_value(daily, "sunset", index),
            }
        )
    return days


def evidence_id(latitude: float, longitude: float, start: date, end: date, checked_at: str) -> str:
    material = f"{latitude:.6f}|{longitude:.6f}|{start.isoformat()}|{end.isoformat()}|{checked_at}"
    return "evidence-open-meteo-" + hashlib.sha256(material.encode("utf-8")).hexdigest()[:12]


def degraded_result(
    latitude: float,
    longitude: float,
    start: date,
    end: date,
    label: str | None,
    checked_at: str,
) -> dict[str, Any]:
    return {
        "capability_check": capability_check(
            "degraded",
            checked_at,
            f"requested dates are outside the rolling {MAX_FORECAST_DAYS}-day forecast window",
        ),
        "provider": "open-meteo",
        "checked_at": checked_at,
        "location": {"label": label, "latitude": latitude, "longitude": longitude},
        "requested_range": {"start_date": start.isoformat(), "end_date": end.isoformat()},
        "days": [],
        "fallback": {
            "status": "seasonal_context_required",
            "note": "Use seasonal climate context and schedule a departure-time forecast check.",
        },
    }


def build_forecast(
    latitude_value: Any,
    longitude_value: Any,
    start_text: str,
    end_text: str,
    label: str | None,
    timeout: float,
    checked_at: str | None = None,
    today: date | None = None,
) -> dict[str, Any]:
    latitude = coordinate(latitude_value, "latitude", -90, 90)
    longitude = coordinate(longitude_value, "longitude", -180, 180)
    start, end, outside = parse_window(start_text, end_text, today=today)
    timestamp = checked_at or checked_at_now()
    if outside:
        return degraded_result(latitude, longitude, start, end, label, timestamp)

    params = {
        "latitude": latitude,
        "longitude": longitude,
        "start_date": start.isoformat(),
        "end_date": end.isoformat(),
        "daily": ",".join(DAILY_FIELDS),
        "timezone": "auto",
    }
    payload, source_url = request_json(params, timeout)
    days = normalize_days(payload)
    source_id = evidence_id(latitude, longitude, start, end, timestamp)
    return {
        "capability_check": capability_check("available", timestamp, "daily forecast request succeeded"),
        "provider": "open-meteo",
        "checked_at": timestamp,
        "timezone": payload.get("timezone"),
        "elevation_m": payload.get("elevation"),
        "location": {"label": label, "latitude": latitude, "longitude": longitude},
        "requested_range": {"start_date": start.isoformat(), "end_date": end.isoformat()},
        "days": days,
        "evidence": {
            "id": source_id,
            "url": source_url,
            "title": "Open-Meteo Weather Forecast API",
            "publisher": "Open-Meteo",
            "source_type": "weather_api",
            "accessed_at": timestamp,
            "published_at": None,
            "supports": [],
        },
        "attribution": "Weather data by Open-Meteo.com, CC BY 4.0",
        "usage_notice": "The open-access endpoint is for non-commercial use; commercial users need an eligible provider plan.",
    }


def run_probe(timeout: float, checked_at: str | None = None, today: date | None = None) -> tuple[dict[str, Any], int]:
    current = today or date.today()
    timestamp = checked_at or checked_at_now()
    try:
        result = build_forecast(
            39.9042,
            116.4074,
            current.isoformat(),
            current.isoformat(),
            "capability-probe",
            timeout,
            checked_at=timestamp,
            today=current,
        )
    except WeatherError as exc:
        return capability_check("unavailable", timestamp, str(exc)), 2
    return result["capability_check"], 0


def parser() -> argparse.ArgumentParser:
    root = argparse.ArgumentParser(description="Fetch normalized daily weather forecasts without a required API key.")
    root.add_argument("--timeout", type=float, default=15.0, help="HTTP timeout in seconds (default: 15)")
    subcommands = root.add_subparsers(dest="command", required=True)
    subcommands.add_parser("probe", help="Run a minimal real forecast request")
    forecast = subcommands.add_parser("forecast", help="Fetch a daily forecast for one coordinate")
    forecast.add_argument("--lat", required=True, help="WGS84 latitude")
    forecast.add_argument("--lon", required=True, help="WGS84 longitude")
    forecast.add_argument("--start-date", required=True, help="YYYY-MM-DD")
    forecast.add_argument("--end-date", required=True, help="YYYY-MM-DD; maximum 16 inclusive days")
    forecast.add_argument("--label", help="Optional location label copied to output")
    return root


def emit(payload: dict[str, Any]) -> None:
    print(json.dumps(payload, ensure_ascii=False, indent=2, sort_keys=True))


def main(argv: list[str] | None = None) -> int:
    args = parser().parse_args(argv)
    if args.timeout <= 0:
        emit({"error": {"code": "INVALID_INPUT", "message": "timeout must be greater than zero"}})
        return 2
    if args.command == "probe":
        payload, exit_code = run_probe(args.timeout)
        emit(payload)
        return exit_code
    try:
        result = build_forecast(
            args.lat,
            args.lon,
            args.start_date,
            args.end_date,
            args.label,
            args.timeout,
        )
    except WeatherInputError as exc:
        emit({"error": {"code": "INVALID_INPUT", "message": str(exc)}})
        return 2
    except WeatherError as exc:
        timestamp = checked_at_now()
        emit(
            {
                "capability_check": capability_check("unavailable", timestamp, str(exc)),
                "error": {"code": "WEATHER_REQUEST_FAILED", "message": str(exc)},
            }
        )
        return 2
    emit(result)
    return 0


if __name__ == "__main__":
    sys.exit(main())
