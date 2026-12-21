"""Conversation state machine for Advisior WhatsApp bot (5 languages, privacy-minimal)."""

from __future__ import annotations

import asyncio
import base64
import json
import logging
import re
import time
from collections import defaultdict, deque
from contextlib import nullcontext
from datetime import UTC, datetime
from functools import lru_cache
from typing import Any
from urllib.parse import urlsplit

import httpx

from app.config import DATA_DIR, Settings
from app.providers.registry import ProviderRegistry
from app.schemas import (
    AskCropContext,
    AskRequest,
    LangCode,
    RainLevel,
    RecommendRequest,
    Season,
    SoilType,
    VoiceUnderstandRequest,
    WaterSource,
)
from app.services.ask import answer_ask_question
from app.services.mandi import get_mandi_prices
from app.services.rules import recommend_crops
from app.services.voice import transcribe_voice, understand_transcript
from app.services.weather import get_outlook, get_weather
from app.services.whatsapp_cards import (
    render_single_crop_card_png,
    render_single_language_card_png,
    render_single_menu_card_png,
    render_single_option_card_png,
)
from app.services.whatsapp_media import get_media_store, sign_card_token
from app.services.whatsapp_providers import (
    InboundWhatsAppMessage,
    MediaTooLargeError,
    OutboundOption,
    WhatsAppProviderAdapter,
)

logger = logging.getLogger("advisior.whatsapp.bot")

SUPPORTED_LOCALES: tuple[LangCode, ...] = ("en", "kn", "hi", "te", "ta")
LANG_TO_BCP47: dict[LangCode, str] = {
    "en": "en-IN",
    "kn": "kn-IN",
    "hi": "hi-IN",
    "te": "te-IN",
    "ta": "ta-IN",
}
TWILIO_MAX_VOICE_BYTES = 512 * 1024
_INLINE_TAG_RE = re.compile(r"\s*\[[a-z_]+:[^\]]+\]")


def _clean_whatsapp_answer(text: str) -> str:
    """Remove internal inline citation tags like [helpline:kcc] for clean WhatsApp reading."""
    cleaned = _INLINE_TAG_RE.sub("", text)
    cleaned = re.sub(r"[ \t]{2,}", " ", cleaned)
    cleaned = re.sub(r"\s+([.,!?;:])", r"\1", cleaned)
    return cleaned.strip()


class WhatsAppRateLimiter:
    """In-memory sliding-window rate limiter keyed strictly by phone_hash."""

    def __init__(self, *, max_requests: int, window_seconds: float = 60.0) -> None:
        self.max_requests = max_requests
        self.window_seconds = window_seconds
        self._hits: dict[str, deque[float]] = defaultdict(deque)

    def allow(self, key: str, now: float | None = None) -> bool:
        t = time.monotonic() if now is None else now
        bucket = self._hits[key]
        cutoff = t - self.window_seconds
        while bucket and bucket[0] <= cutoff:
            bucket.popleft()
        if len(bucket) >= self.max_requests:
            return False
        bucket.append(t)
        return True


@lru_cache(maxsize=1)
def load_whatsapp_catalog() -> dict[str, Any]:
    path = DATA_DIR / "whatsapp_messages.json"
    with path.open("r", encoding="utf-8") as fh:
        return json.load(fh)


def _msgs(locale: str | None) -> dict[str, Any]:
    cat = load_whatsapp_catalog()
    loc = locale if locale in SUPPORTED_LOCALES else "en"
    return cat["messages"][loc]


def _language_options() -> list[OutboundOption]:
    cat = load_whatsapp_catalog()
    return [
        OutboundOption(id=item["id"], title=item["title"], description=item["description"])
        for item in cat["languages"]
    ]


def _slot_options(slot: str, locale: str) -> list[OutboundOption]:
    opts = _msgs(locale)["options"][slot]
    return [OutboundOption(id=f"{slot}:{key}", title=label) for key, label in opts.items()]


def _match_choice(msg: InboundWhatsAppMessage, options: list[OutboundOption]) -> str | None:
    if msg.selection_id:
        for opt in options:
            if msg.selection_id == opt.id:
                return opt.id
    raw = msg.text.strip().lower()
    if not raw:
        return None
    if raw.isdigit():
        idx = int(raw)
        if 1 <= idx <= len(options):
            return options[idx - 1].id
    for opt in options:
        key = opt.id.split(":", 1)[-1].lower()
        if raw == opt.id.lower() or raw == key or raw == opt.title.strip().lower():
            return opt.id
    return None


def _is_stop_command(text: str) -> bool:
    norm = text.strip().lower()
    return norm in {w.lower() for w in load_whatsapp_catalog()["stop_words"]}


def _is_start_command(text: str) -> bool:
    norm = text.strip().lower()
    return norm in {w.lower() for w in load_whatsapp_catalog()["start_words"]}


def _is_delete_command(text: str) -> bool:
    norm = text.strip().lower()
    return norm in {w.lower() for w in load_whatsapp_catalog().get("delete_words", [])}


