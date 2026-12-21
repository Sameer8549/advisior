"""Stateless HMAC-signed PNG card URLs (+ memory-bounded LRU cache) for Twilio WhatsApp.

Security guarantees:
- Dedicated `WHATSAPP_MEDIA_SIGNING_SECRET` (>= 32 chars; zero fallback to `WHATSAPP_HASH_SALT`).
- Rotation via `WHATSAPP_MEDIA_SIGNING_SECRET_PREVIOUS` (accepted until token expiry).
- Strictly allow-listed card types, parameter keys, and values validated on BOTH signing
  and verification/rendering (rejects unknown extra keys even if validly signed).
- Zero per-user data inside any URL.
- Token length cap, PNG output size cap, and LRU cache bounded by BOTH count and bytes.
"""

from __future__ import annotations

import base64
import hashlib
import hmac
import json
import re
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

MAX_TOKEN_CHARS = 1024
MAX_CARD_PNG_BYTES = 512 * 1024  # 512 KB cap per rendered card
MIN_SIGNING_SECRET_CHARS = 32
_DEFAULT_TTL_SECONDS = 600.0
_MAX_CACHE_ITEMS = 64
_MAX_CACHE_BYTES = 8 * 1024 * 1024  # 8 MB total cache memory bound
_MAX_ITEMS = 256

_HEX_COLOR_RE = re.compile(r"^#[0-9A-Fa-f]{6}$")
_ALLOWED_LANG_CODES = frozenset({"EN", "KN", "HI", "TE", "TA"})
_ALLOWED_SLOT_KEYS: dict[str, frozenset[str]] = {
    "soil": frozenset({"black", "red", "alluvial", "sandy", "laterite", "clay"}),
    "season": frozenset({"kharif", "rabi", "zaid"}),
    "rain": frozenset({"low", "medium", "high"}),
    "water": frozenset({"rainfed", "borewell", "canal", "tank", "drip"}),
}
_ALLOWED_CROP_TONES = frozenset(
    {
        "crop-rice",
        "crop-maize",
        "crop-ragi",
        "crop-jowar",
        "crop-cotton",
        "crop-tur",
        "crop-groundnut",
        "crop-sugarcane",
    }
)
_ALLOWED_PARAM_KEYS: dict[str, frozenset[str]] = {
    "menu": frozenset({"i", "t", "s", "c"}),
    "lang": frozenset({"i", "l", "code", "c"}),
    "opt": frozenset({"slot", "key", "i"}),
    "crop": frozenset({"r", "n", "tn", "sc", "f", "w", "d", "rk", "soil", "season", "rain", "water"}),
}


def _b64u_encode(raw: bytes) -> str:
    return base64.urlsafe_b64encode(raw).decode("ascii").rstrip("=")


def _b64u_decode(text: str) -> bytes | None:
    if not text or len(text) > MAX_TOKEN_CHARS:
        return None
    pad = "=" * ((4 - len(text) % 4) % 4)
    try:
        return base64.urlsafe_b64decode(text + pad)
    except Exception:
        return None


def _is_int_in_range(val: Any, lo: int, hi: int) -> bool:
    return isinstance(val, int) and not isinstance(val, bool) and lo <= val <= hi


def _is_clean_str(val: Any, max_len: int, *, allow_empty: bool = False) -> bool:
    if not isinstance(val, str) or len(val) > max_len:
        return False
    if not allow_empty and not val.strip():
        return False
    return True


