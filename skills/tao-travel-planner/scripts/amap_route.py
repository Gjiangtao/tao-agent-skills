#!/usr/bin/env python3

"""Resolve places and fetch driving routes from Amap Web Service APIs."""

from __future__ import annotations

import argparse
import getpass
import hashlib
import html
import json
import math
import os
import re
import secrets
import sys
import tempfile
import threading
import webbrowser
from datetime import datetime, timezone
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from typing import Any
from urllib.error import HTTPError, URLError
from urllib.parse import urlencode, urlsplit
from urllib.request import Request, urlopen


KEY_ENV = "AMAP_WEB_SERVICE_KEY"
CONFIG_PATH_ENV = "TAO_TRAVEL_PLANNER_CONFIG"
CONFIG_KEY = "amap_web_service_key"
CONFIG_PAGE = Path(__file__).resolve().parents[1] / "assets" / "amap-config.html"
GEOCODE_ENDPOINT = "https://restapi.amap.com/v3/geocode/geo"
DRIVING_ENDPOINT = "https://restapi.amap.com/v5/direction/driving"
ALLOWED_STRATEGIES = {0, 1, 2, *range(32, 46)}
COORDINATE_PATTERN = re.compile(
    r"^\s*([+-]?(?:\d+(?:\.\d*)?|\.\d+))\s*,\s*"
    r"([+-]?(?:\d+(?:\.\d*)?|\.\d+))\s*$"
)


class AmapError(RuntimeError):
    """Base error for safe, user-facing Amap failures."""


class AmapInputError(AmapError):
    """Raised when route inputs are invalid."""


def default_config_path() -> Path:
    override = os.environ.get(CONFIG_PATH_ENV)
    if override:
        return Path(override).expanduser()
    if sys.platform == "darwin":
        base = Path.home() / "Library" / "Application Support"
    elif os.name == "nt":
        base = Path(os.environ.get("APPDATA") or Path.home() / "AppData" / "Roaming")
    else:
        base = Path(os.environ.get("XDG_CONFIG_HOME") or Path.home() / ".config")
    return base / "tao-travel-planner" / "credentials.json"


def load_saved_key(path: Path | None = None) -> str | None:
    target = path or default_config_path()
    try:
        data = json.loads(target.read_text(encoding="utf-8"))
    except FileNotFoundError:
        return None
    except (OSError, json.JSONDecodeError, UnicodeDecodeError):
        raise AmapError(f"credential file is unreadable: {target}") from None
    key = data.get(CONFIG_KEY) if isinstance(data, dict) else None
    if not isinstance(key, str) or not key.strip():
        raise AmapError(f"credential file does not contain {CONFIG_KEY}: {target}")
    return key.strip()


def resolve_key() -> tuple[str | None, str | None]:
    environment_key = os.environ.get(KEY_ENV)
    if environment_key:
        return environment_key.strip(), "environment"
    saved_key = load_saved_key()
    return (saved_key, "user_config") if saved_key else (None, None)


def save_key(key: str, path: Path | None = None) -> Path:
    target = path or default_config_path()
    target.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
    os.chmod(target.parent, 0o700)
    temporary_path: Path | None = None
    try:
        with tempfile.NamedTemporaryFile(
            mode="w",
            encoding="utf-8",
            dir=target.parent,
            prefix=".credentials-",
            delete=False,
        ) as handle:
            temporary_path = Path(handle.name)
            os.chmod(temporary_path, 0o600)
            json.dump({CONFIG_KEY: key}, handle, ensure_ascii=False)
            handle.write("\n")
        os.replace(temporary_path, target)
        os.chmod(target, 0o600)
    except OSError as exc:
        if temporary_path is not None:
            temporary_path.unlink(missing_ok=True)
        raise AmapError(f"could not save credential file: {exc}") from None
    return target


def checked_at_now() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def capability_check(status: str, checked_at: str, note: str) -> dict[str, Any]:
    return {
        "capability": "map.route",
        "provider": "amap",
        "status": status,
        "checked_at": checked_at,
        "note": note,
    }


def format_coordinate(longitude: float, latitude: float) -> str:
    def render(value: float) -> str:
        return f"{value:.6f}".rstrip("0").rstrip(".")

    return f"{render(longitude)},{render(latitude)}"


