"""Unit, security, privacy, and 5-language state-machine tests for WhatsApp webhook & bot."""

from __future__ import annotations

import json
import sqlite3
from pathlib import Path
from urllib.parse import urlencode

import httpx
import pytest
from fastapi.testclient import TestClient

from app.config import Settings
from app.main import create_app
from app.providers.sarvam import SarvamClient
from app.routers.whatsapp import drain_pending_whatsapp_tasks
from app.schemas import (
    AskCitation,
    AskResult,
    DailyWeatherSummary,
    MandiPricesResponse,
    OutlookResponse,
    RainLevel,
    Season,
    SoilType,
    VoiceTranscribeResponse,
    VoiceUnderstandResponse,
    WeatherResponse,
)
from app.services.whatsapp_bot import load_whatsapp_catalog
from app.services.whatsapp_providers import (
    MetaWhatsAppAdapter,
    OutboundOption,
    TwilioWhatsAppAdapter,
    chunk_whatsapp_text,
    compute_meta_signature,
    compute_twilio_signature,
    derive_user_key,
    hash_phone,
    looks_like_bsuid,
)

FIXTURES_DIR = Path(__file__).parent / "fixtures" / "whatsapp"
TEST_SALT = "test-whatsapp-salt-0123456789abcdef"
TEST_TWILIO_TOKEN = "twilio_test_auth_token_secret"
TEST_TWILIO_SID = "AC" + "0" * 32
TEST_META_SECRET = "meta_test_app_secret"
TEST_META_VERIFY = "meta_test_verify_token"
TEST_WEBHOOK_URL = "https://example.test/v1/whatsapp/webhook"
RAW_PHONE = "+919876543210"


class FakeAdapter(TwilioWhatsAppAdapter):
    """Records outbound calls without touching the network while using real signature logic."""

    def __init__(self, settings: Settings, media_bytes: bytes = b"OggSfakeopus") -> None:
        super().__init__(settings)
        self.sent: list[dict[str, object]] = []
        self.media_bytes = media_bytes

    async def send_text(self, to_phone: str, body: str) -> None:
        self.sent.append({"kind": "text", "to": to_phone, "body": body})

    async def send_buttons(self, to_phone: str, body: str, options: list[OutboundOption]) -> None:
        assert len(options) <= 3
        self.sent.append(
            {"kind": "buttons", "to": to_phone, "body": body, "options": [o.id for o in options]}
        )

    async def send_list(
        self, to_phone: str, body: str, button_label: str, options: list[OutboundOption]
    ) -> None:
        assert len(options) <= 10
        self.sent.append(
            {
                "kind": "list",
                "to": to_phone,
                "body": body,
                "button": button_label,
                "options": [o.id for o in options],
            }
        )

    async def send_image(
        self,
        to_phone: str,
        image_bytes: bytes,
        *,
        caption: str = "",
        public_media_url: str | None = None,
    ) -> bool:
        self.sent.append(
            {
                "kind": "image",
                "to": to_phone,
                "body": caption,
                "url": public_media_url,
                "bytes": len(image_bytes),
            }
        )
        return True

    async def download_media(self, media_ref: str, fallback_mime: str = ""):
        from app.services.whatsapp_providers import DownloadedMedia, MediaTooLargeError

        if len(self.media_bytes) > self.settings.WHATSAPP_MAX_MEDIA_BYTES:
            raise MediaTooLargeError("too large")
        return DownloadedMedia(
            content=self.media_bytes,
            content_type=fallback_mime or "audio/ogg",
            filename="voice.ogg",
        )


def _twilio_settings(tmp_path: Path, **overrides) -> Settings:
    base = {
        "DB_PATH": str(tmp_path / "wa.db"),
        "WHATSAPP_ENABLED": True,
        "WHATSAPP_PROVIDER": "twilio",
        "WHATSAPP_TWILIO_ACCOUNT_SID": TEST_TWILIO_SID,
        "WHATSAPP_TWILIO_AUTH_TOKEN": TEST_TWILIO_TOKEN,
        "WHATSAPP_TWILIO_FROM": "whatsapp:+14155238886",
        "WHATSAPP_TWILIO_WEBHOOK_URL": TEST_WEBHOOK_URL,
        "WHATSAPP_PHONE_HASH_SALT": TEST_SALT,
        "WHATSAPP_MEDIA_SIGNING_SECRET": "test-media-signing-secret-0123456789",
        "WHATSAPP_RATE_LIMIT_PER_MIN": 20,
        "WHATSAPP_MEDIA_RATE_LIMIT_PER_MIN": 2,
        "WHATSAPP_MAX_TEXT_CHARS": 200,
        "WHATSAPP_SEND_IMAGES": False,
    }
    base.update(overrides)
    return Settings(**base)


def _meta_settings(tmp_path: Path, **overrides) -> Settings:
    base = {
        "DB_PATH": str(tmp_path / "wa_meta.db"),
        "WHATSAPP_ENABLED": True,
        "WHATSAPP_PROVIDER": "meta",
        "WHATSAPP_META_APP_SECRET": TEST_META_SECRET,
        "WHATSAPP_META_ACCESS_TOKEN": "meta_test_token",
        "WHATSAPP_META_PHONE_NUMBER_ID": "100000000000002",
        "WHATSAPP_META_VERIFY_TOKEN": TEST_META_VERIFY,
        "WHATSAPP_PHONE_HASH_SALT": TEST_SALT,
        "WHATSAPP_MEDIA_SIGNING_SECRET": "test-media-signing-secret-0123456789",
        "WHATSAPP_SEND_IMAGES": False,
    }
    base.update(overrides)
    return Settings(**base)


def _post_twilio(client: TestClient, params: dict[str, str], *, bad_sig: bool = False):
    sig = compute_twilio_signature(TEST_WEBHOOK_URL, params, TEST_TWILIO_TOKEN)
    if bad_sig:
        sig = "invalid="
    body = urlencode(params)
    resp = client.post(
        "/v1/whatsapp/webhook",
        content=body,
        headers={
            "Content-Type": "application/x-www-form-urlencoded",
            "X-Twilio-Signature": sig,
        },
    )
    if client.portal is not None:
        client.portal.call(drain_pending_whatsapp_tasks, client.app)
    return resp


def test_whatsapp_catalog_covers_all_five_languages_equally():
    cat = load_whatsapp_catalog()
    expected = {"en", "kn", "hi", "te", "ta"}
    assert set(cat["messages"].keys()) == expected
    assert {item["code"] for item in cat["languages"]} == expected
    en_keys = set(cat["messages"]["en"].keys())
    for loc in expected:
        assert set(cat["messages"][loc].keys()) == en_keys
        for slot in ("soil", "season", "rain", "water"):
            assert set(cat["messages"][loc]["options"][slot].keys()) == set(
                cat["messages"]["en"]["options"][slot].keys()
            )


def test_webhook_disabled_by_default_returns_404(tmp_path: Path):
    cfg = Settings(DB_PATH=str(tmp_path / "off.db"), WHATSAPP_ENABLED=False)
    app = create_app(cfg)
    wa_paths = [p for p in app.openapi().get("paths", {}) if p.startswith("/v1/whatsapp")]
    assert wa_paths == [], f"WhatsApp routes must not be mounted when disabled: {wa_paths}"
    with TestClient(app) as client:
        assert client.get("/v1/whatsapp/webhook").status_code == 404
        assert client.post("/v1/whatsapp/webhook", json={}).status_code == 404
        assert client.get("/v1/whatsapp/card/" + "a" * 16 + "." + "b" * 43 + ".png").status_code == 404
        assert client.get("/v1/whatsapp/media/" + "c" * 24 + ".png").status_code == 404
        pub = client.get("/v1/config/public")
        assert pub.status_code == 200
        assert pub.json()["whatsapp"]["enabled"] is False


