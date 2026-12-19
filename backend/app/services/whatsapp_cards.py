"""Folk-print PNG card generator for visual WhatsApp messages (Twilio & Meta).

Design note: Pillow on Windows builds without libraqm/HarfBuzz Indic shaping, so cards
use crisp vector-style folk-print illustrations, bold English/ASCII labels, and numbered
badges (zero broken glyphs), while the WhatsApp message caption carries the farmer's
exact localized Unicode text (kn/hi/te/ta/en) shaped natively by WhatsApp.
"""

from __future__ import annotations

import io
from functools import lru_cache
from pathlib import Path
from typing import Any

from PIL import Image, ImageDraw, ImageFont

# Advisior folk-print palette (mirrors frontend/src/index.css)
INK = "#1B1230"
INK_MUTED = "#554B63"
MIST = "#F6F4FF"
WHITE = "#FFFFFF"
MARIGOLD = "#FFB000"
BOUGAINVILLEA = "#C21555"
INDIGO = "#3A2FD8"
CYAN = "#19C7D9"
PADDY = "#0B7A43"
LIME = "#B8F04A"
EARTH = "#C9773A"

SOIL_COLORS = {
    "black": ("#2B2622", "#1A1613", "#8C7E70", "#E8E1D6"),
    "red": ("#A4442B", "#7D301D", "#D47452", "#FCEAD8"),
    "alluvial": ("#B79A6B", "#8C7148", "#19C7D9", "#DDF4F8"),
    "sandy": ("#D9C08A", "#C4A56A", "#FFB000", "#FFF4CF"),
    "laterite": ("#8E4A32", "#63301F", "#C9773A", "#F6E0D6"),
    "clay": ("#6F5B4A", "#4A3B2F", "#9B8776", "#EDE7E1"),
}

CROP_PALETTES = {
    "crop-jowar": (BOUGAINVILLEA, WHITE, LIME),
    "crop-cotton": (CYAN, INK, MARIGOLD),
    "crop-rice": (PADDY, WHITE, LIME),
    "crop-maize": (LIME, INK, BOUGAINVILLEA),
    "crop-ragi": ("#A4442B", WHITE, MARIGOLD),
    "crop-tur": (MARIGOLD, INK, INK),
    "crop-groundnut": (EARTH, INK, WHITE),
    "crop-sugarcane": (INDIGO, WHITE, LIME),
}

OPTION_LABELS: dict[str, list[tuple[str, str, str]]] = {
    "soil": [
        ("black", "Black Soil", "Cracked · Moisture rich"),
        ("red", "Red Soil", "Loamy · Well drained"),
        ("alluvial", "Alluvial Soil", "River silt · Fertile"),
        ("sandy", "Sandy Soil", "Light · Fast draining"),
        ("laterite", "Laterite Soil", "Pebbly · Iron rich"),
        ("clay", "Clay Soil", "Dense · Holds water"),
    ],
    "season": [
        ("kharif", "Kharif", "Monsoon · Jun–Oct"),
        ("rabi", "Rabi", "Winter · Nov–Mar"),
        ("zaid", "Zaid", "Summer · Mar–Jun"),
    ],
    "rain": [
        ("low", "Low Rain", "Under 400 mm"),
        ("medium", "Medium Rain", "400 – 800 mm"),
        ("high", "High Rain", "Over 800 mm"),
    ],
    "water": [
        ("rainfed", "Rainfed", "Rain only"),
        ("borewell", "Borewell", "Ground water"),
        ("canal", "Canal", "Canal supply"),
        ("tank", "Tank / Pond", "Stored water"),
        ("drip", "Drip", "Targeted lines"),
    ],
}

_FONT_BOLD_CANDIDATES = (
    r"C:\Windows\Fonts\segoeuib.ttf",
    r"C:\Windows\Fonts\arialbd.ttf",
    "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf",
)
_FONT_REG_CANDIDATES = (
    r"C:\Windows\Fonts\segoeui.ttf",
    r"C:\Windows\Fonts\arial.ttf",
    "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf",
)


@lru_cache(maxsize=32)
def _font(size: int, bold: bool = False) -> ImageFont.FreeTypeFont | ImageFont.ImageFont:
    candidates = _FONT_BOLD_CANDIDATES if bold else _FONT_REG_CANDIDATES
    for path in candidates:
        if Path(path).is_file():
            try:
                return ImageFont.truetype(path, size)
            except OSError:
                continue
    return ImageFont.load_default()