def parse_coordinate(value: str) -> tuple[float, float] | None:
    match = COORDINATE_PATTERN.fullmatch(value)
    if not match:
        return None
    longitude, latitude = float(match.group(1)), float(match.group(2))
    if not -180 <= longitude <= 180:
        raise AmapInputError("longitude must be between -180 and 180")
    if not -90 <= latitude <= 90:
        raise AmapInputError("latitude must be between -90 and 90")
    return longitude, latitude


def request_json(endpoint: str, params: dict[str, Any], key: str, timeout: float) -> dict[str, Any]:
    query = {**params, "key": key, "output": "json"}
    request = Request(
        f"{endpoint}?{urlencode(query)}",
        headers={"User-Agent": "tao-travel-planner/0.1"},
    )
    try:
        with urlopen(request, timeout=timeout) as response:
            payload = response.read()
    except HTTPError as exc:
        raise AmapError(f"Amap request failed with HTTP {exc.code}") from None
    except (URLError, TimeoutError):
        raise AmapError("Amap request failed because the network was unavailable") from None

    try:
        data = json.loads(payload.decode("utf-8"))
    except (json.JSONDecodeError, UnicodeDecodeError):
        raise AmapError("Amap returned an invalid JSON response") from None
    if not isinstance(data, dict):
        raise AmapError("Amap returned an unexpected response shape")
    if data.get("status") != "1":
        info = str(data.get("info") or "unknown API error")
        infocode = str(data.get("infocode") or "unknown")
        raise AmapError(f"Amap API error {infocode}: {info}")
    return data


def geocode(address: str, city: str | None, key: str, timeout: float) -> dict[str, Any]:
    if not address.strip():
        raise AmapInputError("place must not be empty")
    params: dict[str, Any] = {"address": address}
    if city:
        params["city"] = city
    data = request_json(GEOCODE_ENDPOINT, params, key, timeout)
    geocodes = data.get("geocodes")
    if not isinstance(geocodes, list) or not geocodes:
        raise AmapError(f"Amap could not resolve the place: {address}")
    if len(geocodes) > 1:
        raise AmapError(f"Amap returned multiple matches for {address}; refine the address or city")
    item = geocodes[0]
    if not isinstance(item, dict):
        raise AmapError("Amap returned an unexpected geocode result")
    location = parse_coordinate(str(item.get("location") or ""))
    if location is None:
        raise AmapError("Amap geocode result did not contain valid coordinates")
    longitude, latitude = location
    return {
        "input": address,
        "formatted_address": item.get("formatted_address") or address,
        "longitude": longitude,
        "latitude": latitude,
        "adcode": item.get("adcode") or None,
        "level": item.get("level") or None,
        "resolution": "geocoded",
        "provider": "amap",
    }


def resolve_place(value: str, city: str | None, key: str, timeout: float) -> dict[str, Any]:
    coordinate = parse_coordinate(value)
    if coordinate is None:
        return geocode(value, city, key, timeout)
    longitude, latitude = coordinate
    return {
        "input": value,
        "formatted_address": None,
        "longitude": longitude,
        "latitude": latitude,
        "adcode": None,
        "level": None,
        "resolution": "provided_coordinates",
        "provider": "user",
    }


def required_number(value: Any, field: str) -> float:
    try:
        result = float(value)
    except (TypeError, ValueError):
        raise AmapError(f"Amap route result did not contain a valid {field}") from None
    if result < 0:
        raise AmapError(f"Amap route result contained a negative {field}")
    return result


def optional_number(value: Any) -> float | None:
    if value in (None, ""):
        return None
    try:
        result = float(value)
    except (TypeError, ValueError):
        return None
    return result if result >= 0 else None