def test_meta_challenge_and_raw_body_signature_and_status_ignore(tmp_path: Path):
    cfg = _meta_settings(tmp_path)
    app = create_app(cfg)
    raw_text = (FIXTURES_DIR / "meta_text.json").read_bytes()
    raw_status = (FIXTURES_DIR / "meta_status.json").read_bytes()

    sent_meta: list[dict] = []

    class FakeMeta(MetaWhatsAppAdapter):
        async def send_buttons(self, to_phone: str, body: str, options: list[OutboundOption]) -> None:
            sent_meta.append({"kind": "buttons", "to": to_phone, "opts": [o.id for o in options]})

    app.state.whatsapp_adapter = FakeMeta(cfg)

    with TestClient(app) as client:
        ok = client.get(
            "/v1/whatsapp/webhook",
            params={
                "hub.mode": "subscribe",
                "hub.verify_token": TEST_META_VERIFY,
                "hub.challenge": "123456",
            },
        )
        assert ok.status_code == 200
        assert ok.text == "123456"

        bad = client.get(
            "/v1/whatsapp/webhook",
            params={
                "hub.mode": "subscribe",
                "hub.verify_token": "wrong",
                "hub.challenge": "123456",
            },
        )
        assert bad.status_code == 403

        # Tampered signature rejected with 403
        r_bad = client.post(
            "/v1/whatsapp/webhook",
            content=raw_text,
            headers={"Content-Type": "application/json", "X-Hub-Signature-256": "sha256=deadbeef"},
        )
        assert r_bad.status_code == 403

        # Valid signed text fixture triggers opt-in welcome
        sig_text = compute_meta_signature(raw_text, TEST_META_SECRET)
        r_ok = client.post(
            "/v1/whatsapp/webhook",
            content=raw_text,
            headers={"Content-Type": "application/json", "X-Hub-Signature-256": sig_text},
        )
        assert r_ok.status_code == 200
        assert r_ok.json()["processed"] == 1
        client.portal.call(drain_pending_whatsapp_tasks, app)
        assert sent_meta[0]["opts"] == ["opt:start", "opt:stop"]

        # Replay of identical message id is ignored
        r_dup = client.post(
            "/v1/whatsapp/webhook",
            content=raw_text,
            headers={"Content-Type": "application/json", "X-Hub-Signature-256": sig_text},
        )
        assert r_dup.status_code == 200
        assert r_dup.json()["duplicates"] == 1
        assert len(sent_meta) == 1

        # Delivery status callback returns 200 ignored
        sig_status = compute_meta_signature(raw_status, TEST_META_SECRET)
        r_stat = client.post(
            "/v1/whatsapp/webhook",
            content=raw_status,
            headers={"Content-Type": "application/json", "X-Hub-Signature-256": sig_status},
        )
        assert r_stat.status_code == 200
        assert r_stat.json()["status"] == "ignored"


def test_twilio_signature_chunking_retention_and_audio_only_rule(tmp_path: Path):
    cfg = _twilio_settings(tmp_path)
    recorded_posts: list[dict[str, str]] = []

    def handler(request: httpx.Request) -> httpx.Response:
        from urllib.parse import parse_qsl

        recorded_posts.append(dict(parse_qsl(request.content.decode("utf-8"))))
        return httpx.Response(201, json={"sid": "SM0001"})

    adapter = TwilioWhatsAppAdapter(cfg, transport=httpx.MockTransport(handler))
    long_text = " ".join(["crop"] * 500)
    chunks = chunk_whatsapp_text(long_text, max_len=1600)
    assert len(chunks) >= 2
    assert all(len(c) <= 1600 for c in chunks)

    import asyncio

    asyncio.run(adapter.send_text(RAW_PHONE, long_text))
    assert len(recorded_posts) == len(chunks)
    assert recorded_posts[0]["ContentRetention"] == "discard"
    assert recorded_posts[0]["AddressRetention"] == "obfuscate"

    # Audio send must NEVER include Body (Twilio docs rule: WhatsApp ignores Body with audio)
    ok_audio = asyncio.run(
        adapter.send_audio(RAW_PHONE, b"OggS", public_media_url="https://cdn.example.test/reply.ogg")
    )
    assert ok_audio is True
    audio_post = recorded_posts[-1]
    assert "MediaUrl" in audio_post
    assert "Body" not in audio_post

    # Without public_media_url, gracefully returns False
    assert asyncio.run(adapter.send_audio(RAW_PHONE, b"OggS")) is False


@pytest.mark.parametrize(
    "lang_idx,lang_code", [("1", "en"), ("2", "kn"), ("3", "hi"), ("4", "te"), ("5", "ta")]
)
def test_full_five_language_flow_and_privacy_invariant(tmp_path: Path, lang_idx: str, lang_code: str):
    cfg = _twilio_settings(tmp_path)
    app = create_app(cfg)
    adapter = FakeAdapter(cfg)
    app.state.whatsapp_adapter = adapter

    with TestClient(app) as client:
        # Bad signature rejected
        r_bad = _post_twilio(
            client,
            {"MessageSid": f"SM_BAD_{lang_code}", "From": f"whatsapp:{RAW_PHONE}", "Body": "hi"},
            bad_sig=True,
        )
        assert r_bad.status_code == 403

        # 1. First contact -> opt-in welcome
        _post_twilio(
            client, {"MessageSid": f"SM1_{lang_code}", "From": f"whatsapp:{RAW_PHONE}", "Body": "hi"}
        )
        assert adapter.sent[-1]["kind"] == "buttons"
        assert adapter.sent[-1]["options"] == ["opt:start", "opt:stop"]

        # 2. Opt in -> language picker (5 items list)
        _post_twilio(
            client,
            {"MessageSid": f"SM2_{lang_code}", "From": f"whatsapp:{RAW_PHONE}", "ButtonPayload": "opt:start"},
        )
        assert adapter.sent[-1]["kind"] == "list"
        assert len(adapter.sent[-1]["options"]) == 5

        # 3. Choose language -> main menu
        _post_twilio(
            client, {"MessageSid": f"SM3_{lang_code}", "From": f"whatsapp:{RAW_PHONE}", "Body": lang_idx}
        )
        assert adapter.sent[-1]["kind"] == "buttons"
        assert adapter.sent[-1]["options"] == ["menu:find", "menu:ask", "menu:lang"]

        # 4. Find my crop -> Q1..Q4 -> Top 3 results
        _post_twilio(
            client,
            {"MessageSid": f"SM4_{lang_code}", "From": f"whatsapp:{RAW_PHONE}", "ButtonPayload": "menu:find"},
        )
        _post_twilio(
            client,
            {"MessageSid": f"SM5_{lang_code}", "From": f"whatsapp:{RAW_PHONE}", "ListId": "soil:black"},
        )
        _post_twilio(
            client,
            {
                "MessageSid": f"SM6_{lang_code}",
                "From": f"whatsapp:{RAW_PHONE}",
                "ButtonPayload": "season:kharif",
            },
        )
        _post_twilio(
            client,
            {
                "MessageSid": f"SM7_{lang_code}",
                "From": f"whatsapp:{RAW_PHONE}",
                "ButtonPayload": "rain:medium",
            },
        )
        _post_twilio(
            client,
            {"MessageSid": f"SM8_{lang_code}", "From": f"whatsapp:{RAW_PHONE}", "ListId": "water:rainfed"},
        )
        res_msg = str(adapter.sent[-1]["body"])
        assert "1800-180-1551" in res_msg
        assert "1." in res_msg

        # 5. STOP opt-out wipes answers and silences follow-ups until START
        _post_twilio(
            client, {"MessageSid": f"SM9_{lang_code}", "From": f"whatsapp:{RAW_PHONE}", "Body": "STOP"}
        )
        count_after_stop = len(adapter.sent)
        _post_twilio(
            client,
            {"MessageSid": f"SM10_{lang_code}", "From": f"whatsapp:{RAW_PHONE}", "Body": "Should I sow?"},
        )
        assert len(adapter.sent) == count_after_stop

        # 6. Privacy invariant: raw phone never stored anywhere in SQLite
        with sqlite3.connect(str(tmp_path / "wa.db")) as conn:
            dump = "\n".join(str(row) for row in conn.execute("SELECT * FROM whatsapp_sessions").fetchall())
            dump += "\n".join(
                str(row) for row in conn.execute("SELECT * FROM whatsapp_seen_messages").fetchall()
            )
        assert RAW_PHONE not in dump
        assert "9876543210" not in dump
        assert hash_phone(RAW_PHONE, TEST_SALT) in dump