class MeteredWhatsAppAdapter(WhatsAppProviderAdapter):
    """Wraps a real adapter with monthly outbound cap guard and 24-hour window enforcement."""

    def __init__(
        self,
        inner: WhatsAppProviderAdapter,
        *,
        storage: Any,
        settings: Settings,
        locale: str = "en",
        last_inbound_epoch: float | None = None,
    ) -> None:
        self._inner = inner
        self.provider_name = inner.provider_name
        self.settings = settings
        self.transport = inner.transport
        self._storage = storage
        self._locale = locale if locale in SUPPORTED_LOCALES else "en"
        self._last_inbound_epoch = last_inbound_epoch

    @property
    def quota_exhausted(self) -> bool:
        return bool(getattr(self._inner, "quota_exhausted", False))

    def http_session(self, timeout_s: float = 15.0):
        fn = getattr(self._inner, "http_session", None)
        return fn(timeout_s=timeout_s) if callable(fn) else nullcontext()

    def _window_open(self) -> bool:
        if self._last_inbound_epoch is None:
            return True
        max_age = float(self.settings.WHATSAPP_WINDOW_HOURS) * 3600.0
        return (time.time() - self._last_inbound_epoch) <= max_age

    async def _allow_send(self, to_phone: str, kind: str) -> bool:
        if self.quota_exhausted:
            logger.info("WhatsApp outbound aborted early (provider daily quota exhausted, kind=%s).", kind)
            return False
        if not self._window_open():
            logger.info("WhatsApp outbound skipped (24h customer service window closed, kind=%s).", kind)
            return False
        month_key = datetime.now(UTC).strftime("%Y-%m")
        cap = int(self.settings.WHATSAPP_MONTHLY_MESSAGE_CAP)
        allowed, send_notice, count = self._storage.reserve_whatsapp_outbound(month_key, cap=cap)
        if allowed:
            logger.info(
                "WhatsApp outbound usage month=%s count=%d cap=%d kind=%s",
                month_key,
                count,
                cap,
                kind,
            )
            return True
        if send_notice:
            logger.warning(
                "WhatsApp monthly cap reached month=%s count=%d cap=%d; sending notice once.",
                month_key,
                count,
                cap,
            )
            await self._inner.send_text(to_phone, _msgs(self._locale)["cap_reached"])
        else:
            logger.info(
                "WhatsApp outbound dropped (monthly cap reached month=%s cap=%d kind=%s).",
                month_key,
                cap,
                kind,
            )
        return False

    def verify_challenge(self, query_params):
        return self._inner.verify_challenge(query_params)

    def verify_signature(self, *, raw_body, headers, request_url, form_params):
        return self._inner.verify_signature(
            raw_body=raw_body, headers=headers, request_url=request_url, form_params=form_params
        )

    def parse_inbound(self, *, raw_body, form_params):
        return self._inner.parse_inbound(raw_body=raw_body, form_params=form_params)

    async def download_media(self, media_ref: str, fallback_mime: str = ""):
        return await self._inner.download_media(media_ref, fallback_mime=fallback_mime)

    async def send_text(self, to_phone: str, body: str) -> None:
        if not await self._allow_send(to_phone, "text"):
            return
        await self._inner.send_text(to_phone, body)

    async def send_buttons(self, to_phone: str, body: str, options: list[OutboundOption]) -> None:
        if not await self._allow_send(to_phone, "buttons"):
            return
        await self._inner.send_buttons(to_phone, body, options)

    async def send_list(
        self, to_phone: str, body: str, button_label: str, options: list[OutboundOption]
    ) -> None:
        if not await self._allow_send(to_phone, "list"):
            return
        await self._inner.send_list(to_phone, body, button_label, options)

    async def send_audio(
        self,
        to_phone: str,
        audio_bytes: bytes,
        *,
        mime_type: str = "audio/ogg; codecs=opus",
        public_media_url: str | None = None,
    ) -> bool:
        if not await self._allow_send(to_phone, "audio"):
            return False
        return await self._inner.send_audio(
            to_phone, audio_bytes, mime_type=mime_type, public_media_url=public_media_url
        )

    async def send_image(
        self,
        to_phone: str,
        image_bytes: bytes,
        *,
        caption: str = "",
        public_media_url: str | None = None,
    ) -> bool:
        if not await self._allow_send(to_phone, "image"):
            return False
        return await self._inner.send_image(
            to_phone, image_bytes, caption=caption, public_media_url=public_media_url
        )


def _save_session(
    storage: Any,
    phone_hash: str,
    session: dict[str, Any],
    settings: Settings,
) -> None:
    storage.upsert_whatsapp_session(
        phone_hash,
        locale=session.get("locale"),
        opted_in=bool(session.get("opted_in")),
        opted_out=bool(session.get("opted_out")),
        step=str(session.get("step") or "welcome"),
        answers=session.get("answers") or {},
        ttl_minutes=settings.WHATSAPP_SESSION_TTL_MINUTES,
    )


def _public_media_base(settings: Settings) -> str:
    explicit = settings.WHATSAPP_PUBLIC_MEDIA_BASE_URL.strip().rstrip("/")
    if explicit:
        return explicit
    pub = settings.WHATSAPP_PUBLIC_BASE_URL.strip().rstrip("/")
    if pub:
        return pub
    hook = settings.WHATSAPP_TWILIO_WEBHOOK_URL.strip()
    if hook:
        parts = urlsplit(hook)
        if parts.scheme and parts.netloc:
            return f"{parts.scheme}://{parts.netloc}"
    return ""


def _media_signing_secret(settings: Settings) -> str:
    return settings.WHATSAPP_MEDIA_SIGNING_SECRET.strip()