def _sanitize_card_params(kind: str, params: dict[str, Any]) -> dict[str, Any] | None:
    """Strictly allow-list keys and values; reject unknown keys or invalid values."""
    allowed_keys = _ALLOWED_PARAM_KEYS.get(kind)
    if allowed_keys is None or not isinstance(params, dict):
        return None
    if not set(params.keys()).issubset(allowed_keys):
        return None

    if kind == "menu":
        i, t, s, c = params.get("i"), params.get("t"), params.get("s"), params.get("c", "#B8F04A")
        if not (_is_int_in_range(i, 1, 10) and _is_clean_str(t, 48) and _is_clean_str(s, 72)):
            return None
        if not (isinstance(c, str) and _HEX_COLOR_RE.match(c)):
            return None
        return {"i": i, "t": t, "s": s, "c": c}

    if kind == "lang":
        i, label, code, c = (
            params.get("i"),
            params.get("l"),
            params.get("code"),
            params.get("c", "#B8F04A"),
        )
        if not (_is_int_in_range(i, 1, 5) and _is_clean_str(label, 32)):
            return None
        if not (isinstance(code, str) and code.upper() in _ALLOWED_LANG_CODES):
            return None
        if not (isinstance(c, str) and _HEX_COLOR_RE.match(c)):
            return None
        return {"i": i, "l": label, "code": code.upper(), "c": c}

    if kind == "opt":
        slot = params.get("slot")
        key = params.get("key")
        i = params.get("i")
        if not (isinstance(slot, str) and slot in _ALLOWED_SLOT_KEYS):
            return None
        if not (isinstance(key, str) and key in _ALLOWED_SLOT_KEYS[slot]):
            return None
        if not _is_int_in_range(i, 1, 10):
            return None
        return {"slot": slot, "key": key, "i": i}

    if kind == "crop":
        r, sc, tn = params.get("r"), params.get("sc"), params.get("tn")
        if not (_is_int_in_range(r, 1, 3) and _is_int_in_range(sc, 1, 5)):
            return None
        if not (isinstance(tn, str) and tn in _ALLOWED_CROP_TONES):
            return None
        for k, limit in (("n", 40), ("f", 32), ("w", 24), ("d", 24), ("rk", 24)):
            if not _is_clean_str(params.get(k), limit):
                return None
        for opt_k in ("soil", "season", "rain", "water"):
            ov = params.get(opt_k, "")
            if not _is_clean_str(ov, 16, allow_empty=True):
                return None
            if ov and ov.lower() not in _ALLOWED_SLOT_KEYS[opt_k]:
                return None
        return {
            "r": r,
            "n": params["n"],
            "tn": tn,
            "sc": sc,
            "f": params["f"],
            "w": params["w"],
            "d": params["d"],
            "rk": params["rk"],
            "soil": params.get("soil", ""),
            "season": params.get("season", ""),
            "rain": params.get("rain", ""),
            "water": params.get("water", ""),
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
    """Create a stateless URL-safe `<payload_b64>.<sig_b64>` token for an allow-listed card."""
    if len(secret.strip()) < MIN_SIGNING_SECRET_CHARS:
        raise ValueError(f"Media signing secret must be at least {MIN_SIGNING_SECRET_CHARS} characters.")
    if kind not in _ALLOWED_PARAM_KEYS:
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
    token = f"{payload_b64}.{_b64u_encode(sig)}"
    if len(token) > MAX_TOKEN_CHARS:
        raise ValueError("Signed card token exceeds maximum allowed length.")
    return token


def verify_card_token(
    token: str,
    *,
    secret: str,
    previous_secret: str = "",
    now: float | None = None,
) -> tuple[str, dict[str, Any]] | None:
    """Verify HMAC signature (with optional rotation previous_secret), expiry, and allow-list."""
    active = secret.strip()
    prev = previous_secret.strip()
    if len(active) < MIN_SIGNING_SECRET_CHARS:
        return None
    if not token or len(token) > MAX_TOKEN_CHARS or token.count(".") != 1:
        return None
    payload_b64, sig_b64 = token.split(".", 1)

    matched = False
    for candidate in (active, prev):
        if not candidate:
            continue
        expected = _b64u_encode(
            hmac.new(candidate.encode("utf-8"), payload_b64.encode("ascii"), hashlib.sha256).digest()
        )
        if hmac.compare_digest(expected, sig_b64):
            matched = True
            break
    if not matched:
        return None

    raw = _b64u_decode(payload_b64)
    if raw is None:
        return None
    try:
        data = json.loads(raw.decode("utf-8"))
    except (UnicodeDecodeError, ValueError):
        return None
    if not isinstance(data, dict) or set(data.keys()) != {"k", "p", "exp"}:
        return None
    kind = str(data.get("k") or "")
    params = data.get("p")
    exp = data.get("exp")
    if kind not in _ALLOWED_PARAM_KEYS or not isinstance(params, dict) or not isinstance(exp, (int, float)):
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
    """LRU card renderer bounded by BOTH entry count and total memory bytes."""

    def __init__(
        self,
        max_items: int = _MAX_CACHE_ITEMS,
        max_bytes: int = _MAX_CACHE_BYTES,
    ) -> None:
        self.max_items = max(1, int(max_items))
        self.max_bytes = max(1024, int(max_bytes))
        self._lock = threading.Lock()
        self._cache: OrderedDict[str, bytes] = OrderedDict()
        self.total_bytes = 0
        self.hits = 0
        self.misses = 0

    def render(self, kind: str, params: dict[str, Any]) -> bytes:
        clean = _sanitize_card_params(kind, params)
        if clean is None:
            raise ValueError(f"Rejected invalid card parameters for kind={kind!r}")
        key = json.dumps({"k": kind, "p": clean}, sort_keys=True, separators=(",", ":"))
        with self._lock:
            cached = self._cache.get(key)
            if cached is not None:
                self._cache.move_to_end(key)
                self.hits += 1
                return cached
        png = _render_card_uncached(kind, clean)
        if len(png) > MAX_CARD_PNG_BYTES:
            raise ValueError(f"Rendered card PNG ({len(png)} bytes) exceeds {MAX_CARD_PNG_BYTES} byte cap.")
        with self._lock:
            if len(png) <= self.max_bytes:
                old = self._cache.pop(key, None)
                if old is not None:
                    self.total_bytes -= len(old)
                self._cache[key] = png
                self.total_bytes += len(png)
                self._cache.move_to_end(key)
                while len(self._cache) > self.max_items or self.total_bytes > self.max_bytes:
                    _, evicted = self._cache.popitem(last=False)
                    self.total_bytes -= len(evicted)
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
    """Legacy TTL store kept only as fallback when explicitly invoked by older tests."""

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
