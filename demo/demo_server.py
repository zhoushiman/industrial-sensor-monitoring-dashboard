#!/usr/bin/env python3
"""Offline demo server for the sensor monitoring dashboard.

This file is a portfolio-friendly replay adapter, not the hardware collector.
It serves the static dashboard and a deterministic, synthetic /api/query
response so reviewers can inspect the UI without a PLC or MySQL instance.
"""

from __future__ import annotations

import argparse
import json
import math
import mimetypes
from datetime import datetime, timedelta
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs, urlparse


ROOT = Path(__file__).resolve().parent.parent
DASHBOARD = ROOT / "dashboard"

# The checked-in runtime-config.js is the original project's local-backend
# configuration. When serving the offline preview only, this response points
# the unchanged original frontend at the synthetic API on the same origin.
DEMO_RUNTIME_CONFIG = """window.RUNTIME_CONFIG = {
  pageTitle: "多源传感监测大屏",
  apiBasePath: "/api",
  backendLabel: "本地演示接口 /api",
  refreshIntervalMs: 30000,
  defaultTimeUnit: "minute",
  chartLimit: 12
};
"""

# Values are synthetic demo values for UI reproduction only.
DEMO_SENSORS = {
    "voltage": ("电压监测", "V", 230.1, 0.35),
    "current": ("电流监测", "A", 12.4, 0.18),
    "frequency": ("频率监测", "Hz", 50.0, 0.01),
    "power_factor": ("功率因数监测", "", 0.94, 0.004),
    "co2": ("CO₂ 浓度监测", "ppm", 462.0, 7.0),
    "temperature": ("温度监测", "°C", 31.7, 0.6),
    "humidity": ("湿度监测", "%", 69.4, 1.1),
    "x_axis_tilt_angle": ("X轴倾斜角度监测", "°", 0.02, 0.03),
    "y_axis_tilt_angle": ("Y轴倾斜角度监测", "°", 0.01, 0.02),
    "z_axis_tilt_angle": ("Z轴倾斜角度监测", "°", 0.0, 0.02),
    "noise_level": ("噪音监测", "dB", 63.0, 5.0),
    "total_active_energy": ("总有功电能监测", "kW·h", 128.6, 0.0),
    "total_water_usage": ("总用水量监测", "m³", 3.6, 0.0),
}

TIME_UNIT_SECONDS = {
    "second": 1, "sec": 1, "s": 1, "秒": 1, "秒级": 1,
    "minute": 60, "min": 60, "m": 60, "分钟": 60, "分钟级": 60,
    "hour": 3600, "h": 3600, "小时": 3600, "小时级": 3600,
    "day": 86400, "d": 86400, "天": 86400, "天级": 86400,
}


def demo_payload(sensor: str, time_unit: str, limit: int) -> dict:
    label, unit, base, amplitude = DEMO_SENSORS[sensor]
    bucket = TIME_UNIT_SECONDS.get(str(time_unit).lower())
    if bucket is None:
        raise ValueError("time_unit must be second/minute/hour/day")
    if limit < 1 or limit > 240:
        raise ValueError("limit must be between 1 and 240")
    now = datetime.now().replace(microsecond=0)
    categories = [
        (now - timedelta(seconds=bucket * (limit - 1 - i))).strftime("%Y-%m-%d %H:%M:%S")
        for i in range(limit)
    ]
    values = []
    for i in range(limit):
        if amplitude == 0:
            value = base
        else:
            wave = math.sin(i * 0.58) * amplitude * 0.58 + math.sin(i * 0.17 + 0.6) * amplitude * 0.24
            value = base + wave
            if base >= 0 and sensor != "x_axis_tilt_angle" and sensor != "y_axis_tilt_angle":
                value = max(0.0, value)
        values.append(round(value, 2))
    # Make the latest sample match the reference-style headline readings.
    headline = {
        "temperature": 32.2, "humidity": 70.5, "voltage": 230.1,
        "total_active_energy": 128.6, "total_water_usage": 3.6,
    }
    if limit >= 1 and sensor in headline:
        values[-1] = headline[sensor]
    return {
        "code": 200,
        "msg": "success",
        "data": {
            "categories": categories,
            "series": [{"name": label, "data": values, "unit": unit}],
        },
    }


class Handler(SimpleHTTPRequestHandler):
    def __init__(self, *args, **kwargs):
        super().__init__(*args, directory=str(DASHBOARD), **kwargs)

    def end_headers(self):
        self.send_header("Cache-Control", "no-store")
        super().end_headers()

    def do_GET(self):
        parsed = urlparse(self.path)
        if parsed.path == "/favicon.ico":
            # The original page has no favicon; answer quietly so preview
            # consoles stay clean without changing the original HTML.
            self.send_response(204)
            self.end_headers()
            return
        if parsed.path == "/api/health":
            self._json({"status": "ok", "mode": "demo", "synthetic_data": True})
            return
        if parsed.path == "/api/query":
            qs = parse_qs(parsed.query)
            sensor = qs.get("sensor", [""])[0]
            time_unit = qs.get("time_unit", ["minute"])[0]
            try:
                limit = int(qs.get("limit", ["12"])[0])
                if sensor not in DEMO_SENSORS:
                    raise ValueError(f"unknown demo sensor: {sensor}")
                self._json(demo_payload(sensor, time_unit, limit))
            except Exception as exc:
                self._json({"code": 500, "msg": str(exc), "data": {}})
            return
        if parsed.path == "/runtime-config.js":
            body = DEMO_RUNTIME_CONFIG.encode("utf-8")
            self.send_response(200)
            self.send_header("Content-Type", "application/javascript; charset=utf-8")
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)
            return
        if parsed.path == "/":
            self.path = "/index.html"
        return super().do_GET()

    def _json(self, payload: dict, status: int = 200):
        body = json.dumps(payload, ensure_ascii=False).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)


def main():
    parser = argparse.ArgumentParser(description="Run offline sensor dashboard demo")
    parser.add_argument("--port", type=int, default=18080)
    parser.add_argument("--host", default="127.0.0.1")
    args = parser.parse_args()
    server = ThreadingHTTPServer((args.host, args.port), Handler)
    print(f"Demo dashboard: http://{args.host}:{args.port}")
    print("Data is synthetic and for UI preview only. Press Ctrl+C to stop.")
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        server.server_close()


if __name__ == "__main__":
    main()