async def _send_card_or_fallback(
    *,
    adapter: WhatsAppProviderAdapter,
    to_phone: str,
    image_bytes: bytes | None,
    caption: str,
    settings: Settings,
    fallback_kind: str = "text",
    fallback_options: list[OutboundOption] | None = None,
    fallback_button_label: str = "Choose",
) -> None:
    """Send a visual PNG card inside WhatsApp with localized caption, falling back cleanly."""
    if image_bytes and settings.WHATSAPP_SEND_IMAGES:
        public_url: str | None = None
        if adapter.provider_name == "twilio":
            base = _public_media_base(settings)
            if base:
                tok = get_media_store().put(image_bytes, mime_type="image/png")
                public_url = f"{base}/v1/whatsapp/media/{tok}.png"
        try:
            if adapter.provider_name == "meta" or public_url:
                sent_ok = await adapter.send_image(
                    to_phone,
                    image_bytes,
                    caption=caption,
                    public_media_url=public_url,
                )
                if sent_ok:
                    return
        except Exception:
            logger.warning("WhatsApp PNG card send failed; falling back to text/buttons.")

    if fallback_kind == "buttons" and fallback_options:
        await adapter.send_buttons(to_phone, caption, fallback_options)
    elif fallback_kind == "list" and fallback_options:
        await adapter.send_list(to_phone, caption, fallback_button_label, fallback_options)
    else:
        await adapter.send_text(to_phone, caption)


async def _send_dynamic_option_cards(
    *,
    adapter: WhatsAppProviderAdapter,
    to_phone: str,
    header_text: str,
    cards: list[tuple[bytes | None, str]],
    settings: Settings,
    signed_specs: list[tuple[str, dict[str, Any]]] | None = None,
    fallback_kind: str = "text",
    fallback_options: list[OutboundOption] | None = None,
    fallback_button_label: str = "Choose",
) -> None:
    """Send header text followed by ONE individual PNG card per option (never 1 static sheet)."""
    can_send_images = settings.WHATSAPP_SEND_IMAGES and (
        adapter.provider_name == "meta" or bool(_public_media_base(settings))
    )
    if can_send_images and any(png for png, _ in cards):
        session_cm = adapter.http_session() if hasattr(adapter, "http_session") else nullcontext()
        async with session_cm:
            await adapter.send_text(to_phone, header_text)
            if getattr(adapter, "quota_exhausted", False):
                logger.warning("WhatsApp card burst aborted early: provider daily quota exhausted.")
                return
            sent_any = False
            secret = _media_signing_secret(settings)
            base = _public_media_base(settings)
            for idx, (png, caption) in enumerate(cards):
                if getattr(adapter, "quota_exhausted", False):
                    logger.warning("WhatsApp card burst aborted early: provider daily quota exhausted.")
                    return
                if png is None:
                    continue
                public_url: str | None = None
                if adapter.provider_name == "twilio" and base:
                    if signed_specs and idx < len(signed_specs) and secret:
                        kind, params = signed_specs[idx]
                        tok = sign_card_token(kind, params, secret=secret)
                        public_url = f"{base}/v1/whatsapp/card/{tok}.png"
                    else:
                        tok = get_media_store().put(png, mime_type="image/png")
                        public_url = f"{base}/v1/whatsapp/media/{tok}.png"
                try:
                    ok = await adapter.send_image(to_phone, png, caption=caption, public_media_url=public_url)
                    if ok:
                        sent_any = True
                except Exception:
                    logger.warning("Dynamic option card %d send failed; continuing.", idx + 1)
                if getattr(adapter, "quota_exhausted", False):
                    logger.warning("WhatsApp card burst aborted early: provider daily quota exhausted.")
                    return
                if idx < len(cards) - 1 and adapter.provider_name == "twilio":
                    await asyncio.sleep(0.05)
            if sent_any:
                return

    if getattr(adapter, "quota_exhausted", False):
        return

    if fallback_kind == "buttons" and fallback_options:
        await adapter.send_buttons(to_phone, header_text, fallback_options)
    elif fallback_kind == "list" and fallback_options:
        await adapter.send_list(to_phone, header_text, fallback_button_label, fallback_options)
    else:
        await adapter.send_text(to_phone, header_text)


async def _send_language_picker(
    adapter: WhatsAppProviderAdapter, to_phone: str, locale: str, settings: Settings | None = None
) -> None:
    m = _msgs(locale)
    opts = _language_options()
    colors = ["#B8F04A", "#19C7D9", "#FFB000", "#F8C8DC", "#D5E8D4"]
    if settings and settings.WHATSAPP_SEND_IMAGES:
        cards: list[tuple[bytes | None, str]] = []
        specs: list[tuple[str, dict[str, Any]]] = []
        for idx, opt in enumerate(opts, start=1):
            code = opt.id.split(":", 1)[-1].upper()
            color = colors[(idx - 1) % len(colors)]
            try:
                png = render_single_language_card_png(idx, opt.description or opt.title, code, color)
            except Exception:
                png = None
            cards.append((png, f"{idx}. {opt.title} ({opt.description})"))
            specs.append(("lang", {"i": idx, "l": opt.description or opt.title, "code": code, "c": color}))
        await _send_dynamic_option_cards(
            adapter=adapter,
            to_phone=to_phone,
            header_text=m["lang_prompt"],
            cards=cards,
            signed_specs=specs,
            settings=settings,
            fallback_kind="list",
            fallback_options=opts,
            fallback_button_label=m["lang_button"],
        )
        return
    await adapter.send_list(to_phone, m["lang_prompt"], m["lang_button"], opts)


