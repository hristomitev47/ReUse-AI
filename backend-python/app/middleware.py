"""ASGI middleware: защитни заглавки, отказ на WebSocket и строги ограничения на тялото на заявката."""
import asyncio

from starlette.datastructures import MutableHeaders
from starlette.responses import JSONResponse

from .config import get_settings
from .ratelimit import from_local_proxy

JSON_BODY_LIMIT = 256 * 1024
MULTIPART_OVERHEAD = 64 * 1024
UPLOAD_PATH = "/api/scans/analyze"


def security_headers(path: str) -> dict[str, str]:
    headers = {
        "X-Content-Type-Options": "nosniff",
        "X-Frame-Options": "DENY",
        "Referrer-Policy": "strict-origin-when-cross-origin",
        "Permissions-Policy": "geolocation=(), microphone=(), camera=()",
    }
    if path.startswith("/api/"):
        # Включва /api/auth/*, /api/admin/*, /api/profile — отговорите никога не се кешират от посредник.
        headers["Cache-Control"] = "no-store"
        headers["Vary"] = "Authorization"
        headers["Content-Security-Policy"] = "default-src 'none'; frame-ancestors 'none'"
    elif path.startswith("/uploads/"):
        headers["Cache-Control"] = "private, max-age=86400"
        headers["Content-Security-Policy"] = "default-src 'none'; sandbox"
    return headers


def _arrived_over_https(scope) -> bool:
    """Директен TLS, или X-Forwarded-Proto от локален cloudflared / доверено прокси."""
    if scope.get("scheme") == "https":
        return True
    s = get_settings()
    if not (s.trust_cloudflare_headers or s.trusted_proxies):
        return False
    peer = (scope.get("client") or ("", 0))[0]
    return from_local_proxy(peer) and (b"x-forwarded-proto", b"https") in [(k.lower(), v) for k, v in scope["headers"]]


class SecurityHeadersMiddleware:
    def __init__(self, app):
        self.app = app

    async def __call__(self, scope, receive, send):
        if scope["type"] == "websocket":
            # Приложението не ползва WebSocket — всяко ръкостискане се отхвърля.
            await send({"type": "websocket.close", "code": 1008})
            return
        if scope["type"] != "http":
            await self.app(scope, receive, send)
            return

        https = _arrived_over_https(scope)

        async def send_with_headers(message):
            if message["type"] == "http.response.start":
                headers = MutableHeaders(scope=message)
                if https:
                    headers["Strict-Transport-Security"] = "max-age=31536000; includeSubDomains"
                for name, value in security_headers(scope["path"]).items():
                    if name == "Vary":
                        headers.add_vary_header(value)
                    elif name == "Content-Security-Policy":
                        headers.setdefault(name, value)  # HTML страницата за отписване задава своя
                    else:
                        headers[name] = value
            await send(message)

        await self.app(scope, receive, send_with_headers)


class BodyLimitMiddleware:
    """Прочита тялото преди приложението: отказва прекалено голямо (413), бавно (408) и двусмислено (400)."""

    def __init__(self, app):
        self.app = app

    async def __call__(self, scope, receive, send):
        if scope["type"] != "http":
            await self.app(scope, receive, send)
            return

        s = get_settings()
        limit = s.max_upload_bytes + MULTIPART_OVERHEAD if scope["path"] == UPLOAD_PATH else JSON_BODY_LIMIT
        headers = {k.lower(): v for k, v in scope["headers"]}

        async def reject(status: int, detail: str):
            await JSONResponse({"detail": detail}, status_code=status, headers={"Connection": "close"})(scope, receive, send)

        length = headers.get(b"content-length")
        if length is not None and b"transfer-encoding" in headers:
            return await reject(400, "Двусмислена дължина на заявката.")  # request smuggling (CL.TE)
        if length is not None:
            if not length.isdigit():
                return await reject(400, "Невалиден Content-Length.")
            if int(length) > limit:
                return await reject(413, "Заявката е твърде голяма.")

        body = bytearray()
        disconnected = False
        try:
            async with asyncio.timeout(s.body_read_timeout_seconds):
                while True:
                    message = await receive()
                    if message["type"] == "http.disconnect":
                        disconnected = True
                        break
                    body += message.get("body", b"")
                    if len(body) > limit:
                        return await reject(413, "Заявката е твърде голяма.")
                    if not message.get("more_body", False):
                        break
        except TimeoutError:
            return await reject(408, "Изтече времето за изпращане на заявката.")
        if disconnected:
            return

        replayed = False

        async def replay():
            nonlocal replayed
            if not replayed:
                replayed = True
                return {"type": "http.request", "body": bytes(body), "more_body": False}
            return await receive()

        await self.app(scope, replay, send)
