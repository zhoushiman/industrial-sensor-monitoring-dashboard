from __future__ import annotations

import argparse
import json
import sys
import webbrowser
from functools import partial
from http import HTTPStatus
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.error import HTTPError, URLError
from urllib.parse import urlparse
from urllib.request import Request, urlopen


PROJECT_ROOT = Path(__file__).resolve().parent
DASHBOARD_DIR = PROJECT_ROOT / "dashboard"
DEFAULT_HOST = "0.0.0.0"
DEFAULT_PORT = 18080
DEFAULT_REFRESH_SECONDS = 30
PAGE_TITLE = "多源传感监测大屏"


class DashboardHandler(SimpleHTTPRequestHandler):
    backend_base_url = ""
    refresh_interval_ms = DEFAULT_REFRESH_SECONDS * 1000
    page_title = PAGE_TITLE
    local_origin = ""

    def end_headers(self) -> None:
        self.send_header("Cache-Control", "no-store, max-age=0")
        super().end_headers()

    def do_GET(self) -> None:
        parsed = urlparse(self.path)
        if parsed.path == "/runtime-config.js":
            self.serve_runtime_config()
            return
        if parsed.path == "/healthz":
            self.serve_health()
            return
        if parsed.path.startswith("/api/"):
            self.proxy_api_request(parsed.path, parsed.query)
            return
        super().do_GET()

    def serve_runtime_config(self) -> None:
        payload = {
            "pageTitle": self.page_title,
            "apiBasePath": "/api",
            "backendLabel": self.backend_base_url,
            "localOrigin": self.local_origin,
            "refreshIntervalMs": self.refresh_interval_ms,
            "defaultTimeUnit": "minute",
            "chartLimit": 12,
        }
        body = f"window.RUNTIME_CONFIG = {json.dumps(payload, ensure_ascii=False, indent=2)};\n"
        encoded = body.encode("utf-8")
        self.send_response(HTTPStatus.OK)
        self.send_header("Content-Type", "application/javascript; charset=utf-8")
        self.send_header("Content-Length", str(len(encoded)))
        self.end_headers()
        self.wfile.write(encoded)

    def serve_health(self) -> None:
        body = json.dumps(
            {
                "ok": True,
                "backend_base_url": self.backend_base_url,
                "refresh_interval_ms": self.refresh_interval_ms,
            },
            ensure_ascii=False,
        ).encode("utf-8")
        self.send_response(HTTPStatus.OK)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def proxy_api_request(self, path: str, query: str) -> None:
        target_url = f"{self.backend_base_url.rstrip('/')}{path}"
        if query:
            target_url = f"{target_url}?{query}"
        request = Request(
            target_url,
            headers={
                "Accept": "application/json, text/plain, */*",
                "User-Agent": "dashboard-proxy/1.0",
            },
            method="GET",
        )
        try:
            with urlopen(request, timeout=20) as response:
                payload = response.read()
                content_type = response.headers.get("Content-Type", "application/json; charset=utf-8")
                self.send_response(response.status)
                self.send_header("Content-Type", content_type)
                self.send_header("Content-Length", str(len(payload)))
                self.end_headers()
                self.wfile.write(payload)
        except HTTPError as error:
            payload = error.read() if hasattr(error, "read") else b""
            if not payload:
                payload = json.dumps(
                    {
                        "code": error.code,
                        "msg": f"Backend HTTP error: {error.reason}",
                    },
                    ensure_ascii=False,
                ).encode("utf-8")
            self.send_response(error.code)
            self.send_header("Content-Type", "application/json; charset=utf-8")
            self.send_header("Content-Length", str(len(payload)))
            self.end_headers()
            self.wfile.write(payload)
        except URLError as error:
            payload = json.dumps(
                {
                    "code": 502,
                    "msg": f"Unable to reach backend: {error.reason}",
                },
                ensure_ascii=False,
            ).encode("utf-8")
            self.send_response(HTTPStatus.BAD_GATEWAY)
            self.send_header("Content-Type", "application/json; charset=utf-8")
            self.send_header("Content-Length", str(len(payload)))
            self.end_headers()
            self.wfile.write(payload)
        except Exception as error:
            payload = json.dumps(
                {
                    "code": 500,
                    "msg": f"Proxy error: {error}",
                },
                ensure_ascii=False,
            ).encode("utf-8")
            self.send_response(HTTPStatus.INTERNAL_SERVER_ERROR)
            self.send_header("Content-Type", "application/json; charset=utf-8")
            self.send_header("Content-Length", str(len(payload)))
            self.end_headers()
            self.wfile.write(payload)

    def log_message(self, format_text: str, *args: object) -> None:
        sys.stdout.write(f"[dashboard] {self.address_string()} - {format_text % args}\n")


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="启动前端大屏本地服务")
    parser.add_argument("--backend", help="后端基础地址，例如 http://192.0.2.10:8000")
    parser.add_argument("--host", default=DEFAULT_HOST, help=f"本地监听地址，默认 {DEFAULT_HOST}")
    parser.add_argument("--port", type=int, help=f"本地监听端口，默认 {DEFAULT_PORT}")
    parser.add_argument("--refresh", type=int, help=f"自动刷新秒数，默认 {DEFAULT_REFRESH_SECONDS}")
    parser.add_argument("--no-browser", action="store_true", help="启动后不自动打开浏览器")
    return parser.parse_args()