async def _send_menu(
    adapter: WhatsAppProviderAdapter, to_phone: str, locale: str, settings: Settings | None = None
) -> None:
    m = _msgs(locale)
    opts = [
        OutboundOption(id="menu:find", title=m["menu_find_crop"]),
        OutboundOption(id="menu:ask", title=m["menu_ask"]),
        OutboundOption(id="menu:lang", title=m["menu_lang"]),
    ]
    if settings and settings.WHATSAPP_SEND_IMAGES:
        card_meta = [
            ("Find My Crop", "Soil · Season · Rain · Water", "#B8F04A"),
            ("Ask a Question", "Weather, schemes & crop advice", "#19C7D9"),
            ("Change Language", "EN · KN · HI · TE · TA", "#FFB000"),
        ]
        cards: list[tuple[bytes | None, str]] = []
        specs: list[tuple[str, dict[str, Any]]] = []
        for idx, (opt, (title, sub, col)) in enumerate(zip(opts, card_meta, strict=True), start=1):
            try:
                png = render_single_menu_card_png(idx, title, sub, col)
            except Exception:
                png = None
            cards.append((png, f"{idx}. {opt.title}"))
            specs.append(("menu", {"i": idx, "t": title, "s": sub, "c": col}))
        await _send_dynamic_option_cards(
            adapter=adapter,
            to_phone=to_phone,
            header_text=m["menu_prompt"],
            cards=cards,
            signed_specs=specs,
            settings=settings,
            fallback_kind="buttons",
            fallback_options=opts,
        )
        return
    await adapter.send_buttons(to_phone, m["menu_prompt"], opts)


async def _prompt_step(
    adapter: WhatsAppProviderAdapter,
    to_phone: str,
    step: str,
    locale: str,
    settings: Settings | None = None,
) -> None:
    m = _msgs(locale)
    if step in {"q_soil", "q_season", "q_rain", "q_water"}:
        slot = step.split("_", 1)[1]
        opts = _slot_options(slot, locale)
        prompt_text = m[step]
        fallback_kind = "list" if slot in {"soil", "water"} else "buttons"
        if settings and settings.WHATSAPP_SEND_IMAGES:
            cards: list[tuple[bytes | None, str]] = []
            specs: list[tuple[str, dict[str, Any]]] = []
            for idx, opt in enumerate(opts, start=1):
                key = opt.id.split(":", 1)[-1]
                try:
                    png = render_single_option_card_png(slot, key, idx)
                except Exception:
                    png = None
                cards.append((png, f"{idx}. {opt.title}"))
                specs.append(("opt", {"slot": slot, "key": key, "i": idx}))
            await _send_dynamic_option_cards(
                adapter=adapter,
                to_phone=to_phone,
                header_text=prompt_text,
                cards=cards,
                signed_specs=specs,
                settings=settings,
                fallback_kind=fallback_kind,
                fallback_options=opts,
                fallback_button_label=m["list_button"],
            )
            return
        if fallback_kind == "list":
            await adapter.send_list(to_phone, prompt_text, m["list_button"], opts)
        else:
            await adapter.send_buttons(to_phone, prompt_text, opts)
    else:
        await _send_menu(adapter, to_phone, locale, settings)


def _next_missing_step(answers: dict[str, Any]) -> str | None:
    for slot, step in (
        ("soil", "q_soil"),
        ("season", "q_season"),
        ("rain", "q_rain"),
        ("water", "q_water"),
    ):
        if not answers.get(slot):
            return step
    return None


def _format_voice_summary(draft: dict[str, str], locale: str) -> str:
    opts = _msgs(locale)["options"]
    parts = []
    for slot in ("soil", "season", "rain", "water"):
        val = draft.get(slot)
        if val and val in opts[slot]:
            parts.append(opts[slot][val])
    return ", ".join(parts)


async def _maybe_send_voice_reply(
    *,
    adapter: WhatsAppProviderAdapter,
    to_phone: str,
    text: str,
    locale: LangCode,
    registry: ProviderRegistry,
    settings: Settings,
) -> None:
    """Optionally send Sarvam bulbul:v3 native Ogg/Opus voice reply as an audio-only message."""
    if not settings.WHATSAPP_SEND_VOICE_REPLIES or not registry.sarvam.configured:
        return
    try:
        res = await registry.sarvam.tts(
            text[:450],
            language_code=LANG_TO_BCP47[locale],
            output_audio_codec="opus",
            speech_sample_rate=24000,
            timeout_s=10.0,
        )
        audio_bytes = base64.b64decode(res.data.audio_base64)
        if adapter.provider_name == "twilio" and len(audio_bytes) > TWILIO_MAX_VOICE_BYTES:
            logger.info("Skipping Twilio voice reply: %d bytes > 512 KB.", len(audio_bytes))
            return
        await adapter.send_audio(to_phone, audio_bytes, mime_type="audio/ogg; codecs=opus")
    except Exception:
        logger.warning("Optional WhatsApp voice reply skipped due to TTS error.")


