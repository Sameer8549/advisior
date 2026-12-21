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


def _draw_crop_illustration(
    draw: ImageDraw.ImageDraw, box: tuple[int, int, int, int], crop_name: str, tone: str
) -> None:
    """Draw a botanical folk-print crop illustration (all 8 Advisior crops) inside box."""
    x0, y0, x1, y1 = box
    cx = (x0 + x1) // 2
    w, h = x1 - x0, y1 - y0
    ground_y = y1 - int(h * 0.16)
    cid = (tone or crop_name).lower().replace("crop-", "").strip()
    if "rice" in cid or "paddy" in cid or "rice" in crop_name.lower():
        cid = "rice"
    elif "maize" in cid or "corn" in crop_name.lower() or "maize" in crop_name.lower():
        cid = "maize"
    elif "ragi" in cid or "finger" in crop_name.lower() or "ragi" in crop_name.lower():
        cid = "ragi"
    elif "jowar" in cid or "sorghum" in crop_name.lower() or "jowar" in crop_name.lower():
        cid = "jowar"
    elif "cotton" in cid or "cotton" in crop_name.lower():
        cid = "cotton"
    elif "tur" in cid or "pigeon" in crop_name.lower() or "tur" in crop_name.lower():
        cid = "tur"
    elif "groundnut" in cid or "peanut" in crop_name.lower() or "groundnut" in crop_name.lower():
        cid = "groundnut"
    elif "sugarcane" in cid or "cane" in crop_name.lower():
        cid = "sugarcane"

    # Poster medallion frame with soil mound at bottom
    _shadow_rect(draw, box, fill="#FFFDF7", outline=INK, width=5, radius=24, offset=5)
    # Soft sun disc behind plant
    sr = int(min(w, h) * 0.24)
    draw.ellipse((cx - sr, y0 + 26, cx + sr, y0 + 26 + sr * 2), fill="#FFF2BE", outline=INK, width=3)
    # Soil base
    draw.rounded_rectangle(
        (x0 + 6, ground_y, x1 - 6, y1 - 6), radius=16, fill="#6F4A33", outline=INK, width=3
    )

    stem_top = y0 + int(h * 0.24)
    if cid == "rice":
        for dx, lean in ((-24, -18), (0, 6), (22, 22)):
            bx = cx + dx
            tx = bx + lean
            draw.line((bx, ground_y, tx, stem_top + 24), fill=PADDY, width=6)
            draw.line((tx, stem_top + 24, tx + 24, stem_top + 60), fill=MARIGOLD, width=7)
            for gy in range(0, 4):
                gx = tx + 6 + gy * 6
                gy_p = stem_top + 30 + gy * 10
                draw.ellipse((gx - 5, gy_p - 4, gx + 5, gy_p + 4), fill=MARIGOLD, outline=INK, width=2)
            draw.line((bx, ground_y - 30, bx - 28, ground_y - 82), fill=LIME, width=5)
    elif cid == "maize":
        draw.line((cx, ground_y, cx, stem_top + 10), fill=PADDY, width=10)
        # Tassel
        for dx in (-18, -8, 0, 8, 18):
            draw.line((cx, stem_top + 14, cx + dx, stem_top - 14), fill=MARIGOLD, width=4)
        # Broad leaves
        draw.polygon(
            [(cx, ground_y - 54), (cx - 56, ground_y - 84), (cx - 24, ground_y - 36)], fill=LIME, outline=INK
        )
        draw.polygon(
            [(cx, ground_y - 76), (cx + 58, ground_y - 108), (cx + 26, ground_y - 56)], fill=LIME, outline=INK
        )
        # Golden cob
        draw.ellipse((cx + 8, ground_y - 98, cx + 44, ground_y - 42), fill=MARIGOLD, outline=INK, width=3)
    elif cid == "ragi":
        draw.line((cx, ground_y, cx, stem_top + 30), fill=PADDY, width=9)
        for dx, dy in ((-28, -26), (-14, -42), (0, -48), (14, -42), (28, -26)):
            draw.line((cx, stem_top + 36, cx + dx, stem_top + 36 + dy), fill=EARTH, width=8)
            draw.ellipse(
                (cx + dx - 6, stem_top + 36 + dy - 6, cx + dx + 6, stem_top + 36 + dy + 6),
                fill=EARTH,
                outline=INK,
                width=2,
            )
        draw.line((cx, ground_y - 44, cx - 44, ground_y - 80), fill=LIME, width=6)
        draw.line((cx, ground_y - 52, cx + 46, ground_y - 86), fill=LIME, width=6)
    elif cid == "jowar":
        draw.line((cx, ground_y, cx, stem_top + 28), fill=PADDY, width=10)
        draw.polygon(
            [(cx, ground_y - 40), (cx - 52, ground_y - 74), (cx - 18, ground_y - 26)], fill=LIME, outline=INK
        )
        draw.polygon(
            [(cx, ground_y - 68), (cx + 52, ground_y - 100), (cx + 18, ground_y - 52)], fill=LIME, outline=INK
        )
        draw.ellipse(
            (cx - 24, stem_top - 10, cx + 24, stem_top + 54), fill=BOUGAINVILLEA, outline=INK, width=4
        )
        for gy in (stem_top + 8, stem_top + 22, stem_top + 36):
            for gx in (cx - 9, cx, cx + 9):
                draw.ellipse((gx - 4, gy - 4, gx + 4, gy + 4), fill=MARIGOLD)
    elif cid == "cotton":
        draw.line((cx, ground_y, cx, stem_top + 28), fill="#5A4231", width=8)
        draw.line((cx, ground_y - 52, cx - 42, ground_y - 92), fill="#5A4231", width=6)
        draw.line((cx, ground_y - 64, cx + 42, ground_y - 104), fill="#5A4231", width=6)
        for bx, by, r in (
            (cx, stem_top + 22, 22),
            (cx - 40, ground_y - 94, 19),
            (cx + 40, ground_y - 104, 19),
        ):
            draw.ellipse((bx - r, by - r, bx + r, by + r), fill=WHITE, outline=INK, width=4)
            draw.ellipse((bx - r // 2, by - r // 2, bx + r // 2, by + r // 2), fill=MIST)
        draw.ellipse((cx - 40, ground_y - 56, cx - 6, ground_y - 30), fill=PADDY, outline=INK, width=3)
        draw.ellipse((cx + 6, ground_y - 50, cx + 40, ground_y - 24), fill=LIME, outline=INK, width=3)
    elif cid == "tur":
        draw.line((cx, ground_y, cx, stem_top + 20), fill="#5A4231", width=8)
        draw.line((cx, ground_y - 48, cx - 40, stem_top + 48), fill=PADDY, width=5)
        draw.line((cx, ground_y - 60, cx + 40, stem_top + 42), fill=PADDY, width=5)
        for fx, fy in ((cx - 34, stem_top + 40), (cx, stem_top + 16), (cx + 34, stem_top + 36)):
            draw.ellipse((fx - 10, fy - 10, fx + 10, fy + 10), fill=MARIGOLD, outline=INK, width=3)
        for px, py in ((cx - 26, ground_y - 66), (cx + 22, ground_y - 54)):
            draw.rounded_rectangle(
                (px - 7, py - 18, px + 7, py + 18), radius=6, fill=LIME, outline=INK, width=3
            )
    elif cid == "groundnut":
        # Above-ground bush + yellow pegs + underground pods
        draw.line((cx, ground_y, cx - 28, ground_y - 64), fill=PADDY, width=6)
        draw.line((cx, ground_y, cx + 28, ground_y - 64), fill=PADDY, width=6)
        draw.line((cx, ground_y, cx, ground_y - 78), fill=PADDY, width=6)
        for lx, ly in ((-34, -74), (-14, -84), (14, -84), (34, -74), (0, -96)):
            draw.ellipse(
                (cx + lx - 14, ground_y + ly - 10, cx + lx + 14, ground_y + ly + 10),
                fill=LIME,
                outline=INK,
                width=3,
            )
        draw.ellipse((cx - 42, ground_y - 54, cx - 26, ground_y - 38), fill=MARIGOLD, outline=INK, width=2)
        draw.ellipse((cx + 26, ground_y - 50, cx + 42, ground_y - 34), fill=MARIGOLD, outline=INK, width=2)
        # Underground peanut pods
        for px in (-26, 22):
            draw.ellipse(
                (cx + px - 14, ground_y + 10, cx + px + 14, ground_y + 28), fill=EARTH, outline=INK, width=3
            )
    else:  # sugarcane
        for dx, col in ((-18, LIME), (0, PADDY), (18, LIME)):
            sx = cx + dx
            draw.line((sx, ground_y, sx, stem_top + 10), fill=col, width=10)
            for ny in range(stem_top + 28, ground_y - 8, 22):
                draw.line((sx - 7, ny, sx + 7, ny), fill=INK, width=3)
            draw.line((sx, stem_top + 16, sx + (28 if dx >= 0 else -28), stem_top - 8), fill=PADDY, width=5)


def _draw_crop_card_body(
    draw: ImageDraw.ImageDraw,
    w: int,
    rank: int,
    crop: Any,
    answers: dict[str, Any],
    *,
    outer_box: tuple[int, int, int, int],
    show_answers_strip: bool = True,
) -> None:
    x0, y0, x1, y1 = outer_box
    bg, fg, accent = CROP_PALETTES.get(crop.tone, (INDIGO, WHITE, LIME))
    _shadow_rect(draw, outer_box, fill=bg, width=7, radius=28, offset=10)

    # Top pills: Rank + Fit score (centered cleanly)
    draw.rounded_rectangle((x0 + 36, y0 + 34, x0 + 336, y0 + 88), radius=26, fill=INK)
    draw.text(
        (x0 + 186, y0 + 61),
        f"MATCH #{rank} · ADVISIOR",
        fill=LIME,
        font=_font(22, bold=True),
        anchor="mm",
    )
    draw.rounded_rectangle(
        (x1 - 228, y0 + 34, x1 - 36, y0 + 88), radius=26, fill=accent, outline=INK, width=4
    )
    draw.text(
        (x1 - 132, y0 + 61),
        f"{crop.score}/5 FIT",
        fill=INK,
        font=_font(28, bold=True),
        anchor="mm",
    )

    # Botanical crop illustration on the right side (just like the web app hero!)
    ill_w = 248
    ill_box = (x1 - 36 - ill_w, y0 + 114, x1 - 36, y0 + 356)
    _draw_crop_illustration(draw, ill_box, str(crop.name), str(crop.tone))

    # Left-side crop name, fit label, and 5-segment Furrow Fit meter
    draw.text((x0 + 36, y0 + 126), f"#{rank} {crop.name}", fill=fg, font=_font(68, bold=True))
    draw.text((x0 + 40, y0 + 216), str(crop.fit), fill=fg, font=_font(34, bold=True))
    seg_w = 96
    seg_gap = 10
    for i in range(5):
        sx = x0 + 36 + i * (seg_w + seg_gap)
        sfill = LIME if i < crop.score else WHITE
        draw.rounded_rectangle(
            (sx, y0 + 286, sx + seg_w, y0 + 318), radius=12, fill=sfill, outline=INK, width=3
        )
    draw.text((x0 + 40, y0 + 328), "FURROW FIT SCORE", fill=fg, font=_font(18, bold=True))

    # 3 Stat tiles (Water, Duration, Risk)
    stats = [("WATER", str(crop.water)), ("DURATION", str(crop.duration)), ("RISK", str(crop.risk))]
    inner_w = (x1 - x0) - 72
    tgap = 20
    tw = (inner_w - 2 * tgap) // 3
    ty = y0 + 382
    for i, (k, v) in enumerate(stats):
        tx = x0 + 36 + i * (tw + tgap)
        _shadow_rect(draw, (tx, ty, tx + tw, ty + 122), fill=WHITE, width=4, radius=18, offset=5)
        draw.text((tx + 20, ty + 18), k, fill=INK_MUTED, font=_font(20, bold=True))
        draw.text((tx + 20, ty + 58), v[:14], fill=INK, font=_font(30, bold=True))

    if show_answers_strip:
        soil = str(answers.get("soil") or "").title()
        season = str(answers.get("season") or "").title()
        rain = str(answers.get("rain") or "").title()
        water = str(answers.get("water") or "").title()
        summary = f"{soil}  ·  {season}  ·  {rain} Rain  ·  {water}"
        sy = ty + 150
        draw.rounded_rectangle((x0 + 36, sy, x1 - 36, sy + 56), radius=16, fill=WHITE, outline=INK, width=3)
        draw.text((x0 + 60, sy + 13), summary, fill=INK, font=_font(24, bold=True))


def render_crop_result_card_png(
    recommendations: list[Any],
    answers: dict[str, Any],
) -> bytes:
    """Render high-DPI folk-print Top-3 crop recommendation card PNG with botanical illustration."""
    top = recommendations[0]
    w, h = 1080, 1140
    img = Image.new("RGB", (w, h), MIST)
    draw = ImageDraw.Draw(img)

    _draw_crop_card_body(
        draw,
        w,
        1,
        top,
        answers,
        outer_box=(44, 44, w - 52, 690),
        show_answers_strip=True,
    )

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
    """Render ONE dynamic folk-print PNG card with botanical illustration (#1, #2, or #3)."""
    _, fg, _ = CROP_PALETTES.get(crop.tone, (INDIGO, WHITE, LIME))
    w, h = 960, 720
    img = Image.new("RGB", (w, h), MIST)
    draw = ImageDraw.Draw(img)
    _draw_crop_card_body(
        draw,
        w,
        rank,
        crop,
        answers,
        outer_box=(32, 32, w - 40, h - 40),
        show_answers_strip=True,
    )
    draw.text(
        (68, h - 78),
        "Guidance only · Kisan Call Centre: 1800-180-1551",
        fill=fg,
        font=_font(20, bold=True),
    )
    return _to_png(img)
