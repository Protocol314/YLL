"""합성 실험 기록을 로컬 브라우저에 읽기 전용으로 제공한다."""

from __future__ import annotations

import argparse
import json
import logging
import secrets
import threading
import webbrowser
from http import HTTPStatus
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs, urlsplit

from yll.dashboard.replay import ReplayProvider

WEB_DIR = Path(__file__).resolve().parent / "web"
STATIC_FILES = {
    "/": ("index.html", "text/html; charset=utf-8"),
    "/index.html": ("index.html", "text/html; charset=utf-8"),
    "/styles.css": ("styles.css", "text/css; charset=utf-8"),
    "/app.js": ("app.js", "text/javascript; charset=utf-8"),
}
CONTENT_SECURITY_POLICY = (
    "default-src 'self'; script-src 'self'; style-src 'self'; "
    "img-src 'self' data:; connect-src 'self'; object-src 'none'; "
    "base-uri 'none'; frame-ancestors 'none'; form-action 'none'"
)


class DashboardServer(ThreadingHTTPServer):
    """루프백 이외의 인터페이스에는 바인딩하지 않는다."""

    daemon_threads = True

    def __init__(self, port: int, provider: ReplayProvider) -> None:
        self.provider = provider
        self.token = secrets.token_urlsafe(32)
        self.provider_lock = threading.Lock()
        super().__init__(("127.0.0.1", port), DashboardHandler)


class DashboardHandler(BaseHTTPRequestHandler):
    server: DashboardServer

    def log_message(self, format: str, *args: object) -> None:
        # 요청 URL이나 인증 헤더를 터미널에 기록하지 않는다.
        pass

    def _send(self, status: HTTPStatus, body: bytes, content_type: str) -> None:
        self.send_response(status)
        self.send_header("Content-Type", content_type)
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        self.send_header("X-Content-Type-Options", "nosniff")
        self.send_header("Content-Security-Policy", CONTENT_SECURITY_POLICY)
        self.send_header("Referrer-Policy", "no-referrer")
        self.send_header("X-Frame-Options", "DENY")
        self.send_header("Permissions-Policy", "camera=(), microphone=(), geolocation=()")
        self.end_headers()
        self.wfile.write(body)

    def _error(self, status: HTTPStatus, message: str) -> None:
        self._send(status, message.encode("utf-8"), "text/plain; charset=utf-8")

    def do_GET(self) -> None:
        port = self.server.server_address[1]
        if self.headers.get("Host") not in {f"127.0.0.1:{port}", f"localhost:{port}"}:
            self._error(HTTPStatus.FORBIDDEN, "접근할 수 없습니다.")
            return
        if len(self.path) > 256:
            self._error(HTTPStatus.BAD_REQUEST, "요청이 올바르지 않습니다.")
            return
        try:
            parsed = urlsplit(self.path)
        except ValueError:
            self._error(HTTPStatus.BAD_REQUEST, "요청이 올바르지 않습니다.")
            return
        if parsed.path in STATIC_FILES and not parsed.query:
            filename, content_type = STATIC_FILES[parsed.path]
            try:
                body = (WEB_DIR / filename).read_bytes()
            except OSError:
                self._error(HTTPStatus.INTERNAL_SERVER_ERROR, "화면을 불러올 수 없습니다.")
                return
            self._send(HTTPStatus.OK, body, content_type)
            return
        if parsed.path not in {"/api/session", "/api/frame", "/api/verification"}:
            self._error(HTTPStatus.NOT_FOUND, "요청한 항목이 없습니다.")
            return
        token = self.headers.get("X-YLL-Token", "")
        if (
            len(token) > 128
            or not token.isascii()
            or not secrets.compare_digest(token, self.server.token)
        ):
            self._error(HTTPStatus.FORBIDDEN, "접근할 수 없습니다.")
            return
        try:
            with self.server.provider_lock:
                if parsed.path == "/api/session" and not parsed.query:
                    result = self.server.provider.session()
                elif parsed.path == "/api/verification":
                    if not parsed.query:
                        result = self.server.provider.verification_snapshot()
                    else:
                        query = parse_qs(parsed.query, strict_parsing=True, max_num_fields=1)
                        scenes = query.get("scene", [])
                        if set(query) != {"scene"} or len(scenes) != 1:
                            raise ValueError("invalid verification scene")
                        result = self.server.provider.verification_snapshot(scenes[0])
                elif parsed.path == "/api/frame":
                    query = parse_qs(parsed.query, strict_parsing=True, max_num_fields=1)
                    indices = query.get("index", [])
                    if set(query) != {"index"} or len(indices) != 1:
                        raise ValueError("invalid index")
                    value = indices[0]
                    if not value.isascii() or not value.isdecimal() or len(value) > 6:
                        raise ValueError("invalid index")
                    result = self.server.provider.snapshot(int(value))
                else:
                    raise ValueError("invalid query")
            body = json.dumps(result, ensure_ascii=False, allow_nan=False).encode("utf-8")
        except (ValueError, IndexError, KeyError):
            self._error(HTTPStatus.BAD_REQUEST, "요청한 장면을 확인할 수 없습니다.")
            return
        except Exception:  # noqa: BLE001 - 서버 오류의 내부 경로는 응답에 노출하지 않는다.
            logging.exception("합성 재생 처리에 실패했습니다")
            self._error(HTTPStatus.INTERNAL_SERVER_ERROR, "재생 데이터를 불러올 수 없습니다.")
            return
        self._send(HTTPStatus.OK, body, "application/json; charset=utf-8")


def main() -> None:
    parser = argparse.ArgumentParser(description="YLL 합성 기록 로컬 대시보드")
    parser.add_argument("--port", type=int, default=8765, help="로컬 HTTP 포트 (기본 8765)")
    args = parser.parse_args()
    if not 1 <= args.port <= 65535:
        parser.error("포트는 1부터 65535까지 지정해야 합니다.")
    provider = ReplayProvider()
    server = DashboardServer(args.port, provider)
    # 토큰은 콘솔 로그에 남기지 않고 브라우저의 URL fragment로만 전달한다.
    opened = webbrowser.open(f"http://127.0.0.1:{args.port}/#token={server.token}")
    if not opened:
        print("브라우저를 열지 못했습니다. 기본 브라우저 설정을 확인하고 다시 실행하세요.")
        server.server_close()
        return
    print("합성 재생 대시보드를 기본 브라우저에서 열었습니다.", flush=True)
    print("종료: Ctrl+C", flush=True)
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        server.server_close()


if __name__ == "__main__":
    main()