def _shadow_rect(
    draw: ImageDraw.ImageDraw,
    box: tuple[int, int, int, int],
    *,
    fill: str,
    outline: str = INK,
    width: int = 5,
    radius: int = 22,
    offset: int = 8,
) -> None:
    x0, y0, x1, y1 = box
    draw.rounded_rectangle(
        (x0 + offset, y0 + offset, x1 + offset, y1 + offset),
        radius=radius,
        fill=INK,
    )
    draw.rounded_rectangle(box, radius=radius, fill=fill, outline=outline, width=width)


def _to_png(img: Image.Image) -> bytes:
    buf = io.BytesIO()
    img.save(buf, format="PNG", optimize=True)
    return buf.getvalue()


def _draw_header(draw: ImageDraw.ImageDraw, width: int, title: str, subtitle: str, badge: str) -> None:
    draw.rounded_rectangle((44, 36, 404, 88), radius=26, fill=INK)
    draw.text((70, 49), badge, fill=LIME, font=_font(24, bold=True))
    draw.text((44, 108), title, fill=INK, font=_font(52, bold=True))
    draw.text((44, 174), subtitle, fill=INK_MUTED, font=_font(26, bold=False))
    draw.line((44, 218, width - 44, 218), fill=INK, width=4)


def _draw_soil_swatch(draw: ImageDraw.ImageDraw, box: tuple[int, int, int, int], key: str) -> None:
    x0, y0, x1, y1 = box
    top, deep, accent, sky = SOIL_COLORS.get(key, SOIL_COLORS["black"])
    draw.rounded_rectangle(box, radius=16, fill=sky, outline=INK, width=3)
    mid_y = y0 + int((y1 - y0) * 0.44)
    low_y = y0 + int((y1 - y0) * 0.72)
    draw.rectangle((x0 + 3, mid_y, x1 - 3, y1 - 3), fill=top)
    draw.rectangle((x0 + 3, low_y, x1 - 3, y1 - 12), fill=deep)
    w = x1 - x0
    if key == "black":
        for frac in (0.28, 0.56, 0.80):
            cx = x0 + int(w * frac)
            draw.line((cx, mid_y + 4, cx - 10, low_y, cx + 6, y1 - 14), fill=accent, width=4)
    elif key in {"red", "laterite"}:
        for fx, fy, r in ((0.24, 0.62, 9), (0.52, 0.78, 11), (0.76, 0.58, 8), (0.38, 0.86, 7)):
            px, py = x0 + int(w * fx), y0 + int((y1 - y0) * fy)
            draw.ellipse((px - r, py - r + 2, px + r, py + r - 2), fill=accent, outline=INK, width=2)
    elif key == "alluvial":
        draw.rectangle((x0 + 3, mid_y - 24, x1 - 3, mid_y), fill=accent)
        draw.line((x0 + 20, mid_y - 12, x1 - 20, mid_y - 12), fill=WHITE, width=4)
    elif key == "sandy":
        draw.ellipse((x1 - 56, y0 + 16, x1 - 18, y0 + 54), fill=accent, outline=INK, width=3)
        for fx, fy in ((0.2, 0.65), (0.38, 0.82), (0.6, 0.62), (0.78, 0.78), (0.85, 0.60)):
            px, py = x0 + int(w * fx), y0 + int((y1 - y0) * fy)
            draw.ellipse((px - 3, py - 3, px + 3, py + 3), fill="#7D6234")
    else:  # clay
        for yy in (mid_y + 18, low_y + 12):
            draw.line((x0 + 18, yy, x1 - 18, yy), fill=accent, width=4)
    # Little sprout accent on soil top
    sx = (x0 + x1) // 2
    draw.line((sx, mid_y, sx, mid_y - 26), fill=INK, width=4)
    draw.ellipse((sx - 22, mid_y - 34, sx - 2, mid_y - 16), fill=LIME, outline=INK, width=2)
    draw.ellipse((sx + 2, mid_y - 34, sx + 22, mid_y - 16), fill=PADDY, outline=INK, width=2)