def test_voice_confirmation_location_ask_and_abuse_guards(tmp_path: Path, monkeypatch):
    cfg = _twilio_settings(tmp_path, WHATSAPP_MEDIA_RATE_LIMIT_PER_MIN=2, WHATSAPP_MAX_TEXT_CHARS=120)
    app = create_app(cfg)
    adapter = FakeAdapter(cfg)
    app.state.whatsapp_adapter = adapter

    async def fake_transcribe(audio_bytes, **kwargs):
        return VoiceTranscribeResponse(
            transcript="black soil kharif", lang="en", provider="sarvam", latency_ms=12.0
        )

    async def fake_understand(req, **kwargs):
        return VoiceUnderstandResponse(
            soil=SoilType.BLACK,
            season=Season.KHARIF,
            confidence=0.9,
            needs_confirmation=True,
            provider="synonyms",
        )

    async def fake_weather(lat, lon, **kwargs):
        return WeatherResponse(
            status="ok",
            latitude=lat,
            longitude=lon,
            timezone="Asia/Kolkata",
            daily=[
                DailyWeatherSummary(
                    date="2026-12-20", temp_max_c=31.0, temp_min_c=20.0, precipitation_sum_mm=5.5
                )
            ],
            fetched_at="2026-12-19T00:00:00+00:00",
        )

    async def fake_outlook(lat, lon, season, **kwargs):
        return OutlookResponse(
            status="ok",
            latitude=lat,
            longitude=lon,
            season=season,
            rain_level=RainLevel.MEDIUM,
            mean_precipitation_mm=650.0,
            fetched_at="2026-12-19T00:00:00+00:00",
        )

    async def fake_mandi(**kwargs):
        return MandiPricesResponse(status="empty", state="Karnataka", fetched_at="2026-12-19T00:00:00+00:00")

    async def fake_ask(req, **kwargs):
        return AskResult(
            answer="Check soil moisture before sowing.",
            language="en",
            detected_language="en",
            safety_decision="in_scope",
            safety_category="agronomy",
            grounded=True,
            citations=[AskCitation(id="c1", title="ICAR Guide", source="ICAR", url="https://icar.org.in")],
        )

    monkeypatch.setattr("app.services.whatsapp_bot.transcribe_voice", fake_transcribe)
    monkeypatch.setattr("app.services.whatsapp_bot.understand_transcript", fake_understand)
    monkeypatch.setattr("app.services.whatsapp_bot.get_weather", fake_weather)
    monkeypatch.setattr("app.services.whatsapp_bot.get_outlook", fake_outlook)
    monkeypatch.setattr("app.services.whatsapp_bot.get_mandi_prices", fake_mandi)
    monkeypatch.setattr("app.services.whatsapp_bot.answer_ask_question", fake_ask)

    with TestClient(app) as client:
        _post_twilio(client, {"MessageSid": "V1", "From": f"whatsapp:{RAW_PHONE}", "Body": "hi"})
        _post_twilio(
            client, {"MessageSid": "V2", "From": f"whatsapp:{RAW_PHONE}", "ButtonPayload": "opt:start"}
        )
        _post_twilio(client, {"MessageSid": "V3", "From": f"whatsapp:{RAW_PHONE}", "Body": "1"})

        # Oversized text rejected without hitting /v1/ask
        _post_twilio(client, {"MessageSid": "V4", "From": f"whatsapp:{RAW_PHONE}", "Body": "x" * 200})
        assert "120" in str(adapter.sent[-1]["body"])

        # Voice note asks confirmation (never acts silently)
        _post_twilio(
            client,
            {
                "MessageSid": "V5",
                "From": f"whatsapp:{RAW_PHONE}",
                "NumMedia": "1",
                "MediaUrl0": "https://api.twilio.com/media/1",
                "MediaContentType0": "audio/ogg; codecs=opus",
            },
        )
        assert adapter.sent[-1]["kind"] == "buttons"
        assert adapter.sent[-1]["options"] == ["confirm:yes", "confirm:no"]
        assert "Black soil" in str(adapter.sent[-1]["body"])

        # No raw transcript stored in SQLite
        with sqlite3.connect(str(tmp_path / "wa.db")) as conn:
            dump = "\n".join(
                str(row) for row in conn.execute("SELECT answers_json FROM whatsapp_sessions").fetchall()
            )
        assert "black soil kharif" not in dump.lower()

        # Confirm Yes -> commits soil+season and prompts next missing step (rain)
        _post_twilio(
            client, {"MessageSid": "V6", "From": f"whatsapp:{RAW_PHONE}", "ButtonPayload": "confirm:yes"}
        )
        assert adapter.sent[-1]["options"] == ["rain:low", "rain:medium", "rain:high"]

        # Shared location returns weather + outlook summary
        _post_twilio(
            client,
            {
                "MessageSid": "V7",
                "From": f"whatsapp:{RAW_PHONE}",
                "Latitude": "12.9716",
                "Longitude": "77.5946",
                "Label": "Bengaluru",
            },
        )
        loc_text = str(adapter.sent[-1]["body"])
        assert "31.0" in loc_text and "650" in loc_text and "Open-Meteo" in loc_text

        # Free question calls /v1/ask pipeline with citations
        _post_twilio(
            client, {"MessageSid": "V8", "From": f"whatsapp:{RAW_PHONE}", "ButtonPayload": "menu:ask"}
        )
        _post_twilio(
            client, {"MessageSid": "V9", "From": f"whatsapp:{RAW_PHONE}", "Body": "Should I sow tomorrow?"}
        )
        ask_text = str(adapter.sent[-1]["body"])
        assert "Check soil moisture" in ask_text and "ICAR Guide" in ask_text

        # Oversized audio triggers clean message without crashing
        adapter.media_bytes = b"0" * (cfg.WHATSAPP_MAX_MEDIA_BYTES + 1)
        _post_twilio(
            client,
            {
                "MessageSid": "V10",
                "From": f"whatsapp:{RAW_PHONE}",
                "NumMedia": "1",
                "MediaUrl0": "https://api.twilio.com/media/2",
                "MediaContentType0": "audio/ogg",
            },
        )
        assert "2 MB" in str(adapter.sent[-1]["body"])

        # Media flood beyond limit=2 is throttled cleanly
        r_flood = _post_twilio(
            client,
            {
                "MessageSid": "V11",
                "From": f"whatsapp:{RAW_PHONE}",
                "NumMedia": "1",
                "MediaUrl0": "https://api.twilio.com/media/3",
                "MediaContentType0": "audio/ogg",
            },
        )
        assert r_flood.status_code == 200
        assert r_flood.json()["rate_limited"] == 1


def test_sarvam_tts_opus_requires_supported_sample_rate():
    import asyncio

    cfg = Settings(SARVAM_API_KEY="test_sarvam_key")
    captured: list[dict] = []

    def handler(request: httpx.Request) -> httpx.Response:
        captured.append(json.loads(request.content.decode("utf-8")))
        return httpx.Response(200, json={"audios": ["T2dnUw=="]})

    client = SarvamClient(cfg, transport=httpx.MockTransport(handler))
    with pytest.raises(ValueError, match="speech_sample_rate"):
        asyncio.run(client.tts("hello", output_audio_codec="opus"))

    asyncio.run(client.tts("hello", output_audio_codec="opus", speech_sample_rate=24000))
    assert captured[-1]["output_audio_codec"] == "opus"
    assert captured[-1]["speech_sample_rate"] == 24000


