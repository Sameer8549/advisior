"""Transient, opaque-token in-memory PNG store for Twilio WhatsApp MediaUrl delivery.

Stores generated folk-print crop advisory PNG cards with zero PII and short TTL
so Twilio can fetch MediaUrl over the configured public webhook origin.
"""

from __future__ import annotations

import secrets
import threading
import time

_DEFAULT_TTL_SECONDS = 600.0
_MAX_ITEMS = 256


class TransientMediaStore:
    """Thread-safe TTL store mapping opaque tokens to transient PNG bytes."""

    def __init__(self, ttl_seconds: float = _DEFAULT_TTL_SECONDS, max_items: int = _MAX_ITEMS) -> None:
        self.ttl_seconds = ttl_seconds
        self.max_items = max_items
        self._lock = threading.Lock()
        self._items: dict[str, tuple[float, bytes, str]] = {}

    def _prune_unlocked(self, now: float) -> None:
        expired = [tok for tok, (exp, _, _) in self._items.items() if exp <= now]
        for tok in expired:
            self._items.pop(tok, None)
        if len(self._items) > self.max_items:
            oldest = sorted(self._items.items(), key=lambda kv: kv[1][0])
            for tok, _ in oldest[: len(self._items) - self.max_items]:
                self._items.pop(tok, None)

    def put(self, content: bytes, *, mime_type: str = "image/png") -> str:
        """Store media bytes and return an opaque URL-safe token."""
        now = time.monotonic()
        token = secrets.token_urlsafe(24)
        with self._lock:
            self._items[token] = (now + self.ttl_seconds, content, mime_type)
            self._prune_unlocked(now)
        return token

    def get(self, token: str) -> tuple[bytes, str] | None:
        """Fetch non-expired media bytes and MIME type, or None if missing/expired."""
        now = time.monotonic()
        with self._lock:
            entry = self._items.get(token)
            if entry is None:
                return None
            exp, content, mime = entry
            if exp <= now:
                self._items.pop(token, None)
                return None
            return content, mime


_GLOBAL_MEDIA_STORE = TransientMediaStore()


def get_media_store() -> TransientMediaStore:
    return _GLOBAL_MEDIA_STORE