def driving_routes(
    origin: dict[str, Any],
    destination: dict[str, Any],
    key: str,
    timeout: float,
    strategy: int,
) -> list[dict[str, Any]]:
    params = {
        "origin": format_coordinate(origin["longitude"], origin["latitude"]),
        "destination": format_coordinate(destination["longitude"], destination["latitude"]),
        "strategy": strategy,
        "show_fields": "cost",
    }
    data = request_json(DRIVING_ENDPOINT, params, key, timeout)
    route = data.get("route")
    paths = route.get("paths") if isinstance(route, dict) else None
    if not isinstance(paths, list) or not paths:
        raise AmapError("Amap did not return a driving route")

    parsed: list[dict[str, Any]] = []
    for index, path in enumerate(paths):
        if not isinstance(path, dict):
            continue
        cost = path.get("cost") if isinstance(path.get("cost"), dict) else {}
        distance_meters = required_number(path.get("distance"), "distance")
        duration_seconds = required_number(cost.get("duration"), "duration")
        tolls = optional_number(cost.get("tolls"))
        parsed.append(
            {
                "index": index,
                "distance_km": round(distance_meters / 1000, 1),
                "minutes": math.ceil(duration_seconds / 60),
                "tolls_cny": round(tolls, 2) if tolls is not None else None,
                "restriction": path.get("restriction") or None,
            }
        )
    if not parsed:
        raise AmapError("Amap did not return a usable driving route")
    return parsed


def evidence_id(origin: dict[str, Any], destination: dict[str, Any], strategy: int, checked_at: str) -> str:
    material = "|".join(
        [
            format_coordinate(origin["longitude"], origin["latitude"]),
            format_coordinate(destination["longitude"], destination["latitude"]),
            str(strategy),
            checked_at,
        ]
    )
    digest = hashlib.sha256(material.encode("utf-8")).hexdigest()[:12]
    return f"evidence-amap-route-{digest}"


def build_route_result(
    origin_value: str,
    destination_value: str,
    origin_city: str | None,
    destination_city: str | None,
    key: str,
    timeout: float,
    strategy: int,
    checked_at: str | None = None,
) -> dict[str, Any]:
    if strategy not in ALLOWED_STRATEGIES:
        raise AmapInputError("strategy must be one of 0, 1, 2, or 32 through 45")
    timestamp = checked_at or checked_at_now()
    origin = resolve_place(origin_value, origin_city, key, timeout)
    destination = resolve_place(destination_value, destination_city, key, timeout)
    routes = driving_routes(origin, destination, key, timeout, strategy)
    selected = routes[0]
    source_id = evidence_id(origin, destination, strategy, timestamp)
    return {
        "capability_check": capability_check("available", timestamp, "minimal driving route request succeeded"),
        "provider": "amap",
        "checked_at": timestamp,
        "request": {
            "origin": format_coordinate(origin["longitude"], origin["latitude"]),
            "destination": format_coordinate(destination["longitude"], destination["latitude"]),
            "strategy": strategy,
        },
        "origin": origin,
        "destination": destination,
        "selected_route_index": 0,
        "routes": routes,
        "leg": {
            "from": origin_value,
            "to": destination_value,
            "mode": "drive",
            "minutes": selected["minutes"],
            "distance_km": selected["distance_km"],
            "cost": selected["tolls_cny"],
            "status": "verified",
            "method": None,
            "evidence_ids": [source_id],
        },
        "evidence": {
            "id": source_id,
            "url": DRIVING_ENDPOINT,
            "title": "高德驾车路线规划 2.0",
            "publisher": "高德开放平台",
            "source_type": "map",
            "accessed_at": timestamp,
            "published_at": None,
            "supports": [],
            "query": {
                "origin": format_coordinate(origin["longitude"], origin["latitude"]),
                "destination": format_coordinate(destination["longitude"], destination["latitude"]),
                "strategy": strategy,
            },
        },
    }


def run_probe(key: str | None, timeout: float, checked_at: str | None = None) -> tuple[dict[str, Any], int]:
    timestamp = checked_at or checked_at_now()
    if not key:
        return capability_check("unavailable", timestamp, f"{KEY_ENV} is not configured"), 2
    try:
        origin = resolve_place("116.434307,39.90909", None, key, timeout)
        destination = resolve_place("116.434446,39.90816", None, key, timeout)
        driving_routes(origin, destination, key, timeout, 32)
    except AmapError as exc:
        return capability_check("unavailable", timestamp, str(exc)), 2
    return capability_check("available", timestamp, "minimal driving route request succeeded"), 0


def configure_key(timeout: float) -> tuple[dict[str, Any], int]:
    try:
        key = getpass.getpass("请粘贴高德 Web 服务 Key（输入不会显示）：").strip()
    except (EOFError, KeyboardInterrupt):
        return {"configured": False, "error": {"code": "CONFIG_CANCELLED", "message": "configuration cancelled"}}, 2
    return configure_key_value(key, timeout)