def test_visual_png_cards_and_media_route_and_twilio_send_image(tmp_path: Path):
    import asyncio

    from app.schemas import RainLevel, RecommendRequest, Season, SoilType, WaterSource
    from app.services.rules import recommend_crops
    from app.services.whatsapp_cards import (
        render_crop_result_card_png,
        render_language_card_png,
        render_option_sheet_png,
        render_welcome_card_png,
    )
    from app.services.whatsapp_media import get_media_store

    pngs = [
        render_welcome_card_png(),
        render_language_card_png(),
        render_option_sheet_png("soil"),
        render_option_sheet_png("season"),
        render_option_sheet_png("rain"),
        render_option_sheet_png("water"),
    ]
    rec = recommend_crops(
        RecommendRequest(
            soil=SoilType.BLACK, season=Season.KHARIF, rain=RainLevel.MEDIUM, water=WaterSource.RAINFED
        )
    )
    pngs.append(
        render_crop_result_card_png(
            rec.recommendations, {"soil": "black", "season": "kharif", "rain": "medium", "water": "rainfed"}
        )
    )
    for raw in pngs:
        assert raw.startswith(b"\x89PNG\r\n\x1a\n")
        assert len(raw) > 5000

    # Verify /v1/whatsapp/media/{token}.png serves valid PNG and rejects bad tokens
    cfg = _twilio_settings(tmp_path, WHATSAPP_SEND_IMAGES=True)
    app = create_app(cfg)
    tok = get_media_store().put(pngs[0], mime_type="image/png")
    with TestClient(app) as client:
        ok = client.get(f"/v1/whatsapp/media/{tok}.png")
        assert ok.status_code == 200
        assert ok.headers["content-type"] == "image/png"
        assert ok.content == pngs[0]
        assert client.get("/v1/whatsapp/media/short.png").status_code == 404
        assert client.get("/v1/whatsapp/media/nonexistent_token_0123456789.png").status_code == 404

    # Verify Twilio send_image sends BOTH MediaUrl and Body caption
    posted: list[dict[str, str]] = []

    def handler(request: httpx.Request) -> httpx.Response:
        from urllib.parse import parse_qsl

        posted.append(dict(parse_qsl(request.content.decode("utf-8"))))
        return httpx.Response(201, json={"sid": "SMIMG1"})

    adapter = TwilioWhatsAppAdapter(cfg, transport=httpx.MockTransport(handler))
    ok_send = asyncio.run(
        adapter.send_image(
            RAW_PHONE, pngs[0], caption="Choose soil 1-6", public_media_url="https://example.test/m.png"
        )
    )
    assert ok_send is True
    assert posted[-1]["MediaUrl"] == "https://example.test/m.png"
    assert posted[-1]["Body"] == "Choose soil 1-6"


def test_opted_in_hi_shows_menu_and_ask_strips_inline_tags(tmp_path: Path, monkeypatch):
    cfg = _twilio_settings(tmp_path, WHATSAPP_SEND_IMAGES=False)
    app = create_app(cfg)
    adapter = FakeAdapter(cfg)
    app.state.whatsapp_adapter = adapter

    ask_called = 0

    async def fake_ask(req, **kwargs):
        nonlocal ask_called
        ask_called += 1
        return AskResult(
            answer="Call Kisan Call Centre [helpline:kcc]. Verify locally [scheme:pm_kisan].",
            language="en",
            detected_language="en",
            safety_decision="in_scope",
            safety_category="schemes",
            grounded=True,
            citations=[
                AskCitation(
                    id="kcc", title="Kisan Call Centre Helpline", source="GoI", url="https://mkisan.gov.in"
                )
            ],
        )

    monkeypatch.setattr("app.services.whatsapp_bot.answer_ask_question", fake_ask)

    with TestClient(app) as client:
        # Opt in & pick English
        _post_twilio(client, {"MessageSid": "G1", "From": f"whatsapp:{RAW_PHONE}", "Body": "hi"})
        _post_twilio(
            client, {"MessageSid": "G2", "From": f"whatsapp:{RAW_PHONE}", "ButtonPayload": "opt:start"}
        )
        _post_twilio(client, {"MessageSid": "G3", "From": f"whatsapp:{RAW_PHONE}", "Body": "1"})

        # Sending 'hi' / 'menu' / 'namaste' while ALREADY opted in shows menu, NEVER calls /v1/ask
        for idx, word in enumerate(("hi", "menu", "namaste"), start=4):
            _post_twilio(client, {"MessageSid": f"G{idx}", "From": f"whatsapp:{RAW_PHONE}", "Body": word})
            assert adapter.sent[-1]["kind"] == "buttons"
            assert adapter.sent[-1]["options"] == ["menu:find", "menu:ask", "menu:lang"]
        assert ask_called == 0

        # Real question DOES call /v1/ask and strips raw [tag:id] tokens cleanly
        _post_twilio(
            client, {"MessageSid": "G7", "From": f"whatsapp:{RAW_PHONE}", "Body": "What is PM-KISAN?"}
        )
        assert ask_called == 1
        reply = str(adapter.sent[-1]["body"])
        assert "[helpline:kcc]" not in reply
        assert "[scheme:pm_kisan]" not in reply
        assert "Call Kisan Call Centre." in reply
        assert "https://mkisan.gov.in" in reply


def test_dynamic_individual_png_cards_per_option_and_crop(tmp_path: Path, monkeypatch):
    # Skip real sleep inside test
    async def _nosleep(_s: float) -> None:
        return None

    monkeypatch.setattr("app.services.whatsapp_bot.asyncio.sleep", _nosleep)

    cfg = _twilio_settings(tmp_path, WHATSAPP_SEND_IMAGES=True)
    app = create_app(cfg)
    adapter = FakeAdapter(cfg)
    app.state.whatsapp_adapter = adapter

    def _images_since(start_idx: int) -> list[dict[str, object]]:
        return [item for item in adapter.sent[start_idx:] if item["kind"] == "image"]

    with TestClient(app) as client:
        # Welcome -> 2 individual PNG cards (Start, Stop)
        _post_twilio(client, {"MessageSid": "D1", "From": f"whatsapp:{RAW_PHONE}", "Body": "hi"})
        assert len(_images_since(0)) == 2

        # Language picker -> 5 individual PNG cards (EN, KN, HI, TE, TA)
        mark = len(adapter.sent)
        _post_twilio(
            client, {"MessageSid": "D2", "From": f"whatsapp:{RAW_PHONE}", "ButtonPayload": "opt:start"}
        )
        assert len(_images_since(mark)) == 5

        # Menu -> 3 individual PNG cards
        mark = len(adapter.sent)
        _post_twilio(client, {"MessageSid": "D3", "From": f"whatsapp:{RAW_PHONE}", "Body": "1"})
        assert len(_images_since(mark)) == 3

        # Soil Q1 -> 6 individual PNG cards
        mark = len(adapter.sent)
        _post_twilio(
            client, {"MessageSid": "D4", "From": f"whatsapp:{RAW_PHONE}", "ButtonPayload": "menu:find"}
        )
        assert len(_images_since(mark)) == 6

        # Season Q2 -> 3 individual PNG cards
        mark = len(adapter.sent)
        _post_twilio(client, {"MessageSid": "D5", "From": f"whatsapp:{RAW_PHONE}", "Body": "1"})
        assert len(_images_since(mark)) == 3

        # Rain Q3 -> 3 individual PNG cards
        mark = len(adapter.sent)
        _post_twilio(client, {"MessageSid": "D6", "From": f"whatsapp:{RAW_PHONE}", "Body": "1"})
        assert len(_images_since(mark)) == 3

        # Water Q4 -> 5 individual PNG cards
        mark = len(adapter.sent)
        _post_twilio(client, {"MessageSid": "D7", "From": f"whatsapp:{RAW_PHONE}", "Body": "2"})
        assert len(_images_since(mark)) == 5

        # Top 3 recommendations -> 3 individual dynamic Crop Result PNG cards
        mark = len(adapter.sent)
        _post_twilio(client, {"MessageSid": "D8", "From": f"whatsapp:{RAW_PHONE}", "Body": "1"})
        crop_imgs = _images_since(mark)
        assert len(crop_imgs) == 3
        assert "1800-180-1551" in str(crop_imgs[-1]["body"])