def prompt_text(label: str, default_value: str) -> str:
    user_input = input(f"{label} [{default_value}]: ").strip()
    return user_input or default_value


def prompt_int(label: str, default_value: int) -> int:
    while True:
        user_input = input(f"{label} [{default_value}]: ").strip()
        if not user_input:
            return default_value
        try:
            value = int(user_input)
        except ValueError:
            print("请输入有效数字。")
            continue
        if value <= 0:
            print("请输入大于 0 的数字。")
            continue
        return value


def prompt_bool(label: str, default_value: bool) -> bool:
    suffix = "Y/n" if default_value else "y/N"
    user_input = input(f"{label} [{suffix}]: ").strip().lower()
    if not user_input:
        return default_value
    return user_input in {"y", "yes", "1", "true"}


def normalize_backend_url(raw_url: str) -> str:
    normalized = raw_url.strip().rstrip("/")
    parsed = urlparse(normalized)
    if parsed.scheme not in {"http", "https"} or not parsed.netloc:
        raise ValueError("后端地址必须以 http:// 或 https:// 开头，且包含主机和端口。")
    return normalized


def resolve_runtime_settings(args: argparse.Namespace) -> tuple[str, str, int, int, bool]:
    try:
        backend_url = normalize_backend_url(args.backend) if args.backend else normalize_backend_url(
            prompt_text("请输入后端基础地址（例如 http://192.0.2.10:8000）", "http://127.0.0.1:8000")
        )
    except ValueError as error:
        print(error)
        return resolve_runtime_settings(
            argparse.Namespace(
                backend=None,
                host=args.host,
                port=args.port,
                refresh=args.refresh,
                no_browser=args.no_browser,
            )
        )

    host = args.host or DEFAULT_HOST
    port = args.port or prompt_int("请输入本地服务端口", DEFAULT_PORT)
    refresh_seconds = args.refresh or prompt_int("请输入自动刷新秒数", DEFAULT_REFRESH_SECONDS)
    should_open_browser = False if args.no_browser else prompt_bool("启动后是否自动打开浏览器", True)
    return backend_url, host, port, refresh_seconds, should_open_browser


def run_server(backend_url: str, host: str, port: int, refresh_seconds: int, should_open_browser: bool) -> None:
    local_origin = f"http://{host}:{port}"
    DashboardHandler.backend_base_url = backend_url
    DashboardHandler.refresh_interval_ms = refresh_seconds * 1000
    DashboardHandler.page_title = PAGE_TITLE
    DashboardHandler.local_origin = local_origin

    if not DASHBOARD_DIR.exists():
        raise FileNotFoundError(f"未找到前端目录：{DASHBOARD_DIR}")

    handler = partial(DashboardHandler, directory=str(DASHBOARD_DIR))
    server = ThreadingHTTPServer((host, port), handler)

    print()
    print("大屏服务已准备完成：")
    print(f"- 监听地址：{local_origin}")
    print(f"- 后端地址：{backend_url}")
    print(f"- 自动刷新：{refresh_seconds} 秒")
    if host == "0.0.0.0":
        print("- 访问方式：请使用本机 IPv4 地址访问，例如 http://192.168.x.x:%d" % port)
    print()
    print("按 Ctrl + C 可停止服务。")

    if should_open_browser:
        webbrowser.open(local_origin)

    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print("\n正在关闭大屏服务...")
    finally:
        server.server_close()


def main() -> None:
    args = parse_args()
    backend_url, host, port, refresh_seconds, should_open_browser = resolve_runtime_settings(args)
    run_server(backend_url, host, port, refresh_seconds, should_open_browser)


if __name__ == "__main__":
    main()