def configure_key_value(key: str, timeout: float) -> tuple[dict[str, Any], int]:
    key = key.strip()
    if not key:
        return {"configured": False, "error": {"code": "INVALID_INPUT", "message": "请输入 Key"}}, 2
    if len(key) > 256:
        return {"configured": False, "error": {"code": "INVALID_INPUT", "message": "Key 长度异常"}}, 2
    probe, exit_code = run_probe(key, timeout)
    if exit_code != 0:
        return {
            "configured": False,
            "capability_check": probe,
            "error": {"code": "AMAP_KEY_REJECTED", "message": "Key 未通过高德真实路线请求，请检查 Key 类型和权限"},
        }, exit_code
    try:
        target = save_key(key)
    except AmapError as exc:
        return {"configured": False, "error": {"code": "CONFIG_WRITE_FAILED", "message": str(exc)}}, 2
    return {
        "configured": True,
        "provider": "amap",
        "credential_source": "user_config",
        "credential_file": str(target),
        "capability_check": probe,
    }, 0


def render_config_page(csrf_token: str) -> bytes:
    try:
        template = CONFIG_PAGE.read_text(encoding="utf-8")
    except OSError as exc:
        raise AmapError(f"could not load configuration page: {exc}") from None
    rendered = template.replace("{{CSRF_TOKEN}}", html.escape(csrf_token, quote=True))
    return rendered.encode("utf-8")


class ConfigServer(ThreadingHTTPServer):
    daemon_threads = True

    def __init__(self, address: tuple[str, int], timeout: float):
        super().__init__(address, ConfigHandler)
        self.config_timeout = timeout
        self.csrf_token = secrets.token_urlsafe(32)
        self.result_exit_code = 2


