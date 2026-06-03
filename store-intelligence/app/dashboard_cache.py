"""Short TTL cache for expensive dashboard analytics."""

from __future__ import annotations

import time
from typing import Any

from app.config import settings

_CACHE: dict[str, tuple[float, Any]] = {}


def get_cached(key: str) -> Any | None:
    entry = _CACHE.get(key)
    if not entry:
        return None
    ts, value = entry
    if time.monotonic() - ts > settings.dashboard_cache_ttl_seconds:
        _CACHE.pop(key, None)
        return None
    return value


def set_cached(key: str, value: Any) -> None:
    _CACHE[key] = (time.monotonic(), value)


def invalidate_store(store_id: str) -> None:
    prefix = f"dashboard:{store_id}"
    for key in list(_CACHE.keys()):
        if key.startswith(prefix):
            _CACHE.pop(key, None)