def test_meta_bsuid_only_payload_keys_session_and_replies_with_bsuid(tmp_path: Path):
    """Meta privacy-username webhooks may omit `from` and send only `from_user_id` / `user_id`."""
    cfg = _meta_settings(tmp_path, WHATSAPP_HASH_SALT=TEST_SALT, WHATSAPP_SEND_IMAGES=False)
    app = create_app(cfg)
    sent_to: list[str] = []

    class FakeMeta(MetaWhatsAppAdapter):
        async def send_buttons(self, to_phone: str, body: str, options: list[OutboundOption]) -> None:
            sent_to.append(to_phone)

    app.state.whatsapp_adapter = FakeMeta(cfg)
    bsuid = "IN.13491208655302741918"
    assert looks_like_bsuid(bsuid)
    payload = {
        "object": "whatsapp_business_account",
        "entry": [
            {
                "id": "102290129340398",
                "changes": [
                    {
                        "field": "messages",
                        "value": {
                            "messaging_product": "whatsapp",
                            "contacts": [{"profile": {"name": "Farmer"}, "user_id": bsuid}],
                            "messages": [
                                {
                                    "from_user_id": bsuid,
                                    "id": "wamid.BSUID_TEST_1",
                                    "timestamp": "1766000001",
                                    "type": "text",
                                    "text": {"body": "hi"},
                                }
                            ],
                        },
                    }
                ],
            }
        ],
    }
    raw = json.dumps(payload).encode("utf-8")
    sig = compute_meta_signature(raw, TEST_META_SECRET)

    with TestClient(app) as client:
        r = client.post(
            "/v1/whatsapp/webhook",
            content=raw,
            headers={"Content-Type": "application/json", "X-Hub-Signature-256": sig},
        )
        assert r.status_code == 200
        client.portal.call(drain_pending_whatsapp_tasks, app)
        assert sent_to == [bsuid]

    # Stored session key must use bsuid:<BSUID>, never raw phone number
    with sqlite3.connect(str(cfg.resolved_db_path)) as conn:
        keys = [row[0] for row in conn.execute("SELECT phone_hash FROM whatsapp_sessions").fetchall()]
    assert keys == [f"bsuid:{bsuid}"]


def test_meta_131047_not_retried_and_503_retried_bounded():
    import asyncio

    calls_131047 = 0

    def handler_131047(req: httpx.Request) -> httpx.Response:
        nonlocal calls_131047
        calls_131047 += 1
        return httpx.Response(400, json={"error": {"code": 131047, "message": "Re-engagement message"}})

    cfg = Settings(
        WHATSAPP_ENABLED=True,
        WHATSAPP_PROVIDER="meta",
        WHATSAPP_META_ACCESS_TOKEN="tok",
        WHATSAPP_META_PHONE_NUMBER_ID="123456",
    )
    adapter_131047 = MetaWhatsAppAdapter(cfg, transport=httpx.MockTransport(handler_131047))
    ok_131047 = asyncio.run(adapter_131047._post_graph_message({"to": "919876543210", "type": "text"}))
    assert ok_131047 is False
    assert calls_131047 == 1

    calls_503 = 0

    def handler_503(req: httpx.Request) -> httpx.Response:
        nonlocal calls_503
        calls_503 += 1
        if calls_503 < 2:
            return httpx.Response(503, json={"error": {"code": 1, "message": "Temporary"}})
        return httpx.Response(200, json={"messages": [{"id": "wamid.ok"}]})

    adapter_503 = MetaWhatsAppAdapter(cfg, transport=httpx.MockTransport(handler_503))
    ok_503 = asyncio.run(adapter_503._post_graph_message({"to": "919876543210", "type": "text"}))
    assert ok_503 is True
    assert calls_503 == 2


@pytest.mark.parametrize(
    "cmd",
    [
        "delete my data",
        "ನನ್ನ ಡೇಟಾ ಅಳಿಸಿ",
        "मेरा डेटा हटाएं",
        "నా డేటా తొలగించు",
        "என் தரவை நீக்கு",
    ],
)
def test_delete_my_data_wipes_session_across_all_5_languages(tmp_path: Path, cmd: str):
    cfg = _twilio_settings(tmp_path)
    app = create_app(cfg)
    adapter = FakeAdapter(cfg)
    app.state.whatsapp_adapter = adapter

    with TestClient(app) as client:
        _post_twilio(client, {"MessageSid": "DL1", "From": f"whatsapp:{RAW_PHONE}", "Body": "hi"})
        user_key = hash_phone(RAW_PHONE, TEST_SALT)
        assert app.state.storage.get_whatsapp_session(user_key) is not None

        _post_twilio(client, {"MessageSid": "DL2", "From": f"whatsapp:{RAW_PHONE}", "Body": cmd})
        assert app.state.storage.get_whatsapp_session(user_key) is None
        assert len(adapter.sent) == 2


def test_monthly_outbound_cap_replies_once_and_stops(tmp_path: Path):
    cfg = _twilio_settings(tmp_path, WHATSAPP_MONTHLY_MESSAGE_CAP=2, WHATSAPP_SEND_IMAGES=False)
    app = create_app(cfg)
    adapter = FakeAdapter(cfg)
    app.state.whatsapp_adapter = adapter

    with TestClient(app) as client:
        _post_twilio(client, {"MessageSid": "CAP1", "From": f"whatsapp:{RAW_PHONE}", "Body": "hi"})
        _post_twilio(
            client, {"MessageSid": "CAP2", "From": f"whatsapp:{RAW_PHONE}", "ButtonPayload": "opt:start"}
        )
        # Next turn exceeds cap=2 -> polite cap_reached sent EXACTLY ONCE
        _post_twilio(client, {"MessageSid": "CAP3", "From": f"whatsapp:{RAW_PHONE}", "Body": "1"})
        assert len(adapter.sent) == 3
        assert "limit" in str(adapter.sent[-1]["body"]).lower()

        # Subsequent turns stay completely silent
        _post_twilio(client, {"MessageSid": "CAP4", "From": f"whatsapp:{RAW_PHONE}", "Body": "hello"})
        assert len(adapter.sent) == 3


def test_out_of_order_message_ignored(tmp_path: Path):
    cfg = _meta_settings(tmp_path, WHATSAPP_SEND_IMAGES=False)
    app = create_app(cfg)
    sent: list[dict] = []

    class FakeMeta(MetaWhatsAppAdapter):
        async def send_buttons(self, to_phone: str, body: str, options: list[OutboundOption]) -> None:
            sent.append({"kind": "buttons", "to": to_phone})

        async def send_text(self, to_phone: str, body: str) -> None:
            sent.append({"kind": "text", "to": to_phone, "body": body})

    app.state.whatsapp_adapter = FakeMeta(cfg)

    def _send_meta(mid: str, ts: str, text: str):
        raw = json.dumps(
            {
                "object": "whatsapp_business_account",
                "entry": [
                    {
                        "id": "1",
                        "changes": [
                            {
                                "field": "messages",
                                "value": {
                                    "messages": [
                                        {
                                            "from": "919876543210",
                                            "id": mid,
                                            "timestamp": ts,
                                            "type": "text",
                                            "text": {"body": text},
                                        }
                                    ]
                                },
                            }
                        ],
                    }
                ],
            }
        ).encode("utf-8")
        sig = compute_meta_signature(raw, TEST_META_SECRET)
        return client.post(
            "/v1/whatsapp/webhook",
            content=raw,
            headers={"Content-Type": "application/json", "X-Hub-Signature-256": sig},
        )

    with TestClient(app) as client:
        _send_meta("wamid.NEW", "1766000200", "hi")
        client.portal.call(drain_pending_whatsapp_tasks, app)
        assert len(sent) == 1

        # Older message arrives out of order -> ignored
        _send_meta("wamid.OLD", "1766000100", "STOP")
        client.portal.call(drain_pending_whatsapp_tasks, app)
        assert len(sent) == 1


def test_voice_forwards_ogg_opus_mime_without_disk_writes(tmp_path: Path):
    import asyncio

    from app.providers.registry import ProviderRegistry
    from app.services.voice import transcribe_voice

    captured: dict[str, str] = {}

    def handler(req: httpx.Request) -> httpx.Response:
        captured["body"] = req.content.decode("latin1")
        return httpx.Response(200, json={"transcript": "black soil"})

    cfg = Settings(SARVAM_API_KEY="test-key")
    registry = ProviderRegistry(cfg, transport=httpx.MockTransport(handler))
    res = asyncio.run(
        transcribe_voice(
            b"OggSfakeopusbytes",
            filename="voice.ogg",
            content_type="audio/ogg; codecs=opus",
            declared_duration_s=None,
            lang="en",
            registry=registry,
        )
    )
    assert res.transcript == "black soil"
    assert "audio/ogg" in captured["body"]
    assert "audio/wav" not in captured["body"]


def test_derive_user_key_prefers_bsuid_over_phone_hash():
    from app.services.whatsapp_providers import InboundWhatsAppMessage

    m_bsuid = InboundWhatsAppMessage(
        provider="meta",
        message_id="1",
        sender_phone=RAW_PHONE,
        bsuid="IN.9999999999",
        kind="text",
    )
    assert derive_user_key(m_bsuid, TEST_SALT) == "bsuid:IN.9999999999"

    m_phone = InboundWhatsAppMessage(
        provider="meta",
        message_id="2",
        sender_phone=RAW_PHONE,
        bsuid="",
        kind="text",
    )
    assert derive_user_key(m_phone, TEST_SALT) == hash_phone(RAW_PHONE, TEST_SALT)


