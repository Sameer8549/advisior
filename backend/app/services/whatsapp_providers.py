"""WhatsApp provider adapters for Twilio (default) and Meta Business Cloud API.

Twilio specifications verified against https://mcp.twilio.com/docs (twilio-docs-mcp v0.1.0):
- Signature: 6-step HMAC-SHA1 over full URL + Unix case-sensitive sorted POST params + Base64.
- Send API: POST /2010-04-01/Accounts/{AccountSid}/Messages.json (Body max 1,600 chars,
  ContentRetention='discard', AddressRetention='obfuscate').
- Media rule: WhatsApp ignores Body when paired with audio/video/document/vCard/location;
  always send audio as a separate MediaUrl-only message.
- Content API: twilio/quick-reply (<= 3 buttons in-session), twilio/list-picker (<= 10 rows,
  in-session 24h only).
"""

from __future__ import annotations

import base64
import hashlib
import hmac
import json
import logging
from abc import ABC, abstractmethod
from collections.abc import Mapping
from dataclasses import dataclass, field
from typing import Any, Literal

import httpx

from app.config import Settings

logger = logging.getLogger("advisior.whatsapp.providers")


class MediaTooLargeError(ValueError):
    """Raised when an inbound WhatsApp media download exceeds WHATSAPP_MAX_MEDIA_BYTES."""


@dataclass(slots=True)
class InboundWhatsAppMessage:
    """Normalized inbound WhatsApp message from either Twilio or Meta."""

    provider: Literal["meta", "twilio"]
    message_id: str
    sender_phone: str
    kind: Literal["text", "button", "list", "location", "audio", "unsupported"]
    text: str = ""
    selection_id: str = ""
    latitude: float | None = None
    longitude: float | None = None
    location_label: str = ""
    location_address: str = ""
    media_ref: str = ""
    media_mime: str = ""
    raw_meta: dict[str, Any] = field(default_factory=dict)


@dataclass(slots=True)
class OutboundOption:
    """Interactive reply button or list row option."""

    id: str
    title: str
    description: str = ""


@dataclass(slots=True)
class DownloadedMedia:
    """Transient media bytes downloaded from provider (never persisted)."""

    content: bytes
    content_type: str
    filename: str


def normalize_phone_e164(raw: str) -> str:
    """Strip channel prefixes/whitespace to canonical digits+plus form for HMAC hashing."""
    cleaned = raw.strip()
    if cleaned.lower().startswith("whatsapp:"):
        cleaned = cleaned.split(":", 1)[1].strip()
    cleaned = cleaned.replace(" ", "").replace("-", "")
    if cleaned and not cleaned.startswith("+") and cleaned.isdigit():
        cleaned = f"+{cleaned}"
    return cleaned


def hash_phone(raw_phone: str, salt: str) -> str:
    """Compute keyed HMAC-SHA256 digest of normalized E.164 phone number."""
    normalized = normalize_phone_e164(raw_phone)
    return hmac.new(salt.encode("utf-8"), normalized.encode("utf-8"), hashlib.sha256).hexdigest()


def chunk_whatsapp_text(text: str, max_len: int = 1600) -> list[str]:
    """Split long replies on newline/word boundaries to respect Twilio's 1,600-char Body limit."""
    cleaned = text.strip()
    if not cleaned:
        return []
    if len(cleaned) <= max_len:
        return [cleaned]
    chunks: list[str] = []
    remaining = cleaned
    while len(remaining) > max_len:
        split_at = remaining.rfind("\n", 0, max_len)
        if split_at < max_len // 2:
            split_at = remaining.rfind(" ", 0, max_len)
        if split_at <= 0:
            split_at = max_len
        chunks.append(remaining[:split_at].rstrip())
        remaining = remaining[split_at:].lstrip()
    if remaining:
        chunks.append(remaining)
    return chunks


def format_numbered_options(body: str, options: list[OutboundOption]) -> str:
    """Render accessible numbered-text fallback for Sandbox/text-only clients."""
    lines = [body.strip(), ""]
    for idx, opt in enumerate(options, start=1):
        suffix = f" — {opt.description}" if opt.description else ""
        lines.append(f"{idx}. {opt.title}{suffix}")
    return "\n".join(lines).strip()