async def _send_recommendations(
    *,
    adapter: WhatsAppProviderAdapter,
    to_phone: str,
    locale: LangCode,
    answers: dict[str, Any],
    registry: ProviderRegistry,
    settings: Settings,
) -> None:
    m = _msgs(locale)
    req = RecommendRequest(
        soil=SoilType(answers["soil"]),
        season=Season(answers["season"]),
        rain=RainLevel(answers["rain"]),
        water=WaterSource(answers["water"]),
        locale=locale,
    )
    resp = recommend_crops(req, settings=settings)
    if not resp.recommendations:
        await adapter.send_text(to_phone, m["results_empty"])
        return

    lines = [m["results_header"], ""]
    for idx, crop in enumerate(resp.recommendations[:3], start=1):
        name = crop.local.get(locale) or crop.name
        show_en = locale != "en" and name.lower() != crop.name.lower()
        title = f"{idx}. {name}" + (f" ({crop.name})" if show_en else "")
        reason = (crop.why[0] if crop.why else crop.reason or "").strip()
        meta = f"   {crop.fit} · {crop.water} · {crop.duration} · {crop.risk}"
        lines.append(title)
        lines.append(meta)
        if reason:
            lines.append(f"   {reason}")
    lines.append("")
    lines.append(m["results_footer"])
    if settings.WHATSAPP_PUBLIC_APP_URL.strip():
        lines.append(m["results_more"].format(url=settings.WHATSAPP_PUBLIC_APP_URL.strip()))
    body = "\n".join(lines)
    if settings.WHATSAPP_SEND_IMAGES and (
        adapter.provider_name == "meta" or bool(_public_media_base(settings))
    ):
        cards: list[tuple[bytes | None, str]] = []
        specs: list[tuple[str, dict[str, Any]]] = []
        top3 = resp.recommendations[:3]
        for idx, crop in enumerate(top3, start=1):
            name = crop.local.get(locale) or crop.name
            show_en = locale != "en" and name.lower() != crop.name.lower()
            title = f"{idx}. {name}" + (f" ({crop.name})" if show_en else "")
            reason = (crop.why[0] if crop.why else crop.reason or "").strip()
            cap_lines = [
                title,
                f"{crop.fit} ({crop.score}/5) · {crop.water} · {crop.duration} · {crop.risk}",
            ]
            if reason:
                cap_lines.append(reason)
            if idx == len(top3):
                cap_lines.append(m["results_footer"])
                if settings.WHATSAPP_PUBLIC_APP_URL.strip():
                    cap_lines.append(m["results_more"].format(url=settings.WHATSAPP_PUBLIC_APP_URL.strip()))
            try:
                png = render_single_crop_card_png(idx, crop, answers)
            except Exception:
                png = None
            cards.append((png, "\n".join(cap_lines)))
            specs.append(
                (
                    "crop",
                    {
                        "r": idx,
                        "n": str(crop.name),
                        "tn": str(crop.tone),
                        "sc": int(crop.score),
                        "f": str(crop.fit),
                        "w": str(crop.water),
                        "d": str(crop.duration),
                        "rk": str(crop.risk),
                        "soil": str(answers.get("soil") or ""),
                        "season": str(answers.get("season") or ""),
                        "rain": str(answers.get("rain") or ""),
                        "water": str(answers.get("water") or ""),
                    },
                )
            )
        await _send_dynamic_option_cards(
            adapter=adapter,
            to_phone=to_phone,
            header_text=m["results_header"],
            cards=cards,
            signed_specs=specs,
            settings=settings,
            fallback_kind="text",
        )
    else:
        await adapter.send_text(to_phone, body)
    await _maybe_send_voice_reply(
        adapter=adapter,
        to_phone=to_phone,
        text=body,
        locale=locale,
        registry=registry,
        settings=settings,
    )


async def _handle_location(
    *,
    msg: InboundWhatsAppMessage,
    session: dict[str, Any],
    adapter: WhatsAppProviderAdapter,
    registry: ProviderRegistry,
    settings: Settings,
) -> None:
    locale: LangCode = session.get("locale") or "en"
    m = _msgs(locale)
    lat = round(float(msg.latitude or 0.0), 2)
    lon = round(float(msg.longitude or 0.0), 2)
    answers = session["answers"]
    answers["lat"] = lat
    answers["lon"] = lon

    lines = [m["location_header"]]
    if msg.location_label:
        lines.append(msg.location_label)

    weather = await get_weather(lat, lon, registry=registry, settings=settings)
    if weather.status == "ok" and weather.daily:
        tmax_vals = [d.temp_max_c for d in weather.daily if d.temp_max_c is not None]
        tmin_vals = [d.temp_min_c for d in weather.daily if d.temp_min_c is not None]
        tmax = round(max(tmax_vals), 1) if tmax_vals else "--"
        tmin = round(min(tmin_vals), 1) if tmin_vals else "--"
        rain = round(sum(d.precipitation_sum_mm or 0.0 for d in weather.daily), 1)
        lines.append(m["location_weather"].format(tmax=tmax, tmin=tmin, rain=rain))
    else:
        lines.append(m["location_weather_none"])

    has_season = answers.get("season") in {"kharif", "rabi", "zaid"}
    season_enum = Season(answers["season"]) if has_season else Season.KHARIF
    outlook = await get_outlook(lat, lon, season_enum, registry=registry, settings=settings)
    if outlook.status == "ok" and outlook.rain_level and outlook.mean_precipitation_mm is not None:
        lines.append(
            m["location_outlook"].format(
                level=outlook.rain_level, mean_mm=round(outlook.mean_precipitation_mm)
            )
        )

    mandi = await get_mandi_prices(
        state="Karnataka",
        district="",
        commodity="",
        lat=lat,
        lon=lon,
        locale=locale,
        registry=registry,
        settings=settings,
    )
    if mandi.status == "ok" and mandi.records:
        top = mandi.records[0]
        lines.append(
            m["location_mandi"].format(
                crop=top.commodity,
                price=top.modal_price if top.modal_price is not None else "--",
                market=top.market,
                date=top.arrival_date,
            )
        )
    else:
        lines.append(m["location_mandi_none"])

    await adapter.send_text(msg.sender_phone, "\n".join(lines))


