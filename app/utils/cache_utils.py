import copy
import hashlib
import time
from typing import Any


CACHE_KEY_VERSION = "v1"

_CACHE_STORE: dict[str, dict[str, Any]] = {}


def build_text_hash(*parts: str) -> str:
    normalized_parts = [part if isinstance(part, str) else str(part) for part in parts]
    payload = "\n\n---CACHE-PART---\n\n".join(normalized_parts)
    return hashlib.sha256(payload.encode("utf-8")).hexdigest()


def build_cache_key(namespace: str, *parts: str, version: str = CACHE_KEY_VERSION) -> str:
    return f"{namespace}:{version}:{build_text_hash(*parts)}"


def get_cache_value(key: str) -> Any | None:
    entry = _CACHE_STORE.get(key)
    if entry is None:
        return None

    expires_at = entry.get("expires_at")
    if isinstance(expires_at, (int, float)) and expires_at <= time.time():
        _CACHE_STORE.pop(key, None)
        return None

    return copy.deepcopy(entry.get("value"))


def set_cache_value(key: str, value: Any, ttl_seconds: int) -> None:
    _CACHE_STORE[key] = {
        "value": copy.deepcopy(value),
        "expires_at": time.time() + ttl_seconds,
    }


def clear_cache() -> None:
    _CACHE_STORE.clear()


def clear_expired_cache() -> None:
    now = time.time()
    expired_keys = [
        key
        for key, entry in _CACHE_STORE.items()
        if isinstance(entry.get("expires_at"), (int, float)) and entry["expires_at"] <= now
    ]
    for key in expired_keys:
        _CACHE_STORE.pop(key, None)