def compute_twilio_signature(url: str, params: Mapping[str, str], auth_token: str) -> str:
    """Compute Twilio X-Twilio-Signature per official 6-step HMAC-SHA1 algorithm."""
    data = url
    for key in sorted(params.keys()):
        data += f"{key}{params[key]}"
    digest = hmac.new(auth_token.encode("utf-8"), data.encode("utf-8"), hashlib.sha1).digest()
    return base64.b64encode(digest).decode("ascii")


def compute_meta_signature(raw_body: bytes, app_secret: str) -> str:
    """Compute Meta X-Hub-Signature-256 header value over exact raw request bytes."""
    digest = hmac.new(app_secret.encode("utf-8"), raw_body, hashlib.sha256).hexdigest()
    return f"sha256={digest}"


class WhatsAppProviderAdapter(ABC):
    """Abstract adapter for Meta Cloud API and Twilio WhatsApp API."""

    provider_name: Literal["meta", "twilio"]

    def __init__(
        self,
        settings: Settings,
        *,
        transport: httpx.AsyncBaseTransport | None = None,
    ) -> None:
        self.settings = settings
        self.transport = transport

    @abstractmethod
    def verify_challenge(self, query_params: Mapping[str, str]) -> str | None:
        """Return challenge string for GET webhook verification, or None if invalid/unused."""

    @abstractmethod
    def verify_signature(
        self,
        *,
        raw_body: bytes,
        headers: Mapping[str, str],
        request_url: str,
        form_params: Mapping[str, str],
    ) -> bool:
        """Verify inbound webhook signature using constant-time comparison."""

    @abstractmethod
    def parse_inbound(
        self,
        *,
        raw_body: bytes,
        form_params: Mapping[str, str],
    ) -> list[InboundWhatsAppMessage]:
        """Parse inbound webhook body into zero or more normalized messages."""

    @abstractmethod
    async def download_media(self, media_ref: str, fallback_mime: str = "") -> DownloadedMedia:
        """Download transient audio bytes enforcing WHATSAPP_MAX_MEDIA_BYTES while streaming."""

    @abstractmethod
    async def send_text(self, to_phone: str, body: str) -> None:
        """Send one or more text messages (chunked to provider limit)."""

    @abstractmethod
    async def send_buttons(
        self,
        to_phone: str,
        body: str,
        options: list[OutboundOption],
    ) -> None:
        """Send <= 3 interactive quick-reply buttons (or numbered text fallback)."""

    @abstractmethod
    async def send_list(
        self,
        to_phone: str,
        body: str,
        button_label: str,
        options: list[OutboundOption],
    ) -> None:
        """Send <= 10 interactive list options (or numbered text fallback)."""

    @abstractmethod
    async def send_audio(
        self,
        to_phone: str,
        audio_bytes: bytes,
        *,
        mime_type: str = "audio/ogg; codecs=opus",
        public_media_url: str | None = None,
    ) -> bool:
        """Send an audio-only WhatsApp voice note (NEVER paired with Body text)."""

    @abstractmethod
    async def send_image(
        self,
        to_phone: str,
        image_bytes: bytes,
        *,
        caption: str = "",
        public_media_url: str | None = None,
    ) -> bool:
        """Send an image card with optional caption (WhatsApp allows Body with images)."""

    def _client(self, timeout_s: float = 15.0) -> httpx.AsyncClient:
        return httpx.AsyncClient(timeout=timeout_s, transport=self.transport)

    async def _stream_capped(
        self,
        client: httpx.AsyncClient,
        url: str,
        *,
        headers: Mapping[str, str] | None = None,
        auth: tuple[str, str] | None = None,
    ) -> tuple[bytes, str]:
        cap = int(self.settings.WHATSAPP_MAX_MEDIA_BYTES)
        chunks: list[bytes] = []
        total = 0
        async with client.stream("GET", url, headers=headers, auth=auth) as resp:
            resp.raise_for_status()
            ctype = resp.headers.get("content-type", "")
            cl = resp.headers.get("content-length")
            if cl and cl.isdigit() and int(cl) > cap:
                raise MediaTooLargeError(f"Media content-length {cl} exceeds {cap} bytes.")
            async for part in resp.aiter_bytes():
                total += len(part)
                if total > cap:
                    raise MediaTooLargeError(f"Media download exceeded {cap} bytes.")
                chunks.append(part)
        return b"".join(chunks), ctype