def _draw_season_swatch(draw: ImageDraw.ImageDraw, box: tuple[int, int, int, int], key: str) -> None:
    x0, y0, x1, y1 = box
    cx, cy = (x0 + x1) // 2, (y0 + y1) // 2
    sky = {"kharif": "#DCEEF9", "rabi": "#F0E7FF", "zaid": "#FFF2CC"}.get(key, MIST)
    draw.rounded_rectangle(box, radius=16, fill=sky, outline=INK, width=3)
    if key == "kharif":
        draw.ellipse((cx - 58, y0 + 28, cx + 8, y0 + 84), fill=WHITE, outline=INK, width=3)
        draw.ellipse((cx - 24, y0 + 18, cx + 52, y0 + 82), fill=WHITE, outline=INK, width=3)
        for dx in (-30, 0, 30):
            draw.line((cx + dx, y0 + 96, cx + dx - 10, y0 + 124), fill=INDIGO, width=6)
        draw.rectangle((x0 + 3, y1 - 26, x1 - 3, y1 - 3), fill=PADDY)
    elif key == "rabi":
        draw.ellipse((cx - 40, cy - 32, cx + 40, cy + 48), fill=MARIGOLD, outline=INK, width=4)
        draw.rectangle((x0 + 3, cy + 20, x1 - 3, y1 - 3), fill=PADDY)
        draw.rectangle((x0 + 3, cy + 44, x1 - 3, y1 - 3), fill=LIME)
    else:
        draw.ellipse((cx - 32, cy - 42, cx + 32, cy + 22), fill=MARIGOLD, outline=INK, width=4)
        for dx, dy in ((0, -56), (0, 36), (-46, -10), (46, -10)):
            draw.line((cx + dx * 0.72, cy - 10 + dy * 0.72, cx + dx, cy - 10 + dy), fill=INK, width=5)
        draw.rectangle((x0 + 3, y1 - 30, x1 - 3, y1 - 3), fill=EARTH)


def _draw_rain_swatch(draw: ImageDraw.ImageDraw, box: tuple[int, int, int, int], key: str) -> None:
    x0, y0, x1, y1 = box
    cx = (x0 + x1) // 2
    sky = {"low": "#F5F3FA", "medium": "#E2F2FB", "high": "#CDE9F7"}.get(key, MIST)
    draw.rounded_rectangle(box, radius=16, fill=sky, outline=INK, width=3)
    cfill = INDIGO if key == "high" else WHITE
    draw.ellipse((cx - 56, y0 + 26, cx + 8, y0 + 80), fill=cfill, outline=INK, width=3)
    draw.ellipse((cx - 18, y0 + 18, cx + 56, y0 + 78), fill=cfill, outline=INK, width=3)
    drops = {"low": [0], "medium": [-26, 26], "high": [-44, 0, 44]}.get(key, [0])
    dfill = CYAN if key == "high" else INDIGO
    for dx in drops:
        px, py = cx + dx, y0 + 96
        draw.polygon([(px, py), (px - 14, py + 28), (px + 14, py + 28)], fill=dfill, outline=INK)
        draw.ellipse((px - 14, py + 18, px + 14, py + 44), fill=dfill, outline=INK, width=3)


def _draw_water_swatch(draw: ImageDraw.ImageDraw, box: tuple[int, int, int, int], key: str) -> None:
    x0, y0, x1, y1 = box
    cx, cy = (x0 + x1) // 2, (y0 + y1) // 2
    draw.rounded_rectangle(box, radius=16, fill="#E8F6FB", outline=INK, width=3)
    if key == "rainfed":
        _draw_rain_swatch(draw, box, "medium")
    elif key == "borewell":
        draw.rectangle((cx - 14, y0 + 44, cx + 14, y1 - 24), fill=INK)
        draw.rounded_rectangle(
            (cx - 32, y0 + 28, cx + 48, y0 + 50), radius=8, fill=INDIGO, outline=INK, width=3
        )
        draw.ellipse((cx + 34, y0 + 62, cx + 58, y0 + 92), fill=CYAN, outline=INK, width=3)
        draw.rectangle((x0 + 3, y1 - 26, x1 - 3, y1 - 3), fill="#A4442B")
    elif key == "canal":
        draw.rectangle((x0 + 3, cy - 6, x1 - 3, y1 - 3), fill=PADDY)
        draw.polygon(
            [(cx - 30, cy - 16), (cx + 30, cy - 16), (cx + 76, y1 - 3), (cx - 76, y1 - 3)],
            fill=CYAN,
            outline=INK,
        )
        draw.line((cx - 16, cy + 16, cx + 16, cy + 16), fill=WHITE, width=4)
        draw.line((cx - 32, cy + 40, cx + 32, cy + 40), fill=WHITE, width=4)
    elif key == "tank":
        draw.ellipse((x0 + 22, cy - 18, x1 - 22, y1 - 22), fill=CYAN, outline=INK, width=4)
        draw.line((cx - 34, cy + 10, cx + 34, cy + 10), fill=WHITE, width=4)
        draw.line((x0 + 26, y1 - 16, x1 - 26, y1 - 16), fill="#6F5B4A", width=8)
    else:  # drip
        draw.rounded_rectangle((x0 + 22, y0 + 32, x1 - 22, y0 + 48), radius=8, fill=INK)
        for dx in (-48, 0, 48):
            draw.ellipse((cx + dx - 10, y0 + 60, cx + dx + 10, y0 + 88), fill=CYAN, outline=INK, width=3)
        draw.rectangle((x0 + 3, y1 - 30, x1 - 3, y1 - 3), fill="#6F5B4A")
        draw.line((cx - 24, y1 - 30, cx - 24, y1 - 46), fill=LIME, width=6)
        draw.line((cx + 24, y1 - 30, cx + 24, y1 - 46), fill=LIME, width=6)