def test_public_config_whatsapp_modes_and_production_safety(tmp_path: Path):
    """GET /v1/config/public returns non-secret runtime WhatsApp config and blocks sandbox in prod."""
    secret_keys = {"token", "secret", "auth", "salt", "verify_token", "account_sid"}

    # 1. Disabled by default
    cfg_off = _meta_settings(tmp_path, WHATSAPP_ENABLED=False, WHATSAPP_PUBLIC_NUMBER="+91 98765 43210")
    with TestClient(create_app(cfg_off)) as client:
        data = client.get("/v1/config/public").json()
        assert data["whatsapp"]["enabled"] is False
        assert data["whatsapp"]["number"] == ""
        assert secret_keys.isdisjoint({k.lower() for k in data["whatsapp"].keys()})

    # 2. Sandbox enabled in development with join phrase -> digits-only + join phrase
    cfg_sbx = _meta_settings(
        tmp_path,
        APP_ENV="development",
        WHATSAPP_ENABLED=True,
        WHATSAPP_PROVIDER="twilio",
        WHATSAPP_SANDBOX=True,
        WHATSAPP_PUBLIC_NUMBER="+1 (415) 523-8886",
        WHATSAPP_SANDBOX_JOIN_PHRASE="join demo-words",
        WHATSAPP_TWILIO_ACCOUNT_SID="AC_DUMMY_SID",
        WHATSAPP_TWILIO_AUTH_TOKEN="DUMMY_TOKEN",
        WHATSAPP_TWILIO_FROM="whatsapp:+14155238886",
    )
    with TestClient(create_app(cfg_sbx)) as client:
        data = client.get("/v1/config/public").json()
        assert data["whatsapp"] == {
            "enabled": True,
            "mode": "sandbox",
            "number": "14155238886",
            "prefill": "join demo-words",
        }

    # 3. Sandbox without join phrase -> disabled
    cfg_sbx_empty = cfg_sbx.model_copy(update={"WHATSAPP_SANDBOX_JOIN_PHRASE": "   "})
    with TestClient(create_app(cfg_sbx_empty)) as client:
        assert client.get("/v1/config/public").json()["whatsapp"]["enabled"] is False

    # 4. Production backend MUST refuse to expose sandbox mode by default
    cfg_prod_sbx = cfg_sbx.model_copy(update={"APP_ENV": "production", "PERSISTENT_STORE_VERIFIED": True})
    with TestClient(create_app(cfg_prod_sbx)) as client:
        data = client.get("/v1/config/public").json()
        assert data["whatsapp"] == {
            "enabled": False,
            "mode": "production",
            "number": "",
            "prefill": "",
        }

    # 4b. Explicit opt-in allows temporary sandbox demo on APP_ENV=production
    cfg_prod_sbx_opt = cfg_prod_sbx.model_copy(update={"WHATSAPP_ALLOW_SANDBOX_IN_PROD": True})
    with TestClient(create_app(cfg_prod_sbx_opt)) as client:
        data = client.get("/v1/config/public").json()
        assert data["whatsapp"] == {
            "enabled": True,
            "mode": "sandbox",
            "number": "14155238886",
            "prefill": "join demo-words",
        }

    # 5. Production mode with approved sender -> enabled + prefill "hi"
    cfg_prod = cfg_sbx.model_copy(
        update={"APP_ENV": "production", "PERSISTENT_STORE_VERIFIED": True, "WHATSAPP_SANDBOX": False}
    )
    with TestClient(create_app(cfg_prod)) as client:
        data = client.get("/v1/config/public").json()
        assert data["whatsapp"] == {
            "enabled": True,
            "mode": "production",
            "number": "14155238886",
            "prefill": "hi",
        }

    # 6. Invalid/short number -> disabled
    cfg_short = cfg_prod.model_copy(update={"WHATSAPP_PUBLIC_NUMBER": "1234"})
    with TestClient(create_app(cfg_short)) as client:
        assert client.get("/v1/config/public").json()["whatsapp"]["enabled"] is False


def test_twilio_signature_uses_configured_public_base_url_only(tmp_path: Path):
    """Twilio X-Twilio-Signature uses WHATSAPP_PUBLIC_BASE_URL, never request headers."""
    from urllib.parse import urlencode

    cfg = _twilio_settings(
        tmp_path,
        WHATSAPP_PUBLIC_BASE_URL="https://public.example.org",
        WHATSAPP_TWILIO_WEBHOOK_URL="",
    )
    adapter = TwilioWhatsAppAdapter(cfg)
    canonical = "https://public.example.org/v1/whatsapp/webhook"
    params = {"MessageSid": "SM123", "From": "whatsapp:+919876543210", "Body": "hi"}
    raw = urlencode(params).encode("utf-8")
    valid_sig = compute_twilio_signature(canonical, params, TEST_TWILIO_TOKEN)

    # Valid signature even if spoofed request_url / host differs
    assert adapter.verify_signature(
        raw_body=raw,
        headers={"X-Twilio-Signature": valid_sig},
        request_url="https://evil.example.net/v1/whatsapp/webhook",
        form_params=params,
    )
    # Tampered body fails
    assert not adapter.verify_signature(
        raw_body=raw,
        headers={"X-Twilio-Signature": valid_sig},
        request_url=canonical,
        form_params={**params, "Body": "tampered"},
    )
    # Signed for a different URL fails
    wrong_url_sig = compute_twilio_signature(
        "https://wrong.example.org/v1/whatsapp/webhook", params, TEST_TWILIO_TOKEN
    )
    assert not adapter.verify_signature(
        raw_body=raw,
        headers={"X-Twilio-Signature": wrong_url_sig},
        request_url=canonical,
        form_params=params,
    )
    # Missing header fails
    assert not adapter.verify_signature(raw_body=raw, headers={}, request_url=canonical, form_params=params)
    # Unconfigured canonical URL fails closed
    cfg_no_url = cfg.model_copy(update={"WHATSAPP_PUBLIC_BASE_URL": "", "WHATSAPP_TWILIO_WEBHOOK_URL": ""})
    assert not TwilioWhatsAppAdapter(cfg_no_url).verify_signature(
        raw_body=raw,
        headers={"X-Twilio-Signature": valid_sig},
        request_url=canonical,
        form_params=params,
    )


def test_stateless_signed_card_url_expiry_tamper_cache_and_restart(tmp_path: Path):
    """Signed card URLs work across fresh app restarts, cache renders, and reject tamper/expiry."""
    from app.services.whatsapp_media import (
        SignedCardRenderer,
        sign_card_token,
        verify_card_token,
    )

    secret = "media-signing-test-secret-0123456789"
    params = {
        "r": 1,
        "n": "Jowar",
        "tn": "crop-jowar",
        "sc": 5,
        "f": "Very good fit",
        "w": "Low",
        "d": "100-120 d",
        "rk": "Low",
        "soil": "black",
        "season": "kharif",
        "rain": "medium",
        "water": "rainfed",
    }
    tok = sign_card_token("crop", params, secret=secret, ttl_seconds=600)
    # Verify tampering & expiry
    tampered = tok[:-2] + ("AA" if tok[-2:] != "AA" else "BB")
    assert verify_card_token(tampered, secret=secret) is None
    expired = sign_card_token("crop", params, secret=secret, ttl_seconds=10, now=1000.0)
    assert verify_card_token(expired, secret=secret, now=1020.0) is None

    # Cache hit check
    renderer = SignedCardRenderer(max_items=4)
    p1 = renderer.render("crop", params)
    p2 = renderer.render("crop", params)
    assert p1 == p2 and p1.startswith(b"\x89PNG")
    assert renderer.misses == 1 and renderer.hits == 1

    # Fresh app instance ("restart") still serves the exact same signed URL
    cfg = _twilio_settings(
        tmp_path,
        WHATSAPP_MEDIA_SIGNING_SECRET=secret,
        WHATSAPP_PUBLIC_BASE_URL="https://public.example.org",
    )
    with TestClient(create_app(cfg)) as client:
        ok = client.get(f"/v1/whatsapp/card/{tok}.png")
        assert ok.status_code == 200 and ok.headers["content-type"] == "image/png"
        assert client.get(f"/v1/whatsapp/card/{tampered}.png").status_code == 404
        assert client.get(f"/v1/whatsapp/card/{expired}.png").status_code == 404


