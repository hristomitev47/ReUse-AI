"""Плъзгащ се прозорец в паметта: по IP и по потребител, с HTTP 429 + Retry-After.

Важи за ЕДИН процес. При няколко инстанции/воркъри трябва общо хранилище (напр. Redis).
"""
import ipaddress
import logging
import math
import threading
import time
from collections import deque

from fastapi import Depends, HTTPException, Request

from .config import get_settings
from .deps import get_current_user
from .models import User

_MAX_KEYS = 20_000
log = logging.getLogger("reuse_ai.ratelimit")
_warned_proxies: set[str] = set()


class SlidingWindowLimiter:
    def __init__(self) -> None:
        self._hits: dict[tuple[str, str], tuple[int, deque[float]]] = {}
        self._lock = threading.Lock()

    def _queue(self, bucket: str, key: str, window: int, now: float) -> deque[float]:
        entry = self._hits.get((bucket, key))
        if entry is None:
            if len(self._hits) >= _MAX_KEYS:
                self._sweep(now)
            entry = self._hits[(bucket, key)] = (window, deque())
        q = entry[1]
        while q and now - q[0] >= window:
            q.popleft()
        return q

    def _sweep(self, now: float) -> None:
        for k, (window, q) in list(self._hits.items()):
            if not q or now - q[-1] >= window:
                del self._hits[k]
        # Ако всички са активни (масирана атака), изхвърляме най-старите, за да не расте паметта.
        while len(self._hits) >= _MAX_KEYS:
            del self._hits[next(iter(self._hits))]

    def acquire(self, bucket: str, key: str, limit: int, window: int, *, record: bool = True) -> int | None:
        """None = позволено; иначе секунди до следващ опит."""
        now = time.monotonic()
        with self._lock:
            q = self._queue(bucket, key, window, now)
            if len(q) >= limit:
                return max(1, math.ceil(window - (now - q[0]))) if q else window
            if record:
                q.append(now)
        return None

    def forget(self, bucket: str, key: str) -> None:
        with self._lock:
            self._hits.pop((bucket, key), None)

    def reset(self) -> None:
        with self._lock:
            self._hits.clear()


limiter = SlidingWindowLimiter()


def too_many(retry_after: int, detail: str = "Твърде много заявки. Опитай отново след малко.") -> HTTPException:
    return HTTPException(status_code=429, detail=detail, headers={"Retry-After": str(retry_after)})


def _networks() -> list:
    out = []
    for item in get_settings().trusted_proxies.split(","):
        if item.strip():
            out.append(ipaddress.ip_network(item.strip(), strict=False))
    return out


def _is_trusted(address: str, networks: list) -> bool:
    try:
        ip = ipaddress.ip_address(address)
    except ValueError:
        return False
    return any(ip in n for n in networks)


def from_local_proxy(peer: str) -> bool:
    return peer in ("127.0.0.1", "::1") or _is_trusted(peer, _networks())


def client_ip(request: Request) -> str:
    """X-Forwarded-For се чете САМО ако директният клиент е в TRUSTED_PROXIES. X-Real-IP не се ползва."""
    peer = request.client.host if request.client else "unknown"
    networks = _networks()
    if (get_settings().trust_cloudflare_headers and request.headers.get("cf-connecting-ip") and not from_local_proxy(peer)
            and not _warned_proxies):
        _warned_proxies.add(peer)  # веднъж: иначе всички клиенти зад това прокси тихо делят един лимит
        log.warning("CF-Connecting-IP идва от %s, който не е в TRUSTED_PROXIES. Ако това е проксито на хостинга, "
                    "добави мрежата му — сега всички клиенти зад него делят едни лимити.", peer)
    if get_settings().trust_cloudflare_headers and from_local_proxy(peer):
        # cloudflared се свързва локално и Cloudflare презаписва тази заглавка. От друг адрес не се слуша.
        connecting = request.headers.get("cf-connecting-ip", "").strip()
        try:
            return str(ipaddress.ip_address(connecting))
        except ValueError:
            return peer
    if not networks or not _is_trusted(peer, networks):
        return peer
    # Отдясно наляво: първият адрес, който не е наше прокси. Лявата част се подправя лесно от клиента.
    for hop in reversed(request.headers.get("x-forwarded-for", "").split(",")):
        hop = hop.strip()
        try:
            ipaddress.ip_address(hop)
        except ValueError:
            return peer
        if not _is_trusted(hop, networks):
            return hop
    return peer


def ip_limit(bucket: str, setting: str, window: int):
    def dependency(request: Request) -> None:
        retry = limiter.acquire(f"{bucket}:ip", client_ip(request), getattr(get_settings(), setting), window)
        if retry:
            raise too_many(retry)

    return dependency


def user_limit(bucket: str, setting: str, window: int):
    def dependency(user: User = Depends(get_current_user)) -> None:
        retry = limiter.acquire(f"{bucket}:user", str(user.id), getattr(get_settings(), setting), window)
        if retry:
            raise too_many(retry)

    return dependency