def render_welcome_card_png() -> bytes:
    """Render branded Advisior welcome/menu card for WhatsApp."""
    w, h = 1080, 760
    img = Image.new("RGB", (w, h), MIST)
    draw = ImageDraw.Draw(img)
    _draw_header(
        draw,
        w,
        "Crop Advisor",
        "Private, science-backed guidance inside WhatsApp",
        "ADVISIOR · WHATSAPP",
    )
    items = [
        ("1", "Find My Crop", "Illustrated Soil · Season · Rain · Water", LIME),
        ("2", "Ask a Question", "Weather, schemes & crop advice with sources", CYAN),
        ("3", "Change Language", "English · Kannada · Hindi · Telugu · Tamil", MARIGOLD),
    ]
    y = 264
    for num, title, desc, color in items:
        _shadow_rect(draw, (48, y, w - 56, y + 122), fill=WHITE, radius=20, offset=6)
        draw.rounded_rectangle((72, y + 24, 146, y + 98), radius=16, fill=color, outline=INK, width=4)
        draw.text((97, y + 36), num, fill=INK, font=_font(40, bold=True))
        draw.text((174, y + 22), title, fill=INK, font=_font(36, bold=True))
        draw.text((174, y + 68), desc, fill=INK_MUTED, font=_font(24))
        y += 150

    draw.text(
        (48, h - 52),
        "Tip: Send a voice note or Current Location anytime · Reply STOP to opt out",
        fill=INK_MUTED,
        font=_font(22, bold=True),
    )
    return _to_png(img)


def render_language_card_png() -> bytes:
    """Render crisp 5-language selector card for WhatsApp."""
    w, h = 1080, 780
    img = Image.new("RGB", (w, h), MIST)
    draw = ImageDraw.Draw(img)
    _draw_header(
        draw,
        w,
        "Choose Your Language",
        "Reply with a number 1 to 5",
        "ADVISIOR · 5 LANGUAGES",
    )
    langs = [
        ("1", "English", "EN", LIME),
        ("2", "Kannada", "KN", CYAN),
        ("3", "Hindi", "HI", MARIGOLD),
        ("4", "Telugu", "TE", "#F8C8DC"),
        ("5", "Tamil", "TA", "#D5E8D4"),
    ]
    y = 258
    for num, label, code, bg in langs:
        _shadow_rect(draw, (48, y, w - 56, y + 84), fill=WHITE, radius=18, offset=5)
        draw.rounded_rectangle((68, y + 14, 128, y + 70), radius=12, fill=bg, outline=INK, width=3)
        draw.text((87, y + 21), num, fill=INK, font=_font(32, bold=True))
        draw.text((156, y + 22), label, fill=INK, font=_font(34, bold=True))
        draw.rounded_rectangle((w - 168, y + 18, w - 82, y + 66), radius=12, fill=INK)
        draw.text((w - 144, y + 26), code, fill=LIME, font=_font(24, bold=True))
        y += 98
    return _to_png(img)


