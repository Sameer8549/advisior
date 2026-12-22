"""Share-card localized text and official ICAR KVK directory guidance."""

from __future__ import annotations

from app.config import Settings
from app.schemas import KvkDirectoryResponse, LangCode, ShareTextResponse
from app.services.rules import load_rule_assets

_SHARE_TEMPLATES: dict[LangCode, str] = {
    "en": (
        "Crop Advisor recommends {crop} (Fit {fit}/5) for {soil} soil in {season} "
        "with {rain} rainfall and {water} irrigation."
    ),
    "kn": (
        "ಕ್ರಾಪ್ ಅಡ್ವೈಸರ್ ಶಿಫಾರಸು: {soil} ಮಣ್ಣು, {season} ಹಂಗಾಮು, {rain} ಮಳೆ ಮತ್ತು {water} ನೀರಾವರಿಗೆ "
        "{crop} (ಹೊಂದಾಣಿಕೆ {fit}/5)."
    ),
    "hi": (
        "क्रॉप एडवाइज़र सलाह: {soil} मिट्टी, {season} मौसम, {rain} वर्षा और {water} सिंचाई के लिए "
        "{crop} (उपयुक्तता {fit}/5)।"
    ),
    "te": (
        "క్రాప్ అడ్వైజర్ సిఫార్సు: {soil} నేల, {season} సీజన్, {rain} వర్షం మరియు {water} నీటికి {crop} (అనుకూలత {fit}/5)."
    ),
    "ta": (
        "கிராப் அட்வைசர் பரிந்துரை: {soil} மண், {season} பருவம், {rain} மழை மற்றும் {water} பாசனத்திற்கு "
        "{crop} (பொருத்தம் {fit}/5)."
    ),
}

_KVK_MESSAGES: dict[LangCode, str] = {
    "en": (
        "No open-licensed KVK coordinate dataset is published in bulk; open the official ICAR KVK "
        "Portal directory to locate your nearest verified Krishi Vigyan Kendra."
    ),
    "kn": (
        "ಅಧಿಕೃತ ಮುಕ್ತ KVK ಅಕ್ಷಾಂಶ/ರೇಖಾಂಶ ಡೇಟಾಸೆಟ್ ಲಭ್ಯವಿಲ್ಲದ ಕಾರಣ, ಹತ್ತಿರದ ಕೃಷಿ ವಿಜ್ಞಾನ ಕೇಂದ್ರವನ್ನು ಹುಡುಕಲು "
        "ಅಧಿಕೃತ ICAR KVK ಪೋರ್ಟಲ್ ಬಳಸಿ."
    ),
    "hi": (
        "खुला लाइसेंस प्राप्त KVK निर्देशांक डेटासेट उपलब्ध नहीं है; अपने निकटतम कृषि विज्ञान केंद्र को "
        "खोजने के लिए आधिकारिक ICAR KVK पोर्टल खोलें।"
    ),
    "te": (
        "బహిరంగ లైసెన్స్‌తో కూడిన KVK కోఆర్డినేట్ డేటాసెట్ అందుబాటులో లేదు; సమీప కృషి విజ్ఞాన కేంద్రాన్ని "
        "తెలుసుకోవడానికి అధికారిక ICAR KVK పోర్టల్ చూడండి."
    ),
    "ta": (
        "திறந்த உரிமம் பெற்ற KVK ஆயத்தொலைவு தரவுத்தொகுப்பு கிடைக்கவில்லை; அருகிலுள்ள வேளாண் அறிவியல் "
        "நிலையத்தை அறிய அதிகாரப்பூர்வ ICAR KVK இணையதளத்தைப் பயன்படுத்தவும்."
    ),
}