def test_whatsapp_refuses_prod_without_verified_persistent_store(tmp_path: Path):
    """Both Twilio and Meta refuse to start in APP_ENV=production unless PERSISTENT_STORE_VERIFIED=true."""
    from app.config import validate_whatsapp_fail_closed

    cfg_twilio = _twilio_settings(
        tmp_path, APP_ENV="production", PERSISTENT_STORE_VERIFIED=False, WHATSAPP_ENABLED=True
    )
    with pytest.raises(RuntimeError, match="PERSISTENT_STORE_VERIFIED"):
        validate_whatsapp_fail_closed(cfg_twilio)

    cfg_meta = _meta_settings(
        tmp_path, APP_ENV="production", PERSISTENT_STORE_VERIFIED=False, WHATSAPP_ENABLED=True
    )
    with pytest.raises(RuntimeError, match="PERSISTENT_STORE_VERIFIED"):
        validate_whatsapp_fail_closed(cfg_meta)


def test_twilio_status_callback_fast_ack_image_cap_and_sandbox_join_note(tmp_path: Path):
    """Status callbacks return 200 immediately; >5 MB images skipped; 63016 not retried; 5-lang join note."""
    import asyncio
    from urllib.parse import urlencode

    from app.services.whatsapp_bot import load_whatsapp_catalog

    # All 5 locales contain sandbox_join_note
    cat = load_whatsapp_catalog()["messages"]
    for loc in ("en", "kn", "hi", "te", "ta"):
        assert "72" in cat[loc]["sandbox_join_note"]

    # Status callback returns 200 ignored immediately
    cfg = _twilio_settings(
        tmp_path,
        WHATSAPP_PUBLIC_BASE_URL="https://public.example.org",
        WHATSAPP_SANDBOX=True,
    )
    app = create_app(cfg)
    params = {"MessageSid": "SM_STAT_1", "MessageStatus": "failed", "ErrorCode": "63016"}
    sig = compute_twilio_signature(
        "https://public.example.org/v1/whatsapp/webhook", params, TEST_TWILIO_TOKEN
    )
    with TestClient(app) as client:
        r = client.post(
            "/v1/whatsapp/webhook",
            content=urlencode(params),
            headers={
                "Content-Type": "application/x-www-form-urlencoded",
                "X-Twilio-Signature": sig,
            },
        )
        assert r.status_code == 200
        assert r.json() == {"status": "ignored", "processed": 0, "duplicates": 0}

    # Image > 5 MB rejected safely without calling Twilio API
    called = 0

    def _handler(request: httpx.Request) -> httpx.Response:
        nonlocal called
        called += 1
        return httpx.Response(400, json={"code": 63016})

    adapter = TwilioWhatsAppAdapter(cfg, transport=httpx.MockTransport(_handler))
    ok_big = asyncio.run(
        adapter.send_image(
            "+919876543210",
            b"0" * (TwilioWhatsAppAdapter.MAX_IMAGE_BYTES + 1),
            public_media_url="https://public.example.org/v1/whatsapp/card/abc.png",
        )
    )
    assert ok_big is False and called == 0

    # Policy error 63016 is never retried (single call only)
    ok_pol = asyncio.run(adapter._post_message({"To": "whatsapp:+919876543210", "Body": "hi"}))
    assert ok_pol is False and called == 1


def test_media_signing_secret_required_rotation_and_no_salt_fallback(tmp_path: Path):
    """Images enabled requires >=32-char WHATSAPP_MEDIA_SIGNING_SECRET; rotation accepts previous secret."""
    from app.config import validate_whatsapp_fail_closed
    from app.services.whatsapp_media import sign_card_token, verify_card_token

    # Missing or short WHATSAPP_MEDIA_SIGNING_SECRET must fail closed even when WHATSAPP_HASH_SALT is set
    cfg_missing = _twilio_settings(
        tmp_path,
        WHATSAPP_SEND_IMAGES=True,
        WHATSAPP_HASH_SALT="h" * 64,
        WHATSAPP_MEDIA_SIGNING_SECRET="",
    )
    with pytest.raises(RuntimeError, match="WHATSAPP_MEDIA_SIGNING_SECRET"):
        validate_whatsapp_fail_closed(cfg_missing)

    cfg_short = cfg_missing.model_copy(update={"WHATSAPP_MEDIA_SIGNING_SECRET": "too-short"})
    with pytest.raises(RuntimeError, match="WHATSAPP_MEDIA_SIGNING_SECRET"):
        validate_whatsapp_fail_closed(cfg_short)

    # Rotation: token signed with previous secret verifies under new secret + previous_secret
    old_sec = "old-secret-0123456789abcdef0123456789"
    new_sec = "new-secret-fedcba9876543210fedcba9876"
    tok = sign_card_token("opt", {"slot": "soil", "key": "black", "i": 1}, secret=old_sec)
    assert verify_card_token(tok, secret=new_sec) is None
    assert verify_card_token(tok, secret=new_sec, previous_secret=old_sec) == (
        "opt",
        {"slot": "soil", "key": "black", "i": 1},
    )


def test_signed_card_abuse_limits_allowlist_memory_cache_timing_and_ratelimit(tmp_path: Path):
    """Reject oversized/unknown/invalid signed tokens, bound cache bytes, <1s render, 429 burst."""
    import base64
    import hashlib
    import hmac
    import time

    from app.services.whatsapp_media import (
        MAX_TOKEN_CHARS,
        SignedCardRenderer,
        sign_card_token,
        verify_card_token,
    )

    secret = "media-abuse-test-secret-0123456789abcdef"

    def _raw_sign(payload_obj: dict) -> str:
        raw = json.dumps(payload_obj, sort_keys=True, separators=(",", ":")).encode("utf-8")
        b64 = base64.urlsafe_b64encode(raw).decode("ascii").rstrip("=")
        sig = (
            base64.urlsafe_b64encode(
                hmac.new(secret.encode("utf-8"), b64.encode("ascii"), hashlib.sha256).digest()
            )
            .decode("ascii")
            .rstrip("=")
        )
        return f"{b64}.{sig}"

    # Correctly signed token with unknown extra parameter MUST be rejected
    bad_extra = _raw_sign(
        {
            "k": "opt",
            "p": {"slot": "soil", "key": "black", "i": 1, "evil": "x"},
            "exp": int(time.time() + 600),
        }
    )
    assert verify_card_token(bad_extra, secret=secret) is None

    # Correctly signed token with invalid enum key MUST be rejected
    bad_enum = _raw_sign(
        {"k": "opt", "p": {"slot": "soil", "key": "plutonium", "i": 1}, "exp": int(time.time() + 600)}
    )
    assert verify_card_token(bad_enum, secret=secret) is None

    # Correctly signed oversized token (> MAX_TOKEN_CHARS) MUST be rejected
    oversized = _raw_sign(
        {
            "k": "menu",
            "p": {"i": 1, "t": "Find", "s": "x" * 2000, "c": "#B8F04A"},
            "exp": int(time.time() + 600),
        }
    )
    assert len(oversized) > MAX_TOKEN_CHARS
    assert verify_card_token(oversized, secret=secret) is None

    # Signing unknown key also raises ValueError
    with pytest.raises(ValueError):
        sign_card_token("opt", {"slot": "soil", "key": "black", "i": 1, "extra": 1}, secret=secret)

    # Render timing < 1.0s & memory-bounded cache eviction
    renderer = SignedCardRenderer(max_items=64, max_bytes=50_000)
    t0 = time.monotonic()
    p1 = renderer.render("opt", {"slot": "soil", "key": "black", "i": 1})
    elapsed = time.monotonic() - t0
    assert elapsed < 1.0, f"Card render too slow: {elapsed:.3f}s"
    assert p1.startswith(b"\x89PNG")
    # Rendering another distinct card when cache budget is tight evicts old entry
    renderer.render("opt", {"slot": "soil", "key": "red", "i": 2})
    assert renderer.total_bytes <= renderer.max_bytes

    # HTTP endpoint: 200 valid signed requests from one IP ALL succeed (not limited),
    # while 100 invalid/tampered requests from one IP hit 429 rate limiting.
    cfg = _twilio_settings(
        tmp_path,
        WHATSAPP_SEND_IMAGES=True,
        WHATSAPP_MEDIA_SIGNING_SECRET=secret,
        WHATSAPP_PUBLIC_BASE_URL="https://public.example.org",
    )
    valid_tok = sign_card_token("opt", {"slot": "soil", "key": "black", "i": 1}, secret=secret)
    with TestClient(create_app(cfg)) as client:
        valid_statuses = [client.get(f"/v1/whatsapp/card/{valid_tok}.png").status_code for _ in range(200)]
        assert valid_statuses == [200] * 200

        # Invalid/unknown/oversized tokens start returning 404 then get capped with 429
        assert client.get(f"/v1/whatsapp/card/{bad_extra}.png").status_code == 404
        assert client.get(f"/v1/whatsapp/card/{oversized}.png").status_code == 404
        invalid_statuses = [client.get(f"/v1/whatsapp/card/{bad_extra}.png").status_code for _ in range(100)]
        assert 404 in invalid_statuses and 429 in invalid_statuses