def render_option_sheet_png(slot: str) -> bytes:
    """Render illustrated visual option picker PNG for soil, season, rain, or water."""
    entries = OPTION_LABELS[slot]
    cols = 3 if len(entries) != 5 else 3
    rows = (len(entries) + cols - 1) // cols
    titles = {
        "soil": ("1/4  Soil Type", "Reply 1–6 or send a voice note"),
        "season": ("2/4  Season", "Reply 1–3 or send a voice note"),
        "rain": ("3/4  Rainfall", "Reply 1–3 or send a voice note"),
        "water": ("4/4  Water Source", "Reply 1–5 or send a voice note"),
    }
    heading, sub = titles[slot]
    w = 1080
    card_w, card_h, gap_x, gap_y = 312, 266, 28, 28
    h = 262 + rows * (card_h + gap_y) + 46
    img = Image.new("RGB", (w, h), MIST)
    draw = ImageDraw.Draw(img)
    _draw_header(draw, w, heading, sub, "ADVISIOR · CROP FINDER")

    start_x = (w - (cols * card_w + (cols - 1) * gap_x)) // 2
    start_y = 250
    for idx, (key, title, desc) in enumerate(entries):
        r, c = divmod(idx, cols)
        x0 = start_x + c * (card_w + gap_x)
        y0 = start_y + r * (card_h + gap_y)
        _shadow_rect(draw, (x0, y0, x0 + card_w, y0 + card_h), fill=WHITE, radius=20, offset=6)
        swatch_box = (x0 + 14, y0 + 14, x0 + card_w - 14, y0 + 168)
        if slot == "soil":
            _draw_soil_swatch(draw, swatch_box, key)
        elif slot == "season":
            _draw_season_swatch(draw, swatch_box, key)
        elif slot == "rain":
            _draw_rain_swatch(draw, swatch_box, key)
        else:
            _draw_water_swatch(draw, swatch_box, key)

        # Big numbered badge
        draw.rounded_rectangle(
            (x0 + 24, y0 + 24, x0 + 74, y0 + 74), radius=14, fill=LIME, outline=INK, width=4
        )
        draw.text((x0 + 39, y0 + 29), str(idx + 1), fill=INK, font=_font(32, bold=True))

        draw.text((x0 + 18, y0 + 180), title, fill=INK, font=_font(28, bold=True))
        draw.text((x0 + 18, y0 + 218), desc, fill=INK_MUTED, font=_font(20))

    return _to_png(img)


