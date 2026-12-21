"""Stateless HMAC-signed PNG card URLs (+ bounded LRU render cache) for Twilio WhatsApp.

Zero per-user data is placed in any URL. Signed URLs encode only:
- `k`: card kind ("menu" | "lang" | "opt" | "crop")
- `p`: strictly allow-listed non-PII rendering parameters
- `exp`: unix timestamp expiry
Signatures use HMAC-SHA256 with a server-side secret so URLs verify identically
across process restarts and expire cleanly without server-side session state.
"""

from __future__ import annotations

import base64
import hashlib
import hmac
import json
import secrets
import threading
import time
from collections import OrderedDict
from typing import Any

from app.services.whatsapp_cards import (
    render_single_crop_card_png,
    render_single_language_card_png,
    render_single_menu_card_png,
    render_single_option_card_png,
)

_DEFAULT_TTL_SECONDS = 600.0
_MAX_CACHE_ITEMS = 64
_MAX_ITEMS = 256
_ALLOWED_KINDS = frozenset({"menu", "lang", "opt", "crop"})


def _b64u_encode(raw: bytes) -> str:
    return base64.urlsafe_b64encode(raw).decode("ascii").rstrip("=")


def _b64u_decode(text: str) -> bytes | None:
    if not text or len(text) > 1024:
        return None
    pad = "=" * ((4 - len(text) % 4) % 4)
    try:
        return base64.urlsafe_b64decode(text + pad)
    except Exception:
        return None


def _sanitize_card_params(kind: str, params: dict[str, Any]) -> dict[str, Any] | None:
    """Strictly allow-list non-PII card parameters so zero user data ever enters a URL."""
    if kind == "menu":
        return {
            "i": int(params["i"]),
            "t": str(params["t"])[:48],
            "s": str(params["s"])[:72],
            "c": str(params.get("c") or "#B8F04A")[:16],
        }
    if kind == "lang":
        return {
            "i": int(params["i"]),
            "l": str(params["l"])[:32],
            "code": str(params["code"])[:8],
            "c": str(params.get("c") or "#B8F04A")[:16],
        }
    if kind == "opt":
        slot = str(params["slot"]).lower().strip()
        if slot not in {"soil", "season", "rain", "water"}:
            return None
        return {
            "slot": slot,
            "key": str(params["key"]).lower().strip()[:24],
            "i": int(params["i"]),
        }
    if kind == "crop":
        return {
            "r": int(params["r"]),
            "n": str(params["n"])[:40],
            "tn": str(params["tn"])[:32],
            "sc": int(params["sc"]),
            "f": str(params["f"])[:32],
            "w": str(params["w"])[:24],
            "d": str(params["d"])[:24],
            "rk": str(params["rk"])[:24],
            "soil": str(params.get("soil") or "")[:16],
            "season": str(params.get("season") or "")[:16],
            "rain": str(params.get("rain") or "")[:16],
            "water": str(params.get("water") or "")[:16],
        }
    return None


def sign_card_token(
    kind: str,
    params: dict[str, Any],
    *,
    secret: str,
    ttl_seconds: float = _DEFAULT_TTL_SECONDS,
    now: float | None = None,
) -> str:
    """Create a stateless URL-safe `<payload_b64>.<sig_b64>` token for a card."""
    if not secret.strip():
        raise ValueError("Media signing secret must be non-empty.")
    if kind not in _ALLOWED_KINDS:
        raise ValueError(f"Unsupported card kind: {kind!r}")
    clean = _sanitize_card_params(kind, params)
    if clean is None:
        raise ValueError(f"Invalid parameters for card kind {kind!r}")
    ts = time.time() if now is None else now
    body = json.dumps(
        {"k": kind, "p": clean, "exp": int(ts + ttl_seconds)},
        sort_keys=True,
        separators=(",", ":"),
        ensure_ascii=True,
    ).encode("utf-8")
    payload_b64 = _b64u_encode(body)
    sig = hmac.new(secret.encode("utf-8"), payload_b64.encode("ascii"), hashlib.sha256).digest()
    return f"{payload_b64}.{_b64u_encode(sig)}"


