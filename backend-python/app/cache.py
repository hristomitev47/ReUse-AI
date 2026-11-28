"""Малък TTL кеш в паметта за често четени отговори; записите го инвалидират. Важи за един процес."""
import threading
import time
from collections.abc import Callable
from typing import Any


class TTLCache:
    def __init__(self) -> None:
        self._data: dict[str, tuple[float, Any]] = {}
        self._generation: dict[str, int] = {}
        self._lock = threading.Lock()

    def get_or_set(self, key: str, ttl: float, factory: Callable[[], Any]) -> Any:
        with self._lock:
            hit = self._data.get(key)
            if hit and hit[0] > time.monotonic():
                return hit[1]
            generation = self._generation.get(key, 0)
        value = factory()
        with self._lock:
            # Ако междувременно е имало запис (invalidate), не кешираме вече остарелия резултат.
            if self._generation.get(key, 0) == generation:
                self._data[key] = (time.monotonic() + ttl, value)
        return value

    def invalidate(self, *keys: str) -> None:
        with self._lock:
            for key in keys:
                self._data.pop(key, None)
                self._generation[key] = self._generation.get(key, 0) + 1

    def clear(self) -> None:
        self.invalidate(*list(self._data))


cache = TTLCache()
DASHBOARD = "admin:dashboard"
SYSTEM_SETTINGS = "admin:settings"
PUBLIC_STATS = "public:stats"
PUBLIC_CONFIG = "public:config"