def render_crop_result_card_png(
    recommendations: list[Any],
    answers: dict[str, Any],
) -> bytes:
    """Render high-DPI folk-print Top-3 crop recommendation card PNG."""
    top = recommendations[0]
    bg, fg, accent = CROP_PALETTES.get(top.tone, (INDIGO, WHITE, LIME))
    w, h = 1080, 1140
    img = Image.new("RGB", (w, h), MIST)
    draw = ImageDraw.Draw(img)

    # Outer folk-print hero poster
    _shadow_rect(draw, (44, 44, w - 52, 690), fill=bg, width=8, radius=30, offset=10)

    # Brand pill + Fit badge
    draw.rounded_rectangle((84, 82, 420, 138), radius=28, fill=INK)
    draw.text((112, 96), "ADVISIOR · TOP MATCH", fill=LIME, font=_font(24, bold=True))
    draw.rounded_rectangle((w - 316, 82, w - 92, 138), radius=28, fill=accent, outline=INK, width=4)
    draw.text((w - 278, 94), f"{top.score}/5 FIT", fill=INK, font=_font(28, bold=True))

    # Hero crop name
    draw.text((84, 178), f"#1  {top.name}", fill=fg, font=_font(82, bold=True))
    draw.text((88, 286), str(top.fit), fill=fg, font=_font(36, bold=True))

    # 5-segment Furrow Fit strip
    seg_w, seg_gap = 166, 14
    for i in range(5):
        sx = 84 + i * (seg_w + seg_gap)
        sfill = LIME if i < top.score else WHITE
        draw.rounded_rectangle((sx, 356, sx + seg_w, 386), radius=12, fill=sfill, outline=INK, width=3)

    # 3 Stat tiles (Water, Duration, Risk)
    stats = [("WATER", str(top.water)), ("DURATION", str(top.duration)), ("RISK", str(top.risk))]
    tw, tgap = 282, 22
    for i, (k, v) in enumerate(stats):
        tx = 84 + i * (tw + tgap)
        _shadow_rect(draw, (tx, 426, tx + tw, 558), fill=WHITE, width=4, radius=18, offset=5)
        draw.text((tx + 22, 446), k, fill=INK_MUTED, font=_font(22, bold=True))
        draw.text((tx + 22, 488), v[:16], fill=INK, font=_font(32, bold=True))

    # Answers strip inside poster
    soil = str(answers.get("soil") or "").title()
    season = str(answers.get("season") or "").title()
    rain = str(answers.get("rain") or "").title()
    water = str(answers.get("water") or "").title()
    summary = f"{soil}  ·  {season}  ·  {rain} Rain  ·  {water}"
    draw.rounded_rectangle((84, 594, w - 92, 650), radius=16, fill=WHITE, outline=INK, width=3)
    draw.text((108, 607), summary, fill=INK, font=_font(26, bold=True))

    # Top 3 comparison list below poster
    draw.text((48, 728), "Your Top 3 Matches", fill=INK, font=_font(34, bold=True))
    y = 782
    for idx, crop in enumerate(recommendations[:3], start=1):
        cbg, cfg, _ = CROP_PALETTES.get(crop.tone, (INDIGO, WHITE, LIME))
        _shadow_rect(draw, (48, y, w - 56, y + 86), fill=WHITE, width=4, radius=18, offset=5)
        draw.rounded_rectangle((68, y + 14, 128, y + 72), radius=14, fill=cbg, outline=INK, width=3)
        draw.text((88, y + 22), str(idx), fill=cfg, font=_font(30, bold=True))
        draw.text((152, y + 22), f"{crop.name}", fill=INK, font=_font(32, bold=True))
        draw.text(
            (480, y + 28),
            f"{crop.water} · {crop.duration} · {crop.risk}",
            fill=INK_MUTED,
            font=_font(22),
        )
        draw.rounded_rectangle((w - 208, y + 18, w - 82, y + 68), radius=14, fill=LIME, outline=INK, width=3)
        draw.text((w - 178, y + 26), f"{crop.score}/5", fill=INK, font=_font(24, bold=True))
        y += 102

    draw.text(
        (48, h - 46),
        "Guidance only · Not a guarantee · Kisan Call Centre: 1800-180-1551",
        fill=INK_MUTED,
        font=_font(22, bold=True),
    )
    return _to_png(img)


def render_single_menu_card_png(index: int, title: str, subtitle: str, accent: str = LIME) -> bytes:
    """Render one compact folk-print menu option card PNG."""
    w, h = 760, 280
    img = Image.new("RGB", (w, h), MIST)
    draw = ImageDraw.Draw(img)
    _shadow_rect(draw, (26, 26, w - 34, h - 34), fill=WHITE, width=6, radius=24, offset=8)
    draw.rounded_rectangle((56, 62, 168, 212), radius=20, fill=accent, outline=INK, width=5)
    draw.text((92, 92), str(index), fill=INK, font=_font(72, bold=True))
    draw.text((202, 74), title, fill=INK, font=_font(46, bold=True))
    draw.text((202, 144), subtitle, fill=INK_MUTED, font=_font(26))
    draw.rounded_rectangle((202, 188, 396, 224), radius=12, fill=INK)
    draw.text((222, 194), f"REPLY  {index}", fill=LIME, font=_font(20, bold=True))
    return _to_png(img)


def render_single_language_card_png(index: int, label: str, code: str, accent: str = LIME) -> bytes:
    """Render one compact folk-print language choice card PNG."""
    w, h = 760, 240
    img = Image.new("RGB", (w, h), MIST)
    draw = ImageDraw.Draw(img)
    _shadow_rect(draw, (26, 26, w - 34, h - 34), fill=WHITE, width=6, radius=24, offset=8)
    draw.rounded_rectangle((56, 56, 156, 176), radius=18, fill=accent, outline=INK, width=4)
    draw.text((88, 76), str(index), fill=INK, font=_font(60, bold=True))
    draw.text((190, 68), label, fill=INK, font=_font(54, bold=True))
    draw.rounded_rectangle((w - 188, 76, w - 70, 154), radius=18, fill=INK)
    draw.text((w - 154, 92), code, fill=LIME, font=_font(38, bold=True))
    return _to_png(img)