async def _handle_ask(
    *,
    question: str,
    session: dict[str, Any],
    adapter: WhatsAppProviderAdapter,
    to_phone: str,
    registry: ProviderRegistry,
    settings: Settings,
) -> None:
    locale: LangCode = session.get("locale") or "en"
    m = _msgs(locale)
    answers = session.get("answers") or {}
    context = None
    if answers.get("soil") or answers.get("season"):
        context = AskCropContext(
            soil=answers.get("soil"),
            season=answers.get("season"),
            rain=answers.get("rain"),
            water=answers.get("water"),
        )
    has_season = answers.get("season") in {"kharif", "rabi", "zaid"}
    season_enum = Season(answers["season"]) if has_season else Season.KHARIF
    req = AskRequest(
        question=question[: settings.WHATSAPP_MAX_TEXT_CHARS],
        lang=locale,
        ui_lang=locale,
        lat=float(answers.get("lat") or 12.9716),
        lon=float(answers.get("lon") or 77.5946),
        season=season_enum,
        context=context,
    )
    result = await answer_ask_question(req, registry=registry, settings=settings)
    clean_answer = _clean_whatsapp_answer(result.answer)
    parts = [clean_answer]
    if result.citations:
        cite_lines = [f"- {c.title}: {c.url}" if c.url else f"- {c.title}" for c in result.citations[:3]]
        parts.append(f"{m['sources_label']}:\n" + "\n".join(cite_lines))
    body = "\n\n".join(p for p in parts if p)
    await adapter.send_text(to_phone, body)
    await _maybe_send_voice_reply(
        adapter=adapter,
        to_phone=to_phone,
        text=clean_answer,
        locale=locale,
        registry=registry,
        settings=settings,
    )


async def _handle_voice(
    *,
    msg: InboundWhatsAppMessage,
    session: dict[str, Any],
    phone_hash: str,
    adapter: WhatsAppProviderAdapter,
    storage: Any,
    registry: ProviderRegistry,
    settings: Settings,
) -> None:
    locale: LangCode = session.get("locale") or "en"
    m = _msgs(locale)
    try:
        downloaded = await adapter.download_media(msg.media_ref, fallback_mime=msg.media_mime)
    except MediaTooLargeError:
        await adapter.send_text(msg.sender_phone, m["media_too_large"])
        return
    except Exception as exc:
        status_code = exc.response.status_code if isinstance(exc, httpx.HTTPStatusError) else None
        logger.warning(
            "WhatsApp media download failed (provider=%s, status=%s, err=%s).",
            adapter.provider_name,
            status_code,
            type(exc).__name__,
        )
        await adapter.send_text(msg.sender_phone, m["voice_failed"])
        return

    try:
        stt = await transcribe_voice(
            downloaded.content,
            filename=downloaded.filename,
            content_type=downloaded.content_type,
            lang=locale,
            declared_duration_s=None,
            registry=registry,
        )
    except Exception:
        await adapter.send_text(msg.sender_phone, m["voice_failed"])
        return

    transcript = (stt.transcript or "").strip()
    if not transcript:
        await adapter.send_text(msg.sender_phone, m["voice_failed"])
        return

    # Always discard audio bytes immediately (never stored or logged).
    del downloaded

    step = session.get("step") or "menu"
    if step == "ask":
        await _handle_ask(
            question=transcript,
            session=session,
            adapter=adapter,
            to_phone=msg.sender_phone,
            registry=registry,
            settings=settings,
        )
        return

    # Guided slot extraction -> ALWAYS confirm with the farmer before acting.
    try:
        understood = await understand_transcript(
            VoiceUnderstandRequest(transcript=transcript, lang=locale),
            registry=registry,
            settings=settings,
        )
        draft: dict[str, str] = {}
        for slot in ("soil", "season", "rain", "water"):
            val = getattr(understood, slot, None)
            if val is not None:
                draft[slot] = val.value if hasattr(val, "value") else str(val)
    except Exception:
        draft = {}

    if not draft:
        # No structured slot recognised -> treat as a free question via /v1/ask pipeline.
        await _handle_ask(
            question=transcript,
            session=session,
            adapter=adapter,
            to_phone=msg.sender_phone,
            registry=registry,
            settings=settings,
        )
        return

    # Store ONLY normalized enum draft (never raw transcript text).
    session["answers"]["pending_voice"] = draft
    session["step"] = "confirm_voice"
    _save_session(storage, phone_hash, session, settings)
    summary = _format_voice_summary(draft, locale)
    await adapter.send_buttons(
        msg.sender_phone,
        m["voice_confirm"].format(summary=summary),
        [
            OutboundOption(id="confirm:yes", title=m["btn_yes"]),
            OutboundOption(id="confirm:no", title=m["btn_no"]),
        ],
    )


async def handle_inbound_message(
    msg: InboundWhatsAppMessage,
    *,
    phone_hash: str,
    adapter: WhatsAppProviderAdapter,
    storage: Any,
    registry: ProviderRegistry,
    settings: Settings,
) -> None:
    """Process one normalized WhatsApp message against the privacy-minimal state machine."""
    existing = storage.get_whatsapp_session(phone_hash) or {}
    metered = (
        adapter
        if isinstance(adapter, MeteredWhatsAppAdapter)
        else MeteredWhatsAppAdapter(
            adapter,
            storage=storage,
            settings=settings,
            locale=existing.get("locale") or "en",
            # Inbound user message opens/resets the 24-hour customer service window at receipt time.
            last_inbound_epoch=time.time(),
        )
    )
    try:
        await _dispatch_message(
            msg,
            phone_hash=phone_hash,
            adapter=metered,
            storage=storage,
            registry=registry,
            settings=settings,
        )
    except Exception:
        logger.exception("Unhandled error in WhatsApp bot turn (provider=%s).", adapter.provider_name)
        session = storage.get_whatsapp_session(phone_hash) or {}
        locale = session.get("locale") or "en"
        await metered.send_text(msg.sender_phone, _msgs(locale)["error_generic"])