_OPTION_LABELS: dict[LangCode, dict[str, str]] = {
    "en": {},
    "kn": {
        "black": "ಕಪ್ಪು", "red": "ಕೆಂಪು", "alluvial": "ಮೆಕ್ಕಲು", "sandy": "ಮರಳು",
        "laterite": "ಲ್ಯಾಟರೈಟ್", "clay": "ಜೇಡಿ", "kharif": "ಮುಂಗಾರು (ಖರೀಫ್)",
        "rabi": "ಹಿಂಗಾರು (ರಬಿ)", "zaid": "ಬೇಸಿಗೆ (ಜೈದ್)", "low": "ಕಡಿಮೆ",
        "medium": "ಮಧ್ಯಮ", "high": "ಹೆಚ್ಚು", "rainfed": "ಮಳೆ ಆಧಾರಿತ",
        "canal": "ಕಾಲುವೆ", "borewell": "ಕೊಳವೆಬಾವಿ", "drip": "ಹನಿ ನೀರಾವರಿ",
        "mixed": "ಮಿಶ್ರ", "irrigated": "ನೀರಾವರಿ",
    },
    "hi": {
        "black": "काली", "red": "लाल", "alluvial": "जलोढ़", "sandy": "रेतीली",
        "laterite": "लैटेराइट", "clay": "चिकनी", "kharif": "खरीफ",
        "rabi": "रबी", "zaid": "जायद", "low": "कम", "medium": "मध्यम",
        "high": "अधिक", "rainfed": "वर्षा आधारित", "canal": "नहर",
        "borewell": "बोरवेल", "drip": "ड्रिप", "mixed": "मिश्रित", "irrigated": "सिंचित",
    },
    "te": {
        "black": "నల్లరేగడి", "red": "ఎర్ర", "alluvial": "ఒండ్రు", "sandy": "ఇసుక",
        "laterite": "లాటరైట్", "clay": "బంకమట్టి", "kharif": "ఖరీఫ్",
        "rabi": "రబీ", "zaid": "వేసవి", "low": "తక్కువ", "medium": "మధ్యస్థం",
        "high": "ఎక్కువ", "rainfed": "వర్షాధారం", "canal": "కాలువ",
        "borewell": "బోరుబావి", "drip": "డ్రిప్", "mixed": "మిశ్రమ", "irrigated": "నీటిపారుదల",
    },
    "ta": {
        "black": "கரிசல்", "red": "செம்மண்", "alluvial": "வண்டல்", "sandy": "மணல்",
        "laterite": "செம்புரை", "clay": "களிமண்", "kharif": "காரீப்",
        "rabi": "ரபி", "zaid": "கோடை", "low": "குறைவு", "medium": "நடுத்தரம்",
        "high": "அதிகம்", "rainfed": "மானாவாரி", "canal": "கால்வாய்",
        "borewell": "ஆழ்துளை கிணறு", "drip": "சொட்டுநீர்", "mixed": "கலப்பு", "irrigated": "பாசனம்",
    },
}


def _loc_opt(lang: LangCode, val: str) -> str:
    key = val.strip().lower()
    return _OPTION_LABELS.get(lang, {}).get(key, val)


def build_share_text(
    *,
    crop_id: str,
    fit: int,
    soil: str,
    season: str,
    rain: str,
    water: str,
    lang: LangCode,
    settings: Settings | None = None,
    app_url: str = "",
) -> ShareTextResponse:
    """Return short localized share message paired with frontend Canvas image generation."""
    _ = settings
    assets = load_rule_assets()
    cid = crop_id.strip().lower()
    crop_name = crop_id
    for c in assets.crops:
        if str(c.get("id", "")).lower() == cid or str(c.get("name", "")).lower() == cid:
            crop_name = str(c.get("names", {}).get(lang) or c.get("name") or crop_id)
            break

    tpl = _SHARE_TEMPLATES.get(lang, _SHARE_TEMPLATES["en"])
    text = tpl.format(
        crop=crop_name,
        fit=max(1, min(5, int(fit))),
        soil=_loc_opt(lang, soil),
        season=_loc_opt(lang, season),
        rain=_loc_opt(lang, rain),
        water=_loc_opt(lang, water),
    )
    clean_url = app_url.strip()
    if clean_url.startswith("https://") and len(clean_url) <= 200:
        text = f"{text}\n{clean_url}"
    return ShareTextResponse(crop_id=cid, crop_name=crop_name, language=lang, text=text)


def get_kvk_directory(lang: LangCode) -> KvkDirectoryResponse:
    """Return verified official ICAR KVK portal directory link without inventing coordinates."""
    return KvkDirectoryResponse(
        language=lang,
        message=_KVK_MESSAGES.get(lang, _KVK_MESSAGES["en"]),
    )