def render_single_option_card_png(slot: str, key: str, index: int) -> bytes:
    """Render ONE large illustrated folk-print PNG card for a single Q1-Q4 option."""
    meta_map = {k: (title, desc) for k, title, desc in OPTION_LABELS[slot]}
    title, desc = meta_map.get(key, (key.title(), ""))
    w, h = 760, 560
    img = Image.new("RGB", (w, h), MIST)
    draw = ImageDraw.Draw(img)
    _shadow_rect(draw, (28, 28, w - 36, h - 36), fill=WHITE, width=6, radius=28, offset=8)

    swatch_box = (56, 56, w - 64, 366)
    if slot == "soil":
        _draw_soil_swatch(draw, swatch_box, key)
    elif slot == "season":
        _draw_season_swatch(draw, swatch_box, key)
    elif slot == "rain":
        _draw_rain_swatch(draw, swatch_box, key)
    else:
        _draw_water_swatch(draw, swatch_box, key)

    # Big bold numbered badge on artwork corner
    draw.rounded_rectangle((74, 74, 156, 156), radius=20, fill=LIME, outline=INK, width=5)
    draw.text((99, 80), str(index), fill=INK, font=_font(52, bold=True))

    # Reply chip
    draw.rounded_rectangle((w - 238, 412, w - 64, 472), radius=16, fill=INK)
    draw.text((w - 210, 426), f"REPLY  {index}", fill=LIME, font=_font(26, bold=True))

    # Title + description
    draw.text((60, 396), title, fill=INK, font=_font(48, bold=True))
    draw.text((62, 460), desc, fill=INK_MUTED, font=_font(28))
    return _to_png(img)


def render_single_crop_card_png(rank: int, crop: Any, answers: dict[str, Any]) -> bytes:
    """Render ONE dynamic folk-print PNG card for a single recommended crop (#1, #2, or #3)."""
    bg, fg, accent = CROP_PALETTES.get(crop.tone, (INDIGO, WHITE, LIME))
    w, h = 920, 720
    img = Image.new("RGB", (w, h), MIST)
    draw = ImageDraw.Draw(img)
    _shadow_rect(draw, (32, 32, w - 40, h - 40), fill=bg, width=7, radius=28, offset=10)

    # Rank + Fit pills
    draw.rounded_rectangle((68, 66, 338, 120), radius=26, fill=INK)
    draw.text((96, 78), f"MATCH #{rank} · ADVISIOR", fill=LIME, font=_font(22, bold=True))
    draw.rounded_rectangle((w - 270, 66, w - 76, 120), radius=26, fill=accent, outline=INK, width=4)
    draw.text((w - 234, 77), f"{crop.score}/5 FIT", fill=INK, font=_font(28, bold=True))

    # Crop name & fit label
    draw.text((68, 156), f"#{rank}  {crop.name}", fill=fg, font=_font(74, bold=True))
    draw.text((72, 254), str(crop.fit), fill=fg, font=_font(34, bold=True))

    # 5-segment Furrow Fit meter
    seg_w, seg_gap = 140, 12
    for i in range(5):
        sx = 68 + i * (seg_w + seg_gap)
        sfill = LIME if i < crop.score else WHITE
        draw.rounded_rectangle((sx, 318, sx + seg_w, 346), radius=12, fill=sfill, outline=INK, width=3)

    # 3 Stat tiles
    stats = [("WATER", str(crop.water)), ("DURATION", str(crop.duration)), ("RISK", str(crop.risk))]
    tw, tgap = 240, 20
    for i, (k, v) in enumerate(stats):
        tx = 68 + i * (tw + tgap)
        _shadow_rect(draw, (tx, 386, tx + tw, 514), fill=WHITE, width=4, radius=18, offset=5)
        draw.text((tx + 20, 404), k, fill=INK_MUTED, font=_font(20, bold=True))
        draw.text((tx + 20, 446), v[:14], fill=INK, font=_font(30, bold=True))

    soil = str(answers.get("soil") or "").title()
    season = str(answers.get("season") or "").title()
    rain = str(answers.get("rain") or "").title()
    water = str(answers.get("water") or "").title()
    summary = f"{soil}  ·  {season}  ·  {rain} Rain  ·  {water}"
    draw.rounded_rectangle((68, 556, w - 76, 612), radius=16, fill=WHITE, outline=INK, width=3)
    draw.text((92, 570), summary, fill=INK, font=_font(24, bold=True))
    draw.text(
        (68, 632),
        "Guidance only · Kisan Call Centre: 1800-180-1551",
        fill=fg,
        font=_font(20, bold=True),
    )
    return _to_png(img)