class TwilioWhatsAppAdapter(WhatsAppProviderAdapter):
    """Twilio Programmable Messaging / WhatsApp Sandbox adapter."""

    provider_name: Literal["meta", "twilio"] = "twilio"

    def verify_challenge(self, query_params: Mapping[str, str]) -> str | None:
        return None

    def verify_signature(
        self,
        *,
        raw_body: bytes,
        headers: Mapping[str, str],
        request_url: str,
        form_params: Mapping[str, str],
    ) -> bool:
        del raw_body
        auth_token = self.settings.WHATSAPP_TWILIO_AUTH_TOKEN.strip()
        if not auth_token:
            return False
        provided = headers.get("x-twilio-signature") or headers.get("X-Twilio-Signature") or ""
        if not provided:
            return False
        canonical_url = self.settings.WHATSAPP_TWILIO_WEBHOOK_URL.strip() or request_url
        expected = compute_twilio_signature(canonical_url, form_params, auth_token)
        return hmac.compare_digest(expected, provided.strip())

    def parse_inbound(
        self,
        *,
        raw_body: bytes,
        form_params: Mapping[str, str],
    ) -> list[InboundWhatsAppMessage]:
        del raw_body
        msg_id = (form_params.get("MessageSid") or form_params.get("SmsMessageSid") or "").strip()
        sender = normalize_phone_e164(form_params.get("From") or "")
        if not msg_id or not sender:
            return []

        lat_raw = (form_params.get("Latitude") or "").strip()
        lon_raw = (form_params.get("Longitude") or "").strip()
        if lat_raw and lon_raw:
            try:
                lat = float(lat_raw)
                lon = float(lon_raw)
            except ValueError:
                lat = None
                lon = None
            if lat is not None and lon is not None:
                return [
                    InboundWhatsAppMessage(
                        provider="twilio",
                        message_id=msg_id,
                        sender_phone=sender,
                        kind="location",
                        latitude=lat,
                        longitude=lon,
                        location_label=(form_params.get("Label") or "").strip(),
                        location_address=(form_params.get("Address") or "").strip(),
                    )
                ]

        num_media = 0
        try:
            num_media = int((form_params.get("NumMedia") or "0").strip())
        except ValueError:
            num_media = 0
        if num_media > 0:
            media_url = (form_params.get("MediaUrl0") or "").strip()
            media_mime = (form_params.get("MediaContentType0") or "").strip().lower()
            if media_url and media_mime.startswith("audio/"):
                return [
                    InboundWhatsAppMessage(
                        provider="twilio",
                        message_id=msg_id,
                        sender_phone=sender,
                        kind="audio",
                        media_ref=media_url,
                        media_mime=media_mime,
                    )
                ]
            return [
                InboundWhatsAppMessage(
                    provider="twilio",
                    message_id=msg_id,
                    sender_phone=sender,
                    kind="unsupported",
                    media_mime=media_mime,
                )
            ]

        button_payload = (form_params.get("ButtonPayload") or "").strip()
        list_id = (form_params.get("ListId") or "").strip()
        body = (form_params.get("Body") or "").strip()
        if list_id:
            return [
                InboundWhatsAppMessage(
                    provider="twilio",
                    message_id=msg_id,
                    sender_phone=sender,
                    kind="list",
                    text=body,
                    selection_id=list_id,
                )
            ]
        if button_payload:
            return [
                InboundWhatsAppMessage(
                    provider="twilio",
                    message_id=msg_id,
                    sender_phone=sender,
                    kind="button",
                    text=body,
                    selection_id=button_payload,
                )
            ]
        return [
            InboundWhatsAppMessage(
                provider="twilio",
                message_id=msg_id,
                sender_phone=sender,
                kind="text",
                text=body,
            )
        ]

    async def download_media(self, media_ref: str, fallback_mime: str = "") -> DownloadedMedia:
        sid = self.settings.WHATSAPP_TWILIO_ACCOUNT_SID.strip()
        token = self.settings.WHATSAPP_TWILIO_AUTH_TOKEN.strip()
        if not sid or not token:
            raise RuntimeError("Twilio credentials missing for media download.")
        async with self._client(timeout_s=20.0) as client:
            content, ctype = await self._stream_capped(client, media_ref, auth=(sid, token))
        mime = (ctype or fallback_mime or "audio/ogg").split(";")[0].strip().lower()
        ext = "ogg" if "ogg" in mime else "mp3" if "mpeg" in mime or "mp3" in mime else "audio"
        return DownloadedMedia(content=content, content_type=mime, filename=f"voice.{ext}")

    def _format_whatsapp_addr(self, phone: str) -> str:
        norm = normalize_phone_e164(phone)
        return f"whatsapp:{norm}" if norm else ""

    async def _post_message(self, data: dict[str, str]) -> bool:
        sid = self.settings.WHATSAPP_TWILIO_ACCOUNT_SID.strip()
        token = self.settings.WHATSAPP_TWILIO_AUTH_TOKEN.strip()
        sender = self.settings.WHATSAPP_TWILIO_FROM.strip()
        if not sid or not token or not sender:
            logger.warning("Twilio outbound skipped: credentials or sender missing.")
            return False
        if not sender.lower().startswith("whatsapp:"):
            sender = f"whatsapp:{sender}"
        payload = {
            "From": sender,
            "ContentRetention": self.settings.WHATSAPP_TWILIO_CONTENT_RETENTION,
            "AddressRetention": self.settings.WHATSAPP_TWILIO_ADDRESS_RETENTION,
            **data,
        }
        url = f"https://api.twilio.com/2010-04-01/Accounts/{sid}/Messages.json"
        async with self._client(timeout_s=15.0) as client:
            resp = await client.post(url, data=payload, auth=(sid, token))
            if resp.status_code >= 400:
                logger.warning("Twilio send failed with status=%s", resp.status_code)
                return False
        return True

    async def send_text(self, to_phone: str, body: str) -> None:
        to_addr = self._format_whatsapp_addr(to_phone)
        for part in chunk_whatsapp_text(body, max_len=1600):
            await self._post_message({"To": to_addr, "Body": part})

    async def send_buttons(
        self,
        to_phone: str,
        body: str,
        options: list[OutboundOption],
    ) -> None:
        if len(options) > 3:
            raise ValueError("WhatsApp in-session quick-reply supports at most 3 buttons.")
        content_sid = self.settings.WHATSAPP_TWILIO_QUICK_REPLY_SID.strip()
        if content_sid and len(options) >= 2:
            to_addr = self._format_whatsapp_addr(to_phone)
            variables = {
                "1": body,
                **{str(idx + 2): opt.title for idx, opt in enumerate(options)},
            }
            ok = await self._post_message(
                {
                    "To": to_addr,
                    "ContentSid": content_sid,
                    "ContentVariables": json.dumps(variables, ensure_ascii=False),
                }
            )
            if ok:
                return
        await self.send_text(to_phone, format_numbered_options(body, options))

    async def send_list(
        self,
        to_phone: str,
        body: str,
        button_label: str,
        options: list[OutboundOption],
    ) -> None:
        if len(options) > 10:
            raise ValueError("twilio/list-picker supports at most 10 options.")
        del button_label
        # Note: twilio/list-picker ContentSid templates are in-session only and cannot be
        # pre-approved; when unconfigured in Sandbox, use clean numbered-text options.
        await self.send_text(to_phone, format_numbered_options(body, options))

    async def send_audio(
        self,
        to_phone: str,
        audio_bytes: bytes,
        *,
        mime_type: str = "audio/ogg; codecs=opus",
        public_media_url: str | None = None,
    ) -> bool:
        del audio_bytes, mime_type
        if not public_media_url:
            # Twilio CreateMessage requires a publicly fetchable MediaUrl (no direct upload endpoint).
            return False
        to_addr = self._format_whatsapp_addr(to_phone)
        # Per Twilio Docs MCP warning: NEVER pass Body with audio media — WhatsApp ignores Body.
        return await self._post_message({"To": to_addr, "MediaUrl": public_media_url})

    async def send_image(
        self,
        to_phone: str,
        image_bytes: bytes,
        *,
        caption: str = "",
        public_media_url: str | None = None,
    ) -> bool:
        del image_bytes
        if not public_media_url:
            return False
        to_addr = self._format_whatsapp_addr(to_phone)
        payload = {"To": to_addr, "MediaUrl": public_media_url}
        if caption.strip():
            # WhatsApp DOES allow text Body caption alongside image media.
            payload["Body"] = caption.strip()[:1600]
        return await self._post_message(payload)