class ConfigHandler(BaseHTTPRequestHandler):
    server: ConfigServer

    def log_message(self, format: str, *args: Any) -> None:
        return

    def security_headers(self) -> None:
        self.send_header("Cache-Control", "no-store")
        self.send_header("Content-Security-Policy", "default-src 'self'; style-src 'unsafe-inline'; script-src 'unsafe-inline'; connect-src 'self'; img-src 'self' data:; frame-ancestors 'none'; base-uri 'none'; form-action 'self'")
        self.send_header("Referrer-Policy", "no-referrer")
        self.send_header("X-Content-Type-Options", "nosniff")

    def send_payload(self, status: int, payload: dict[str, Any]) -> None:
        body = json.dumps(payload, ensure_ascii=False).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.security_headers()
        self.end_headers()
        self.wfile.write(body)

    def do_GET(self) -> None:
        if urlsplit(self.path).path != "/":
            self.send_error(404)
            return
        try:
            body = render_config_page(self.server.csrf_token)
        except AmapError as exc:
            self.send_payload(500, {"configured": False, "error": {"code": "PAGE_LOAD_FAILED", "message": str(exc)}})
            return
        self.send_response(200)
        self.send_header("Content-Type", "text/html; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.security_headers()
        self.end_headers()
        self.wfile.write(body)

    def do_POST(self) -> None:
        if urlsplit(self.path).path != "/configure":
            self.send_error(404)
            return
        try:
            content_length = int(self.headers.get("Content-Length", "0"))
        except ValueError:
            self.send_payload(400, {"configured": False, "error": {"code": "INVALID_REQUEST", "message": "请求格式错误"}})
            return
        if content_length <= 0 or content_length > 4096:
            self.send_payload(413, {"configured": False, "error": {"code": "INVALID_REQUEST", "message": "请求长度异常"}})
            return
        try:
            data = json.loads(self.rfile.read(content_length).decode("utf-8"))
        except (json.JSONDecodeError, UnicodeDecodeError):
            self.send_payload(400, {"configured": False, "error": {"code": "INVALID_REQUEST", "message": "请求格式错误"}})
            return
        token = data.get("token") if isinstance(data, dict) else None
        if not isinstance(token, str) or not secrets.compare_digest(token, self.server.csrf_token):
            self.send_payload(403, {"configured": False, "error": {"code": "INVALID_TOKEN", "message": "页面已失效，请重新打开"}})
            return
        key = data.get("key") if isinstance(data, dict) else None
        if not isinstance(key, str):
            self.send_payload(400, {"configured": False, "error": {"code": "INVALID_INPUT", "message": "请输入 Key"}})
            return
        payload, exit_code = configure_key_value(key, self.server.config_timeout)
        self.server.result_exit_code = exit_code
        self.send_payload(200 if exit_code == 0 else 400, payload)
        if exit_code == 0:
            threading.Timer(1.0, self.server.shutdown).start()


def create_config_server(timeout: float) -> tuple[ConfigServer, str]:
    server = ConfigServer(("127.0.0.1", 0), timeout)
    host, port = server.server_address
    return server, f"http://{host}:{port}/"


def run_config_server(timeout: float, open_browser: bool = True) -> int:
    try:
        server, url = create_config_server(timeout)
    except OSError as exc:
        emit({"configured": False, "error": {"code": "SERVER_START_FAILED", "message": str(exc)}})
        return 2
    emit({"configuration_url": url, "binding": "loopback_only", "expires_in_minutes": 10})
    sys.stdout.flush()
    expiry = threading.Timer(600, server.shutdown)
    expiry.start()
    if open_browser:
        webbrowser.open(url)
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        return 2
    finally:
        expiry.cancel()
        server.server_close()
    return server.result_exit_code


def parser() -> argparse.ArgumentParser:
    root = argparse.ArgumentParser(description="Resolve places and fetch Amap driving routes as JSON.")
    root.add_argument("--timeout", type=float, default=15.0, help="HTTP timeout in seconds (default: 15)")
    subcommands = root.add_subparsers(dest="command", required=True)
    configure = subcommands.add_parser("configure", help="Open a local page to validate and save an Amap key")
    configure.add_argument("--terminal", action="store_true", help="Use a hidden terminal prompt instead of a web page")
    configure.add_argument("--no-open", action="store_true", help="Print the local URL without opening a browser")
    subcommands.add_parser("probe", help="Run a minimal real route request")

    route = subcommands.add_parser("route", help="Resolve two places and request a driving route")
    route.add_argument("--origin", required=True, help="Origin address or longitude,latitude")
    route.add_argument("--destination", required=True, help="Destination address or longitude,latitude")
    route.add_argument("--origin-city", help="Optional city constraint for origin geocoding")
    route.add_argument("--destination-city", help="Optional city constraint for destination geocoding")
    route.add_argument("--strategy", type=int, default=32, help="Amap driving strategy (default: 32)")
    return root


def emit(payload: dict[str, Any]) -> None:
    print(json.dumps(payload, ensure_ascii=False, indent=2, sort_keys=True))


def main(argv: list[str] | None = None) -> int:
    args = parser().parse_args(argv)
    if args.timeout <= 0:
        emit({"error": {"code": "INVALID_INPUT", "message": "timeout must be greater than zero"}})
        return 2
    if args.command == "configure":
        if args.terminal:
            payload, exit_code = configure_key(args.timeout)
            emit(payload)
            return exit_code
        return run_config_server(args.timeout, open_browser=not args.no_open)
    try:
        key, credential_source = resolve_key()
    except AmapError as exc:
        emit({"error": {"code": "CONFIG_READ_FAILED", "message": str(exc)}})
        return 2
    if args.command == "probe":
        payload, exit_code = run_probe(key, args.timeout)
        if credential_source:
            payload["credential_source"] = credential_source
        emit(payload)
        return exit_code
    if not key:
        timestamp = checked_at_now()
        emit(
            {
                "capability_check": capability_check("unavailable", timestamp, f"{KEY_ENV} is not configured"),
                "error": {
                    "code": "AMAP_KEY_MISSING",
                    "message": "Amap precision enhancement is not configured; core planning can continue with documented estimates. To enable it, run 'amap_route.py configure' or set AMAP_WEB_SERVICE_KEY",
                },
            }
        )
        return 2
    try:
        result = build_route_result(
            args.origin,
            args.destination,
            args.origin_city,
            args.destination_city,
            key,
            args.timeout,
            args.strategy,
        )
        result["credential_source"] = credential_source
    except AmapInputError as exc:
        emit({"error": {"code": "INVALID_INPUT", "message": str(exc)}})
        return 2
    except AmapError as exc:
        timestamp = checked_at_now()
        emit(
            {
                "capability_check": capability_check("unavailable", timestamp, str(exc)),
                "error": {"code": "AMAP_REQUEST_FAILED", "message": str(exc)},
            }
        )
        return 2
    emit(result)
    return 0


if __name__ == "__main__":
    sys.exit(main())