async def _dispatch_message(
    msg: InboundWhatsAppMessage,
    *,
    phone_hash: str,
    adapter: WhatsAppProviderAdapter,
    storage: Any,
    registry: ProviderRegistry,
    settings: Settings,
) -> None:
    session = storage.get_whatsapp_session(phone_hash)
    text_clean = msg.text.strip()

    # 0. Out-of-order delivery guard (ignore messages older than the latest processed timestamp).
    if session and msg.timestamp_epoch is not None:
        last_ts = (session.get("answers") or {}).get("_last_ts")
        if isinstance(last_ts, (int, float)) and msg.timestamp_epoch < float(last_ts):
            logger.info("Ignoring out-of-order WhatsApp message (older timestamp).")
            return
        session.setdefault("answers", {})["_last_ts"] = float(msg.timestamp_epoch)

    # 0b. Global "delete my data" command (all 5 languages) — wipes row permanently.
    if msg.kind == "text" and _is_delete_command(text_clean):
        locale = session.get("locale") if session else "en"
        storage.delete_whatsapp_session(phone_hash)
        await adapter.send_text(msg.sender_phone, _msgs(locale)["deleted"])
        return

    # 1. Global STOP / opt-out check (highest priority).
    if msg.kind in {"text", "button"} and (msg.selection_id == "opt:stop" or _is_stop_command(text_clean)):
        locale = session.get("locale") if session else "en"
        storage.upsert_whatsapp_session(
            phone_hash,
            locale=locale,
            opted_in=False,
            opted_out=True,
            step="stopped",
            answers={},
            ttl_minutes=settings.WHATSAPP_SESSION_TTL_MINUTES,
        )
        await adapter.send_text(msg.sender_phone, _msgs(locale)["stopped"])
        return

    # 2. If opted out, stay silent unless user explicitly sends START.
    if session and session.get("opted_out"):
        if msg.kind == "text" and _is_start_command(text_clean):
            session = {
                "locale": session.get("locale"),
                "opted_in": True,
                "opted_out": False,
                "step": "lang",
                "answers": {},
            }
            _save_session(storage, phone_hash, session, settings)
            await _send_language_picker(adapter, msg.sender_phone, session.get("locale") or "en", settings)
        return

    # 3. Abuse guards: unsupported media & oversized text.
    if msg.kind == "unsupported":
        locale = session.get("locale") if session else "en"
        await adapter.send_text(msg.sender_phone, _msgs(locale)["media_unsupported"])
        return
    if msg.kind == "text" and len(text_clean) > settings.WHATSAPP_MAX_TEXT_CHARS:
        locale = session.get("locale") if session else "en"
        await adapter.send_text(
            msg.sender_phone,
            _msgs(locale)["text_too_long"].format(max_chars=settings.WHATSAPP_MAX_TEXT_CHARS),
        )
        return

    # 4. First-time user -> send consent & opt-in notice with Start / Stop buttons.
    if session is None:
        answers_init: dict[str, Any] = {}
        if msg.timestamp_epoch is not None:
            answers_init["_last_ts"] = float(msg.timestamp_epoch)
        session = {
            "locale": "en",
            "opted_in": False,
            "opted_out": False,
            "step": "welcome",
            "answers": answers_init,
        }
        _save_session(storage, phone_hash, session, settings)
        m = _msgs("en")
        welcome_text = m["welcome"]
        if settings.WHATSAPP_SANDBOX and m.get("sandbox_join_note"):
            welcome_text = f"{welcome_text}\n\n{m['sandbox_join_note']}"
        welcome_opts = [
            OutboundOption(id="opt:start", title=m["btn_start"]),
            OutboundOption(id="opt:stop", title=m["btn_stop"]),
        ]
        if settings.WHATSAPP_SEND_IMAGES:
            cards: list[tuple[bytes | None, str]] = [
                (
                    render_single_menu_card_png(1, "Start", "Begin Crop Advisor setup", "#B8F04A"),
                    f"1. {m['btn_start']}",
                ),
                (
                    render_single_menu_card_png(2, "Stop", "Opt out anytime", "#FFB000"),
                    f"2. {m['btn_stop']}",
                ),
            ]
            specs: list[tuple[str, dict[str, Any]]] = [
                ("menu", {"i": 1, "t": "Start", "s": "Begin Crop Advisor setup", "c": "#B8F04A"}),
                ("menu", {"i": 2, "t": "Stop", "s": "Opt out anytime", "c": "#FFB000"}),
            ]
            await _send_dynamic_option_cards(
                adapter=adapter,
                to_phone=msg.sender_phone,
                header_text=welcome_text,
                cards=cards,
                signed_specs=specs,
                settings=settings,
                fallback_kind="buttons",
                fallback_options=welcome_opts,
            )
            return
        await adapter.send_buttons(msg.sender_phone, welcome_text, welcome_opts)
        return

    # 5. Handle pending opt-in confirmation.
    if not session.get("opted_in"):
        if msg.selection_id == "opt:start" or _is_start_command(text_clean) or text_clean == "1":
            session["opted_in"] = True
            session["step"] = "lang"
            _save_session(storage, phone_hash, session, settings)
            await _send_language_picker(adapter, msg.sender_phone, session.get("locale") or "en", settings)
        else:
            m = _msgs("en")
            await adapter.send_buttons(
                msg.sender_phone,
                m["welcome"],
                [
                    OutboundOption(id="opt:start", title=m["btn_start"]),
                    OutboundOption(id="opt:stop", title=m["btn_stop"]),
                ],
            )
        return

    locale: LangCode = session.get("locale") or "en"
    step = str(session.get("step") or "menu")

    # 5b. Greeting/menu keyword always shows the Menu + options (never hits /v1/ask).
    if msg.kind == "text" and _is_start_command(text_clean):
        session["step"] = "menu"
        session["answers"].pop("pending_voice", None)
        _save_session(storage, phone_hash, session, settings)
        await _send_menu(adapter, msg.sender_phone, locale, settings)
        return

    # 6. Shared location works from any opted-in step.
    if msg.kind == "location":
        await _handle_location(
            msg=msg, session=session, adapter=adapter, registry=registry, settings=settings
        )
        _save_session(storage, phone_hash, session, settings)
        return

    # 7. Voice note transcription -> confirmation gate before acting.
    if msg.kind == "audio":
        await _handle_voice(
            msg=msg,
            session=session,
            phone_hash=phone_hash,
            adapter=adapter,
            storage=storage,
            registry=registry,
            settings=settings,
        )
        return

    # 8. Language selection step.
    if step == "lang":
        chosen = _match_choice(msg, _language_options())
        if chosen and chosen.startswith("lang:"):
            new_loc = chosen.split(":", 1)[1]
            if new_loc in SUPPORTED_LOCALES:
                session["locale"] = new_loc
                session["step"] = "menu"
                _save_session(storage, phone_hash, session, settings)
                await _send_menu(adapter, msg.sender_phone, new_loc, settings)
                return
        await _send_language_picker(adapter, msg.sender_phone, locale, settings)
        return

    # 9. Voice confirmation gate.
    if step == "confirm_voice":
        m = _msgs(locale)
        confirm_opts = [
            OutboundOption(id="confirm:yes", title=m["btn_yes"]),
            OutboundOption(id="confirm:no", title=m["btn_no"]),
        ]
        chosen = _match_choice(msg, confirm_opts)
        draft = session["answers"].pop("pending_voice", None) or {}
        if chosen == "confirm:yes" and draft:
            for slot in ("soil", "season", "rain", "water"):
                if slot in draft:
                    session["answers"][slot] = draft[slot]
            nxt = _next_missing_step(session["answers"])
            if nxt is None:
                session["step"] = "menu"
                _save_session(storage, phone_hash, session, settings)
                await _send_recommendations(
                    adapter=adapter,
                    to_phone=msg.sender_phone,
                    locale=locale,
                    answers=session["answers"],
                    registry=registry,
                    settings=settings,
                )
            else:
                session["step"] = nxt
                _save_session(storage, phone_hash, session, settings)
                await _prompt_step(adapter, msg.sender_phone, nxt, locale, settings)
            return
        nxt = _next_missing_step(session["answers"]) or "q_soil"
        session["step"] = nxt
        _save_session(storage, phone_hash, session, settings)
        await adapter.send_text(msg.sender_phone, m["voice_cleared"])
        await _prompt_step(adapter, msg.sender_phone, nxt, locale, settings)
        return

    # 9b. Explicit menu button taps work from any opted-in step (never trapped in Q1-Q4).
    m = _msgs(locale)
    menu_opts = [
        OutboundOption(id="menu:find", title=m["menu_find_crop"]),
        OutboundOption(id="menu:ask", title=m["menu_ask"]),
        OutboundOption(id="menu:lang", title=m["menu_lang"]),
    ]
    if msg.kind == "button" and msg.selection_id in {"menu:find", "menu:ask", "menu:lang"}:
        menu_choice = msg.selection_id
    elif step in {"menu", "ask"}:
        menu_choice = _match_choice(msg, menu_opts)
    else:
        menu_choice = None
    if menu_choice == "menu:find":
        for slot in ("soil", "season", "rain", "water", "pending_voice"):
            session["answers"].pop(slot, None)
        session["step"] = "q_soil"
        _save_session(storage, phone_hash, session, settings)
        await _prompt_step(adapter, msg.sender_phone, "q_soil", locale, settings)
        return
    if menu_choice == "menu:lang":
        session["step"] = "lang"
        _save_session(storage, phone_hash, session, settings)
        await _send_language_picker(adapter, msg.sender_phone, locale, settings)
        return
    if menu_choice == "menu:ask":
        session["step"] = "ask"
        _save_session(storage, phone_hash, session, settings)
        await adapter.send_text(msg.sender_phone, m["ask_prompt"])
        return

    # 10. Guided Q1-Q4 selection steps.
    if step in {"q_soil", "q_season", "q_rain", "q_water"}:
        slot = step.split("_", 1)[1]
        chosen = _match_choice(msg, _slot_options(slot, locale))
        if chosen:
            session["answers"][slot] = chosen.split(":", 1)[1]
            nxt = _next_missing_step(session["answers"])
            if nxt is None:
                session["step"] = "menu"
                _save_session(storage, phone_hash, session, settings)
                await _send_recommendations(
                    adapter=adapter,
                    to_phone=msg.sender_phone,
                    locale=locale,
                    answers=session["answers"],
                    registry=registry,
                    settings=settings,
                )
            else:
                session["step"] = nxt
                _save_session(storage, phone_hash, session, settings)
                await _prompt_step(adapter, msg.sender_phone, nxt, locale, settings)
            return
        await _prompt_step(adapter, msg.sender_phone, step, locale, settings)
        return

    # 11. Any free-form text goes through /v1/ask with identical safety rules & citations.
    if text_clean:
        await _handle_ask(
            question=text_clean,
            session=session,
            adapter=adapter,
            to_phone=msg.sender_phone,
            registry=registry,
            settings=settings,
        )
        session["step"] = "menu"
        _save_session(storage, phone_hash, session, settings)
    else:
        await _send_menu(adapter, msg.sender_phone, locale, settings)