class MetaWhatsAppAdapter(WhatsAppProviderAdapter):
    """Meta WhatsApp Business Cloud API adapter."""

    provider_name: Literal["meta", "twilio"] = "meta"

    def verify_challenge(self, query_params: Mapping[str, str]) -> str | None:
        expected = self.settings.WHATSAPP_META_VERIFY_TOKEN.strip()
        mode = (query_params.get("hub.mode") or "").strip()
        token = (query_params.get("hub.verify_token") or "").strip()
        challenge = query_params.get("hub.challenge")
        if not expected or mode != "subscribe" or not challenge:
            return None
        if hmac.compare_digest(expected, token):
            return challenge
        return None

    def verify_signature(
        self,
        *,
        raw_body: bytes,
        headers: Mapping[str, str],
        request_url: str,
        form_params: Mapping[str, str],
    ) -> bool:
        del request_url, form_params
        secret = self.settings.WHATSAPP_META_APP_SECRET.strip()
        if not secret:
            return False
        provided = (
            headers.get("x-hub-signature-256") or headers.get("X-Hub-Signature-256") or ""
        ).strip()
        if not provided.startswith("sha256="):
            return False
        expected = compute_meta_signature(raw_body, secret)
        return hmac.compare_digest(expected, provided)

    def parse_inbound(
        self,
        *,
        raw_body: bytes,
        form_params: Mapping[str, str],
    ) -> list[InboundWhatsAppMessage]:
        del form_params
        try:
            payload = json.loads(raw_body.decode("utf-8"))
        except (UnicodeDecodeError, ValueError):
            return []
        if not isinstance(payload, dict):
            return []
        out: list[InboundWhatsAppMessage] = []
        for entry in payload.get("entry") or []:
            if not isinstance(entry, dict):
                continue
            for change in entry.get("changes") or []:
                if not isinstance(change, dict):
                    continue
                value = change.get("value") or {}
                if not isinstance(value, dict):
                    continue
                for msg in value.get("messages") or []:
                    if not isinstance(msg, dict):
                        continue
                    parsed = self._parse_single_message(msg)
                    if parsed is not None:
                        out.append(parsed)
        return out

    def _parse_single_message(self, msg: dict[str, Any]) -> InboundWhatsAppMessage | None:
        msg_id = str(msg.get("id") or "").strip()
        sender = normalize_phone_e164(str(msg.get("from") or ""))
        if not msg_id or not sender:
            return None
        mtype = str(msg.get("type") or "").strip().lower()
        if mtype == "text":
            text_obj = msg.get("text") or {}
            return InboundWhatsAppMessage(
                provider="meta",
                message_id=msg_id,
                sender_phone=sender,
                kind="text",
                text=str(text_obj.get("body") or "").strip(),
            )
        if mtype == "interactive":
            inter = msg.get("interactive") or {}
            itype = str(inter.get("type") or "").strip().lower()
            if itype == "button_reply":
                br = inter.get("button_reply") or {}
                return InboundWhatsAppMessage(
                    provider="meta",
                    message_id=msg_id,
                    sender_phone=sender,
                    kind="button",
                    selection_id=str(br.get("id") or "").strip(),
                    text=str(br.get("title") or "").strip(),
                )
            if itype == "list_reply":
                lr = inter.get("list_reply") or {}
                return InboundWhatsAppMessage(
                    provider="meta",
                    message_id=msg_id,
                    sender_phone=sender,
                    kind="list",
                    selection_id=str(lr.get("id") or "").strip(),
                    text=str(lr.get("title") or "").strip(),
                )
        if mtype == "location":
            loc = msg.get("location") or {}
            try:
                lat = float(loc["latitude"])
                lon = float(loc["longitude"])
            except (KeyError, TypeError, ValueError):
                return None
            return InboundWhatsAppMessage(
                provider="meta",
                message_id=msg_id,
                sender_phone=sender,
                kind="location",
                latitude=lat,
                longitude=lon,
                location_label=str(loc.get("name") or "").strip(),
                location_address=str(loc.get("address") or "").strip(),
            )
        if mtype == "audio":
            aud = msg.get("audio") or {}
            media_id = str(aud.get("id") or "").strip()
            mime = str(aud.get("mime_type") or "audio/ogg").strip().lower()
            if media_id:
                return InboundWhatsAppMessage(
                    provider="meta",
                    message_id=msg_id,
                    sender_phone=sender,
                    kind="audio",
                    media_ref=media_id,
                    media_mime=mime,
                )
        return InboundWhatsAppMessage(
            provider="meta",
            message_id=msg_id,
            sender_phone=sender,
            kind="unsupported",
        )

    def _graph_base(self) -> str:
        ver = self.settings.WHATSAPP_META_GRAPH_VERSION.strip() or "v21.0"
        return f"https://graph.facebook.com/{ver}"

    def _auth_headers(self) -> dict[str, str]:
        return {"Authorization": f"Bearer {self.settings.WHATSAPP_META_ACCESS_TOKEN.strip()}"}

    async def download_media(self, media_ref: str, fallback_mime: str = "") -> DownloadedMedia:
        if not self.settings.WHATSAPP_META_ACCESS_TOKEN.strip():
            raise RuntimeError("Meta access token missing for media download.")
        async with self._client(timeout_s=20.0) as client:
            meta_resp = await client.get(
                f"{self._graph_base()}/{media_ref}",
                headers=self._auth_headers(),
            )
            meta_resp.raise_for_status()
            meta = meta_resp.json()
            temp_url = str(meta.get("url") or "").strip()
            if not temp_url:
                raise RuntimeError("Meta media metadata missing download url.")
            content, ctype = await self._stream_capped(
                client, temp_url, headers=self._auth_headers()
            )
        raw_mime = ctype or str(meta.get("mime_type") or "") or fallback_mime or "audio/ogg"
        mime = raw_mime.split(";")[0].strip().lower()
        ext = "ogg" if "ogg" in mime else "mp3" if "mpeg" in mime or "mp3" in mime else "audio"
        return DownloadedMedia(content=content, content_type=mime, filename=f"voice.{ext}")

    async def _post_graph_message(self, payload: dict[str, Any]) -> bool:
        token = self.settings.WHATSAPP_META_ACCESS_TOKEN.strip()
        phone_id = self.settings.WHATSAPP_META_PHONE_NUMBER_ID.strip()
        if not token or not phone_id:
            logger.warning("Meta outbound skipped: token or phone_number_id missing.")
            return False
        url = f"{self._graph_base()}/{phone_id}/messages"
        async with self._client(timeout_s=15.0) as client:
            resp = await client.post(
                url,
                headers={**self._auth_headers(), "Content-Type": "application/json"},
                json={"messaging_product": "whatsapp", **payload},
            )
            if resp.status_code >= 400:
                logger.warning("Meta send failed with status=%s", resp.status_code)
                return False
        return True

    async def send_text(self, to_phone: str, body: str) -> None:
        to_norm = normalize_phone_e164(to_phone).lstrip("+")
        for part in chunk_whatsapp_text(body, max_len=4096):
            await self._post_graph_message(
                {"to": to_norm, "type": "text", "text": {"body": part}}
            )

    async def send_buttons(
        self,
        to_phone: str,
        body: str,
        options: list[OutboundOption],
    ) -> None:
        if len(options) > 3:
            raise ValueError("Meta Cloud API reply buttons support at most 3 buttons.")
        to_norm = normalize_phone_e164(to_phone).lstrip("+")
        buttons = [
            {"type": "reply", "reply": {"id": opt.id, "title": opt.title[:20]}}
            for opt in options
        ]
        await self._post_graph_message(
            {
                "to": to_norm,
                "type": "interactive",
                "interactive": {
                    "type": "button",
                    "body": {"text": body[:1024]},
                    "action": {"buttons": buttons},
                },
            }
        )

    async def send_list(
        self,
        to_phone: str,
        body: str,
        button_label: str,
        options: list[OutboundOption],
    ) -> None:
        if len(options) > 10:
            raise ValueError("Meta Cloud API list messages support at most 10 rows.")
        to_norm = normalize_phone_e164(to_phone).lstrip("+")
        rows = [
            {
                "id": opt.id,
                "title": opt.title[:24],
                **({"description": opt.description[:72]} if opt.description else {}),
            }
            for opt in options
        ]
        await self._post_graph_message(
            {
                "to": to_norm,
                "type": "interactive",
                "interactive": {
                    "type": "list",
                    "body": {"text": body[:1024]},
                    "action": {
                        "button": button_label[:20],
                        "sections": [{"title": button_label[:24], "rows": rows}],
                    },
                },
            }
        )

    async def send_audio(
        self,
        to_phone: str,
        audio_bytes: bytes,
        *,
        mime_type: str = "audio/ogg; codecs=opus",
        public_media_url: str | None = None,
    ) -> bool:
        del public_media_url
        token = self.settings.WHATSAPP_META_ACCESS_TOKEN.strip()
        phone_id = self.settings.WHATSAPP_META_PHONE_NUMBER_ID.strip()
        if not token or not phone_id:
            return False
        upload_url = f"{self._graph_base()}/{phone_id}/media"
        async with self._client(timeout_s=20.0) as client:
            up = await client.post(
                upload_url,
                headers=self._auth_headers(),
                data={"messaging_product": "whatsapp", "type": mime_type},
                files={"file": ("reply.ogg", audio_bytes, mime_type)},
            )
            if up.status_code >= 400:
                return False
            media_id = str(up.json().get("id") or "").strip()
            if not media_id:
                return False
        to_norm = normalize_phone_e164(to_phone).lstrip("+")
        return await self._post_graph_message(
            {"to": to_norm, "type": "audio", "audio": {"id": media_id}}
        )

    async def send_image(
        self,
        to_phone: str,
        image_bytes: bytes,
        *,
        caption: str = "",
        public_media_url: str | None = None,
    ) -> bool:
        del public_media_url
        token = self.settings.WHATSAPP_META_ACCESS_TOKEN.strip()
        phone_id = self.settings.WHATSAPP_META_PHONE_NUMBER_ID.strip()
        if not token or not phone_id:
            return False
        upload_url = f"{self._graph_base()}/{phone_id}/media"
        async with self._client(timeout_s=20.0) as client:
            up = await client.post(
                upload_url,
                headers=self._auth_headers(),
                data={"messaging_product": "whatsapp", "type": "image/png"},
                files={"file": ("card.png", image_bytes, "image/png")},
            )
            if up.status_code >= 400:
                return False
            media_id = str(up.json().get("id") or "").strip()
            if not media_id:
                return False
        to_norm = normalize_phone_e164(to_phone).lstrip("+")
        image_obj: dict[str, Any] = {"id": media_id}
        if caption.strip():
            image_obj["caption"] = caption.strip()[:1024]
        return await self._post_graph_message(
            {"to": to_norm, "type": "image", "image": image_obj}
        )


def build_whatsapp_adapter(
    settings: Settings,
    *,
    transport: httpx.AsyncBaseTransport | None = None,
) -> WhatsAppProviderAdapter:
    """Factory returning the configured WhatsApp provider adapter."""
    if settings.WHATSAPP_PROVIDER == "meta":
        return MetaWhatsAppAdapter(settings, transport=transport)
    return TwilioWhatsAppAdapter(settings, transport=transport)
