"""Истински uvicorn процес със СЪЩИТЕ настройки като start-backend.bat (app.serve) + сурови HTTP заявки."""
import os
import socket
import subprocess
import sys
import threading
import time
import uuid

import httpx
import pytest
from sqlalchemy import text

from app.db import engine
from app.security import create_token
from conftest import BACKEND, PASSWORD, bidx, image_bytes


def free_port() -> int:
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        return s.getsockname()[1]


@pytest.fixture(scope="module")
def server(client):  # client гарантира, че тестовата база е готова
    port = free_port()
    env = dict(os.environ, API_PORT=str(port), API_HOST="127.0.0.1", RATE_LOGIN_PER_MIN="3",
               GEMINI_API_KEY="test-key-not-real", PYTHONPATH=str(BACKEND), PYTHONIOENCODING="utf-8")
    process = subprocess.Popen(
        [sys.executable, "-c", "from app import serve; serve.main('tests.live_app:app')"],
        cwd=BACKEND, env=env, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
    )
    base = f"http://127.0.0.1:{port}"
    try:
        for _ in range(150):
            try:
                if httpx.get(f"{base}/api/health", timeout=1).status_code == 200:
                    break
            except httpx.HTTPError:
                time.sleep(0.2)
        else:
            pytest.fail("uvicorn не стартира")
        yield port, base
    finally:
        process.terminate()
        process.wait(15)


def raw(port: int, request: bytes) -> bytes:
    with socket.create_connection(("127.0.0.1", port), timeout=10) as s:
        s.sendall(request)
        data = b""
        try:
            while chunk := s.recv(4096):
                data += chunk
                if b"\r\n\r\n" in data:
                    break
        except (TimeoutError, ConnectionError):
            pass
        return data


def status_of(response: bytes) -> int:
    return int(response.split(b" ", 2)[1])


def test_no_server_banner_and_headers_present(server):
    _, base = server
    h = httpx.get(f"{base}/api/health").headers
    assert "server" not in h and h["x-content-type-options"] == "nosniff"


def test_spoofed_forwarded_headers_do_not_reset_the_rate_limit(server):
    _, base = server
    codes = [
        httpx.post(f"{base}/api/auth/login", json={"email": f"{uuid.uuid4().hex}@example.com", "password": "x1"},
                   headers={"X-Forwarded-For": f"198.51.100.{i}"}).status_code
        for i in range(5)
    ]
    assert codes == [401, 401, 401, 429, 429]


@pytest.mark.parametrize("name,head", [
    ("CL + TE", b"Content-Length: 4\r\nTransfer-Encoding: chunked\r\n"),
    ("two different CL", b"Content-Length: 4\r\nContent-Length: 40\r\n"),
    ("obfuscated TE", b"Transfer-Encoding: xchunked\r\n"),
    ("space before colon", b"Content-Length : 4\r\n"),
])
def test_request_smuggling_vectors_rejected(server, name, head):
    port, _ = server
    response = raw(port, b"POST /api/health HTTP/1.1\r\nHost: 127.0.0.1\r\n" + head + b"\r\n0\r\n\r\n")
    assert response and status_code_is_rejection(status_of(response)), f"{name}: {response[:80]!r}"


def status_code_is_rejection(status: int) -> bool:
    return status in (400, 501)


def test_http2_is_not_spoken(server):
    port, _ = server
    response = raw(port, b"PRI * HTTP/2.0\r\n\r\nSM\r\n\r\n")
    assert not response.startswith(b"HTTP/2") and (not response or status_of(response) >= 400)


def test_oversized_header_block_rejected(server):
    port, _ = server
    response = raw(port, b"GET /api/health HTTP/1.1\r\nHost: 127.0.0.1\r\nX-Big: " + b"a" * 40_000)
    assert status_of(response) >= 400


def test_websocket_upgrade_is_refused(server):
    port, _ = server
    response = raw(port, b"GET /api/health HTTP/1.1\r\nHost: 127.0.0.1\r\nUpgrade: websocket\r\nConnection: Upgrade\r\n"
                         b"Sec-WebSocket-Key: dGhlIHNhbXBsZSBub25jZQ==\r\nSec-WebSocket-Version: 13\r\n\r\n")
    assert status_of(response) != 101 and b"sec-websocket-accept" not in response.lower()


def test_slow_ai_call_does_not_freeze_the_server(server):
    _, base = server
    email = f"{uuid.uuid4().hex}@example.com"
    assert httpx.post(f"{base}/api/auth/register", timeout=10, json={
        "email": email, "password": PASSWORD, "display_name": "Жив тест"}).json()["requires_verification"] is True
    with engine.connect() as con:  # кодът отива по имейл; тук подписваме токен със същия тестов секрет
        user_id = con.execute(text("SELECT id FROM users WHERE email_blind_index=:e"), {"e": bidx(email)}).scalar_one()
    token = create_token(str(user_id), "user")
    result = {}

    def scan():
        result["response"] = httpx.post(f"{base}/api/scans/analyze", timeout=20, headers={"Authorization": f"Bearer {token}"},
                                        files={"file": ("a.jpg", image_bytes(), "image/jpeg")})

    thread = threading.Thread(target=scan)
    thread.start()
    time.sleep(1)  # AI вече "мисли" (3 s)
    start = time.perf_counter()
    health = httpx.get(f"{base}/api/health", timeout=5)
    elapsed = time.perf_counter() - start
    still_running = thread.is_alive()
    thread.join(20)
    assert health.status_code == 200 and still_running and elapsed < 1.0
    assert result["response"].status_code == 200