def verify_card_token(
    token: str,
    *,
    secret: str,
    now: float | None = None,
) -> tuple[str, dict[str, Any]] | None:
    """Verify HMAC signature and expiry of `<payload_b64>.<sig_b64>`; return None on any error."""
    if not secret.strip() or not token or token.count(".") != 1:
        return None
    payload_b64, sig_b64 = token.split(".", 1)
    expected = _b64u_encode(
        hmac.new(secret.encode("utf-8"), payload_b64.encode("ascii"), hashlib.sha256).digest()
    )
    if not hmac.compare_digest(expected, sig_b64):
        return None
    raw = _b64u_decode(payload_b64)
    if raw is None:
        return None
    try:
        data = json.loads(raw.decode("utf-8"))
    except (UnicodeDecodeError, ValueError):
        return None
    if not isinstance(data, dict):
        return None
    kind = str(data.get("k") or "")
    params = data.get("p")
    exp = data.get("exp")
    if kind not in _ALLOWED_KINDS or not isinstance(params, dict) or not isinstance(exp, (int, float)):
        return None
    ts = time.time() if now is None else now
    if exp <= ts:
        return None
    clean = _sanitize_card_params(kind, params)
    if clean is None:
        return None
    return kind, clean


class _CropProxy:
    __slots__ = ("duration", "fit", "name", "risk", "score", "tone", "water")

    def __init__(self, p: dict[str, Any]) -> None:
        self.name = str(p["n"])
        self.tone = str(p["tn"])
        self.score = int(p["sc"])
        self.fit = str(p["f"])
        self.water = str(p["w"])
        self.duration = str(p["d"])
        self.risk = str(p["rk"])


class SignedCardRenderer:
    """Bounded LRU renderer cache for verified stateless card payloads."""

    def __init__(self, max_items: int = _MAX_CACHE_ITEMS) -> None:
        self.max_items = max(1, int(max_items))
        self._lock = threading.Lock()
        self._cache: OrderedDict[str, bytes] = OrderedDict()
        self.hits = 0
        self.misses = 0

    def render(self, kind: str, params: dict[str, Any]) -> bytes:
        key = json.dumps({"k": kind, "p": params}, sort_keys=True, separators=(",", ":"))
        with self._lock:
            cached = self._cache.get(key)
            if cached is not None:
                self._cache.move_to_end(key)
                self.hits += 1
                return cached
        png = _render_card_uncached(kind, params)
        with self._lock:
            self._cache[key] = png
            self._cache.move_to_end(key)
            while len(self._cache) > self.max_items:
                self._cache.popitem(last=False)
            self.misses += 1
        return png


def _render_card_uncached(kind: str, params: dict[str, Any]) -> bytes:
    if kind == "menu":
        return render_single_menu_card_png(int(params["i"]), params["t"], params["s"], params["c"])
    if kind == "lang":
        return render_single_language_card_png(int(params["i"]), params["l"], params["code"], params["c"])
    if kind == "opt":
        return render_single_option_card_png(params["slot"], params["key"], int(params["i"]))
    if kind == "crop":
        answers = {
            "soil": params.get("soil", ""),
            "season": params.get("season", ""),
            "rain": params.get("rain", ""),
            "water": params.get("water", ""),
        }
        return render_single_crop_card_png(int(params["r"]), _CropProxy(params), answers)
    raise ValueError(f"Unsupported card kind: {kind!r}")


_GLOBAL_CARD_RENDERER = SignedCardRenderer()


def get_card_renderer() -> SignedCardRenderer:
    return _GLOBAL_CARD_RENDERER


class TransientMediaStore:
    """Legacy TTL store kept only as fallback when no signing secret is configured."""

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
        now = time.monotonic()
        token = secrets.token_urlsafe(24)
        with self._lock:
            self._items[token] = (now + self.ttl_seconds, content, mime_type)
            self._prune_unlocked(now)
        return token

    def get(self, token: str) -> tuple[bytes, str] | None:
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
