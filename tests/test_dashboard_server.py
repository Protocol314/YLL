"""로컬 합성 재생 HTTP 경계의 읽기 전용 동작 검사."""

from __future__ import annotations

import http.client
import io
import json
import threading
import time
from pathlib import Path
from types import SimpleNamespace

import pytest

from yll.dashboard import server as dashboard
from yll.dashboard.live import LiveState


class DummyReplay:
    def session(self) -> dict[str, int]:
        return {"frame_count": 2}

    def snapshot(self, index: int) -> dict[str, object]:
        if index not in (0, 1):
            raise IndexError(index)
        return {"index": index, "range_m": None, "range_source": "UNKNOWN"}

    def verification_snapshot(self, scene_id: str = "near-obstacle-08m") -> dict[str, str]:
        if scene_id not in {"near-obstacle-08m", "below-plane-obstacle"}:
            raise KeyError(scene_id)
        return {"data_kind": "synthetic_verification", "scene_id": scene_id}


@pytest.fixture
def http_server(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> SimpleNamespace:
    monkeypatch.setattr(dashboard, "WEB_DIR", tmp_path)
    for name in ("index.html", "styles.css", "app.js"):
        (tmp_path / name).write_text(name, encoding="utf-8")
    return SimpleNamespace(
        server_address=("127.0.0.1", 8765),
        server_port=8765,
        provider=DummyReplay(),
        provider_lock=threading.Lock(),
        token="test-token",
    )


class MemorySocket:
    def __init__(self, request: bytes) -> None:
        self.request = request
        self.response = bytearray()

    def makefile(self, mode: str, *args: object, **kwargs: object) -> io.BytesIO:
        return io.BytesIO(self.request)

    def sendall(self, data: bytes) -> None:
        self.response.extend(data)


def get(
    server: SimpleNamespace,
    path: str,
    headers: dict[str, str] | None = None,
    method: str = "GET",
    body: bytes = b"",
) -> tuple[int, http.client.HTTPMessage, bytes]:
    values = {"Host": f"127.0.0.1:{server.server_port}"}
    if body:
        values["Content-Length"] = str(len(body))
    values.update(headers or {})
    header_lines = "".join(f"{key}: {value}\r\n" for key, value in values.items())
    request = f"{method} {path} HTTP/1.0\r\n{header_lines}\r\n".encode("latin-1") + body
    sock = MemorySocket(request)
    dashboard.DashboardHandler(sock, ("127.0.0.1", 1234), server)
    result_socket = MemorySocket(bytes(sock.response))
    response = http.client.HTTPResponse(result_socket)
    response.begin()
    return response.status, response.headers, response.read()


def test_static_allowlist_and_security_headers(http_server: SimpleNamespace) -> None:
    for path in ("/", "/index.html", "/styles.css", "/app.js"):
        status, headers, _ = get(http_server, path)
        assert status == 200
        assert headers["Cache-Control"] == "no-store"
        assert headers["X-Content-Type-Options"] == "nosniff"
        assert "default-src 'self'" in headers["Content-Security-Policy"]
        assert "frame-ancestors 'none'" in headers["Content-Security-Policy"]
        assert headers["Referrer-Policy"] == "no-referrer"
    for path in ("/.git/config", "/../server.py", "/%2e%2e/server.py", "/api/unknown"):
        assert get(http_server, path)[0] == 404


def test_api_requires_token_and_authorized_frame(http_server: SimpleNamespace) -> None:
    for token in (None, "wrong", "é", "a" * 129):
        headers = {} if token is None else {"X-YLL-Token": token}
        assert get(http_server, "/api/session", headers)[0] == 403
        assert get(http_server, "/api/verification", headers)[0] == 403
        assert get(http_server, "/api/verification?scene=below-plane-obstacle", headers)[0] == 403
    headers = {"X-YLL-Token": http_server.token}
    status, _, body = get(http_server, "/api/session", headers)
    assert status == 200
    assert json.loads(body) == {"frame_count": 2}
    status, _, body = get(http_server, "/api/frame?index=1", headers)
    assert status == 200
    assert json.loads(body) == {"index": 1, "range_m": None, "range_source": "UNKNOWN"}
    status, _, body = get(http_server, "/api/verification", headers)
    assert status == 200
    assert json.loads(body) == {
        "data_kind": "synthetic_verification",
        "scene_id": "near-obstacle-08m",
    }
    status, _, body = get(http_server, "/api/verification?scene=below-plane-obstacle", headers)
    assert status == 200
    assert json.loads(body)["scene_id"] == "below-plane-obstacle"


@pytest.mark.parametrize(
    "path",
    [
        "/api/frame",
        "/api/frame?index=",
        "/api/frame?index=-1",
        "/api/frame?index=1.0",
        "/api/frame?index=2",
        "/api/frame?index=1234567",
        "/api/frame?index=0&index=1",
        "/api/frame?index=0&extra=1",
        "/api/session?index=0",
        "/api/verification?index=0",
        "/api/verification?scene=",
        "/api/verification?scene=unknown",
        "/api/verification?scene=below-plane-obstacle&scene=near-obstacle-08m",
    ],
)
def test_invalid_queries_are_rejected(http_server: SimpleNamespace, path: str) -> None:
    assert get(http_server, path, {"X-YLL-Token": http_server.token})[0] == 400


def test_host_and_write_methods_are_rejected(http_server: SimpleNamespace) -> None:
    assert get(http_server, "/", {"Host": "attacker.example"})[0] == 403
    assert get(http_server, "/api/session", method="POST")[0] in (400, 403, 404, 405, 501)


def test_live_routes_only_serve_allowed_client_and_matching_preview(http_server) -> None:
    http_server.live = SimpleNamespace(
        status=lambda: {"available": True},
        snapshot=lambda: {"camera": {"seq": 7}},
        preview=lambda seq: b"jpeg" if seq == 7 else None,
    )
    http_server.allowed_client_ips = {"127.0.0.1"}
    assert get(http_server, "/api/live/status")[0] == 200
    status, _, body = get(http_server, "/api/live/frame")
    assert status == 200 and json.loads(body)["camera"]["seq"] == 7
    status, headers, body = get(http_server, "/api/live/preview?seq=7")
    assert status == 200 and headers["Content-Type"] == "image/jpeg" and body == b"jpeg"
    assert headers["Cross-Origin-Resource-Policy"] == "same-origin"
    assert get(http_server, "/api/live/preview?seq=8")[0] == 404
    assert get(http_server, "/api/live/preview?seq=7&seq=8")[0] == 400
    assert get(http_server, "/api/live/preview?seq=7", {"Sec-Fetch-Site": "cross-site"})[0] == 403
    assert get(http_server, "/api/session", {"X-YLL-Token": http_server.token})[0] == 404
    http_server.allowed_client_ips = {"192.168.0.10"}
    assert get(http_server, "/")[0] == 403
    assert get(http_server, "/api/live/preview?seq=7")[0] == 403


def test_fast_preview_uses_live_authorization_and_avoids_repeated_jpegs(http_server) -> None:
    state = LiveState(dashboard.load_fusion_config("configs/fusion.yaml"), fast_preview=True)
    http_server.live = state
    assert json.loads(get(http_server, "/api/live/status")[2])["fast_preview"] is True
    assert get(http_server, "/api/live/preview")[0] == 204
    state.update_preview(b"jpeg", stamp_ns=time.time_ns(), control_revision=0)
    status, headers, body = get(http_server, "/api/live/preview?after=0")
    assert status == 200 and headers["Content-Type"] == "image/jpeg" and body == b"jpeg"
    assert headers["Cache-Control"] == "no-store"
    assert headers["X-YLL-Preview-Sequence"] == "1"
    assert headers["X-YLL-Control-Revision"] == "0"
    assert headers["X-YLL-Session-ID"] == state.session_id
    status, _, body = get(http_server, "/api/live/preview?after=1")
    assert status == 204 and body == b""
    assert get(http_server, "/api/live/preview?seq=1")[0] == 404
    assert get(http_server, "/api/live/preview?after=1&seq=1")[0] == 400
    assert get(http_server, "/api/live/preview?after=-1")[0] == 400
    assert get(http_server, "/api/live/preview?after=")[0] == 400
    assert get(http_server, "/api/live/preview", {"Sec-Fetch-Site": "cross-site"})[0] == 403
    state.set_controls(camera=False, lidar=True, ai=False)
    assert get(http_server, "/api/live/preview")[0] == 204


@pytest.mark.parametrize("bind, clients", [
    ("0.0.0.0", ("192.168.1.2",)), ("192.168.1.1", ()), ("127.0.0.1", ("8.8.8.8",)),
])
def test_live_bind_requires_explicit_private_allowlist(bind, clients) -> None:
    live = LiveState(dashboard.load_fusion_config("configs/fusion.yaml"))
    with pytest.raises(ValueError):
        dashboard.DashboardServer(0, live=live, bind=bind, clients=clients)


@pytest.fixture
def live_controls_server(http_server):
    http_server.live = LiveState(dashboard.load_fusion_config("configs/fusion.yaml"))
    return http_server


def _control_headers(server) -> dict[str, str]:
    return {
        "Origin": "http://127.0.0.1:8765",
        "X-YLL-Control": server.token,
        "Content-Type": "application/json; charset=utf-8",
    }


def test_live_controls_use_private_status_token_and_revision(live_controls_server):
    server = live_controls_server
    status, headers, body = get(server, "/api/live/status")
    assert status == 200 and headers["Cache-Control"] == "no-store"
    data = json.loads(body)
    assert data["control_token"] == server.token
    assert data["controls"] == {
        "camera": True, "lidar": True, "ai": False, "ai_available": False, "revision": 0,
    }
    control_request = b'{"camera":false,"lidar":true,"ai":false}'
    for _ in range(2):
        status, _, body = get(
            server, "/api/live/controls", _control_headers(server), "POST", control_request,
        )
        assert status == 200
        assert json.loads(body)["controls"] == {**data["controls"], "camera": False, "revision": 1}

    status, _, body = get(server, "/api/live/frame")
    assert status == 200
    assert "control_token" not in json.loads(body)
    assert json.loads(body)["controls"]["revision"] == 1
    assert get(server, "/api/live/controls")[0] == 404
    assert get(
        server, "/api/live/frame", _control_headers(server), "POST", control_request,
    )[0] == 404


@pytest.mark.parametrize("replacement", [
    {"Host": "attacker.example"}, {"Origin": "http://localhost:8765"}, {"Origin": "null"},
    {"X-YLL-Control": "wrong"}, {"X-YLL-Control": "é"}, {"Sec-Fetch-Site": "cross-site"},
])
def test_live_controls_require_matching_host_origin_and_token(live_controls_server, replacement):
    server = live_controls_server
    headers = {**_control_headers(server), **replacement}
    payload = b'{"camera":false,"lidar":true,"ai":false}'
    assert get(server, "/api/live/controls", headers, "POST", payload)[0] == 403
    assert server.live.controls().revision == 0


def test_live_controls_deny_unlisted_clients_missing_proof_and_unavailable_ai(live_controls_server):
    server = live_controls_server
    headers = _control_headers(server)
    payload = b'{"camera":true,"lidar":true,"ai":true}'
    for field in ("Origin", "X-YLL-Control"):
        without_required = {name: value for name, value in headers.items() if name != field}
        assert get(server, "/api/live/controls", without_required, "POST", payload)[0] == 403
    assert get(server, "/api/live/controls", headers, "POST", payload)[0] == 409
    server.allowed_client_ips = {"192.168.1.2"}
    assert get(server, "/api/live/status")[0] == 403
    assert get(server, "/api/live/controls", headers, "POST", payload)[0] == 403
    assert server.live.controls().revision == 0


@pytest.mark.parametrize(("payload", "replacement", "expected"), [
    (b'{"camera":true,"lidar":true,"ai":0}', {}, 400),
    (b'{"camera":true,"lidar":true}', {}, 400),
    (b'{"camera":true,"lidar":true,"ai":false,"extra":false}', {}, 400),
    (b'{"camera":true,"lidar":true,"ai":false,"ai":true}', {}, 400),
    (b'{"camera":true,"lidar":true,"ai":false}', {"Content-Length": "100"}, 400),
    (b'{"camera":true,"lidar":true,"ai":false}', {"Transfer-Encoding": "chunked"}, 400),
    (b'{"camera":true,"lidar":true,"ai":false}', {"Content-Type": "text/plain"}, 415),
    (b" " * 257, {}, 413),
])
def test_live_controls_bound_and_validate_the_complete_bool_object(
    live_controls_server, payload, replacement, expected,
):
    server = live_controls_server
    headers = {**_control_headers(server), **replacement}
    assert get(server, "/api/live/controls", headers, "POST", payload)[0] == expected
    assert server.live.controls().revision == 0