def test_global_limiter_exemption_matches_exact_signed_card_pattern_only(tmp_path: Path) -> None:
    """Global limiter exemption matches only a single-segment GET /v1/whatsapp/card/<payload>.<sig>.png."""
    from app.middleware import is_signed_card_route
    from app.services.whatsapp_media import sign_card_token

    secret = "t" * 48
    valid_tok = sign_card_token("opt", {"slot": "soil", "key": "black", "i": 1}, secret=secret)
    valid_path = f"/v1/whatsapp/card/{valid_tok}.png"
    assert is_signed_card_route("GET", valid_path, valid_path) is True
    assert is_signed_card_route("POST", valid_path, valid_path) is False
    assert is_signed_card_route("HEAD", valid_path, valid_path) is False

    bad_paths = [
        # Extra segment before token
        f"/v1/whatsapp/card/extra/{valid_tok}.png",
        # Trailing path after .png
        f"/v1/whatsapp/card/{valid_tok}.png/extra",
        f"/v1/whatsapp/card/{valid_tok}.png/",
        # Encoded slashes (raw_path vs decoded path)
        f"/v1/whatsapp/card/abc%2Fdefghij.{'A' * 43}.png",
        f"/v1/whatsapp/card/abc%252Fdefghij.{'A' * 43}.png",
        # Dot-dot traversal
        f"/v1/whatsapp/card/../{valid_tok}.png",
        f"/v1/whatsapp/card/..%2F{valid_tok}.png",
        f"/v1/whatsapp/card/{valid_tok}..png",
        # Non-signed single segment / prefix lookalikes
        "/v1/whatsapp/card/nosignature.png",
        f"/v1/whatsapp/card/{valid_tok}.png?extra=1",
        f"/v1/whatsapp/card-extra/{valid_tok}.png",
        f"/v1/whatsapp/card/{valid_tok}.png\n",
    ]
    for p in bad_paths:
        assert is_signed_card_route("GET", p, p) is False, f"Should not be exempt: {p!r}"
    # Even if normalized `path` looks valid, encoded/traversal `raw_path` must not be exempt.
    assert is_signed_card_route("GET", valid_path, f"/v1/whatsapp/card/..%2F{valid_tok}.png") is False
    assert is_signed_card_route("GET", valid_path, f"/v1/whatsapp/card/%2e{valid_tok}.png") is False

    # End-to-end check: non-matching card paths hit the global rate limiter and return 429.
    cfg = _twilio_settings(
        tmp_path,
        WHATSAPP_SEND_IMAGES=False,
        RATE_LIMIT_MAX_REQUESTS=3,
        RATE_LIMIT_WINDOW_SECONDS=60,
    )
    with TestClient(create_app(cfg)) as client:
        statuses = [
            client.get(f"/v1/whatsapp/card/extra/{valid_tok}.png").status_code,
            client.get(f"/v1/whatsapp/card/{valid_tok}.png/extra").status_code,
            client.get(f"/v1/whatsapp/card/abc%2Fdefghij.{'A' * 43}.png").status_code,
            client.get("/v1/whatsapp/card/nosignature.png").status_code,
            client.get(f"/v1/whatsapp/card/..%2F{valid_tok}.png").status_code,
        ]
        # First 3 consume the global window; subsequent odd paths MUST hit 429 (global limit).
        assert statuses[:3] == [404, 404, 404], f"Unexpected initial statuses: {statuses}"
        assert statuses[3:] == [429, 429], f"Odd paths bypassed global limiter: {statuses}"


def test_twilio_media_redirect_strips_auth_and_63038_aborts_card_burst(tmp_path: Path) -> None:
    """Twilio MediaUrl0 307 redirects must be followed without leaking Auth; 63038 must abort fast."""
    import asyncio

    import httpx

    from app.services.storage import SQLiteStorageAdapter
    from app.services.whatsapp_bot import MeteredWhatsAppAdapter, _send_dynamic_option_cards
    from app.services.whatsapp_providers import OutboundOption, TwilioWhatsAppAdapter

    cfg = _twilio_settings(
        tmp_path,
        WHATSAPP_SEND_IMAGES=True,
        WHATSAPP_PUBLIC_BASE_URL="https://public.example.org",
        WHATSAPP_MEDIA_SIGNING_SECRET="s" * 48,
    )

    seen_reqs: list[tuple[str, str | None]] = []

    def _media_handler(request: httpx.Request) -> httpx.Response:
        seen_reqs.append((str(request.url), request.headers.get("authorization")))
        if request.url.host == "api.twilio.com":
            return httpx.Response(
                307,
                headers={"Location": "https://mms.twiliocdn.com/media/ME_TEST"},
            )
        return httpx.Response(200, content=b"OggSfakeopus", headers={"Content-Type": "audio/ogg"})

    media_adapter = TwilioWhatsAppAdapter(cfg, transport=httpx.MockTransport(_media_handler))
    downloaded = asyncio.run(
        media_adapter.download_media(
            "https://api.twilio.com/2010-04-01/Accounts/AC_TEST/Messages/SM1/Media/ME1",
            fallback_mime="audio/ogg",
        )
    )
    assert downloaded.content == b"OggSfakeopus"
    assert downloaded.filename == "voice.ogg"
    assert len(seen_reqs) == 2
    assert seen_reqs[0][1] is not None and seen_reqs[0][1].startswith("Basic ")
    assert seen_reqs[1][0] == "https://mms.twiliocdn.com/media/ME_TEST"
    assert seen_reqs[1][1] is None, "Authorization header must be stripped on cross-origin redirect"

    # 63038 (daily Sandbox limit) must NOT retry, must set quota_exhausted, and must abort card bursts.
    post_calls = 0

    def _quota_handler(_request: httpx.Request) -> httpx.Response:
        nonlocal post_calls
        post_calls += 1
        return httpx.Response(429, json={"code": 63038, "message": "Daily limit exceeded"})

    storage = SQLiteStorageAdapter(cfg)
    inner = TwilioWhatsAppAdapter(cfg, transport=httpx.MockTransport(_quota_handler))
    metered = MeteredWhatsAppAdapter(inner, storage=storage, settings=cfg, locale="en")
    fake_png = b"\x89PNG\r\n\x1a\n" + b"\x00" * 16
    asyncio.run(
        _send_dynamic_option_cards(
            adapter=metered,
            to_phone="+919876543210",
            header_text="Pick a language",
            cards=[(fake_png, f"{i}. Opt") for i in range(1, 6)],
            signed_specs=[
                ("lang", {"i": i, "l": "English", "code": "EN", "c": "#B8F04A"}) for i in range(1, 6)
            ],
            settings=cfg,
            fallback_kind="list",
            fallback_options=[OutboundOption(id=f"lang:{i}", title=f"L{i}") for i in range(1, 6)],
        )
    )
    assert inner.quota_exhausted is True
    assert metered.quota_exhausted is True
    # Only the single header POST was attempted (no retries, no 5 image POSTs, no fallback list).
    assert post_calls == 1, f"Expected 1 POST before aborting on 63038, got {post_calls}"
