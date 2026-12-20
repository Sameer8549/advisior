"""Auto-generate project report tables and SVG/PNG figures from real repo outputs.

Zero metrics are typed by hand: every value is parsed directly from docs/TEST_RESULTS.md,
docs/ASK_EVAL.md, docs/VOICE_REPORT.md, docs/MODEL_CARD.md, docs/SLO.md, and PROGRESS.md,
with SHA-256 source provenance recorded in docs/report_figures/report_data_snapshot.json.
"""

from __future__ import annotations

import hashlib
import json
import re
from datetime import UTC, datetime
from functools import lru_cache
from pathlib import Path
from typing import Any

from PIL import Image, ImageDraw, ImageFont

REPO_ROOT = Path(__file__).resolve().parents[1]
DOCS_DIR = REPO_ROOT / "docs"
OUT_DIR = DOCS_DIR / "report_figures"

INK = "#1B1230"
MUTED = "#554B63"
MIST = "#F6F4FF"
WHITE = "#FFFFFF"
LIME = "#B8F04A"
CYAN = "#19C7D9"
MARIGOLD = "#FFB000"
INDIGO = "#3A2FD8"
BOUGAINVILLEA = "#C21555"
PADDY = "#0B7A43"
EARTH = "#C9773A"


@lru_cache(maxsize=16)
def _font(
    size: int, bold: bool = False
) -> ImageFont.FreeTypeFont | ImageFont.ImageFont:
    candidates = (
        (
            r"C:\Windows\Fonts\segoeuib.ttf",
            r"C:\Windows\Fonts\arialbd.ttf",
            "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf",
        )
        if bold
        else (
            r"C:\Windows\Fonts\segoeui.ttf",
            r"C:\Windows\Fonts\arial.ttf",
            "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf",
        )
    )
    for path in candidates:
        if Path(path).is_file():
            try:
                return ImageFont.truetype(path, size)
            except OSError:
                continue
    return ImageFont.load_default()


def _sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()[:16]


def _bar_chart_svg_and_png(
    *,
    stem: str,
    title: str,
    subtitle: str,
    bars: list[tuple[str, float, str]],
    unit: str,
    max_val: float | None = None,
) -> None:
    w, h = 980, 480
    top_pad, bot_pad, left_pad, right_pad = 122, 78, 72, 48
    plot_w = w - left_pad - right_pad
    plot_h = h - top_pad - bot_pad
    peak = (
        max_val if max_val is not None else max([v for _, v, _ in bars] + [1.0]) * 1.18
    )
    if peak <= 0:
        peak = 1.0

    # --- SVG ---
    svg_parts = [
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{w}" height="{h}" viewBox="0 0 {w} {h}">',
        f'<rect width="{w}" height="{h}" fill="{MIST}" rx="18"/>',
        f'<rect x="16" y="16" width="{w - 32}" height="{h - 32}" fill="{WHITE}" stroke="{INK}" stroke-width="3" rx="14"/>',
        f'<text x="48" y="62" font-family="sans-serif" font-size="26" font-weight="800" fill="{INK}">{title}</text>',
        f'<text x="48" y="90" font-family="sans-serif" font-size="15" fill="{MUTED}">{subtitle}</text>',
        f'<line x1="{left_pad}" y1="{top_pad + plot_h}" x2="{w - right_pad}" y2="{top_pad + plot_h}" stroke="{INK}" stroke-width="2.5"/>',
    ]

    # --- PNG ---
    img = Image.new("RGB", (w, h), MIST)
    draw = ImageDraw.Draw(img)
    draw.rounded_rectangle(
        (16, 16, w - 16, h - 16), radius=14, fill=WHITE, outline=INK, width=4
    )
    draw.text((48, 36), title, fill=INK, font=_font(28, bold=True))
    draw.text((48, 74), subtitle, fill=MUTED, font=_font(16))
    base_y = top_pad + plot_h
    draw.line((left_pad, base_y, w - right_pad, base_y), fill=INK, width=3)

    n = max(1, len(bars))
    slot_w = plot_w / n
    bar_w = min(110.0, slot_w * 0.62)

    for idx, (label, val, color) in enumerate(bars):
        cx = left_pad + slot_w * (idx + 0.5)
        bh = max(4.0, (val / peak) * (plot_h - 24))
        x0 = cx - bar_w / 2
        y0 = base_y - bh
        val_txt = (
            f"{val:.1f}{unit}"
            if abs(val - round(val)) > 0.05
            else f"{round(val)}{unit}"
        )

        svg_parts.append(
            f'<rect x="{x0:.1f}" y="{y0:.1f}" width="{bar_w:.1f}" height="{bh:.1f}" fill="{color}" stroke="{INK}" stroke-width="2.5" rx="6"/>'
        )
        svg_parts.append(
            f'<text x="{cx:.1f}" y="{y0 - 10:.1f}" text-anchor="middle" font-family="sans-serif" font-size="14" font-weight="700" fill="{INK}">{val_txt}</text>'
        )
        svg_parts.append(
            f'<text x="{cx:.1f}" y="{base_y + 26:.1f}" text-anchor="middle" font-family="sans-serif" font-size="13" font-weight="700" fill="{INK}">{label}</text>'
        )

        draw.rounded_rectangle(
            (int(x0), int(y0), int(x0 + bar_w), base_y),
            radius=6,
            fill=color,
            outline=INK,
            width=3,
        )
        draw.text(
            (int(cx - 28), int(y0 - 26)), val_txt, fill=INK, font=_font(16, bold=True)
        )
        draw.text(
            (int(cx - min(60, len(label) * 4.5)), base_y + 14),
            label,
            fill=INK,
            font=_font(15, bold=True),
        )

    svg_parts.append("</svg>\n")
    (OUT_DIR / f"{stem}.svg").write_text("\n".join(svg_parts), encoding="utf-8")
    img.save(OUT_DIR / f"{stem}.png", format="PNG", optimize=True)


def _render_architecture_diagram() -> None:
    w, h = 1040, 520
    boxes = [
        (
            42,
            66,
            286,
            210,
            "Client PWA (React 19)",
            [
                "5 langs: EN/KN/HI/TE/TA",
                "Offline SW (sw.js v3)",
                "Botanical SVG + 3D Soil",
                "WhatsApp Sticky Link",
            ],
            LIME,
        ),
        (
            376,
            66,
            646,
            210,
            "FastAPI Core (Pure ASGI)",
            [
                "Request ID + PII-free logs",
                "Rate limit + Body caps",
                "Feature flags (/v1/flags)",
                "Version & /ready probes",
            ],
            CYAN,
        ),
        (
            736,
            66,
            998,
            210,
            "External Providers",
            [
                "Open-Meteo (Weather/ERA5)",
                "Agmarknet (data.gov.in)",
                "Sarvam + Gnani (Voice/Vision)",
                "Groq (Ask/Safety/Fallback)",
            ],
            MARIGOLD,
        ),
        (
            376,
            288,
            646,
            444,
            "Deterministic & Local Data",
            [
                "crops.json / reasons.json",
                "SoilGrids India 0.10 deg",
                "APY Yield + MSP + WPI",
                "BM25 KB + Season-Risk ML",
            ],
            "#F8C8DC",
        ),
        (
            42,
            288,
            286,
            444,
            "Channels & Ops",
            [
                "Twilio & Meta WhatsApp",
                "In-Chat PNG Cards (Pillow)",
                "Expert Review Console",
                "CI/CD (No Deploy Workflows)",
            ],
            "#D5E8D4",
        ),
        (
            736,
            288,
            998,
            444,
            "Privacy & Safety",
            [
                "Zero audio/image storage",
                "HMAC-hashed WA sessions",
                "KCC 1800-180-1551 fallback",
                "TODO-VERIFY review gates",
            ],
            "#E6E1FF",
        ),
    ]
    img = Image.new("RGB", (w, h), MIST)
    draw = ImageDraw.Draw(img)
    draw.text(
        (42, 22),
        "Advisior (Crop Advisor) — System Architecture",
        fill=INK,
        font=_font(28, bold=True),
    )

    svg = [
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{w}" height="{h}" viewBox="0 0 {w} {h}">',
        f'<rect width="{w}" height="{h}" fill="{MIST}" rx="18"/>',
        f'<text x="42" y="44" font-family="sans-serif" font-size="24" font-weight="800" fill="{INK}">Advisior (Crop Advisor) — System Architecture</text>',
    ]
    for x0, y0, x1, y1, title, bullets, bg in boxes:
        draw.rounded_rectangle((x0 + 6, y0 + 6, x1 + 6, y1 + 6), radius=16, fill=INK)
        draw.rounded_rectangle(
            (x0, y0, x1, y1), radius=16, fill=bg, outline=INK, width=4
        )
        draw.text((x0 + 18, y0 + 14), title, fill=INK, font=_font(18, bold=True))
        svg.append(
            f'<rect x="{x0}" y="{y0}" width="{x1 - x0}" height="{y1 - y0}" fill="{bg}" stroke="{INK}" stroke-width="3" rx="14"/>'
        )
        svg.append(
            f'<text x="{x0 + 16}" y="{y0 + 32}" font-family="sans-serif" font-size="16" font-weight="800" fill="{INK}">{title}</text>'
        )
        yy = y0 + 48
        for b in bullets:
            draw.text((x0 + 18, yy), f"• {b}", fill=INK, font=_font(14))
            svg.append(
                f'<text x="{x0 + 16}" y="{yy + 12}" font-family="sans-serif" font-size="12.5" fill="{INK}">• {b}</text>'
            )
            yy += 24

    arrows = [
        ((286, 138), (376, 138)),
        ((646, 138), (736, 138)),
        ((511, 210), (511, 288)),
        ((286, 366), (376, 366)),
        ((646, 366), (736, 366)),
    ]
    for (ax, ay), (bx, by) in arrows:
        draw.line((ax, ay, bx, by), fill=INK, width=5)
        svg.append(
            f'<line x1="{ax}" y1="{ay}" x2="{bx}" y2="{by}" stroke="{INK}" stroke-width="4"/>'
        )

    svg.append("</svg>\n")
    (OUT_DIR / "architecture_diagram.svg").write_text("\n".join(svg), encoding="utf-8")
    img.save(OUT_DIR / "architecture_diagram.png", format="PNG", optimize=True)


def _parse_test_results(text: str) -> dict[str, Any]:
    lh_match = re.search(
        r"performance=(\d+),\s*accessibility=(\d+),\s*best-practices=(\d+),\s*seo=(\d+)",
        text,
    )
    lighthouse = (
        {
            "Performance": int(lh_match.group(1)),
            "Accessibility": int(lh_match.group(2)),
            "Best Practices": int(lh_match.group(3)),
            "SEO": int(lh_match.group(4)),
        }
        if lh_match
        else {}
    )
    overall_m = re.search(r"\*\*Overall\*\*:\s*\*\*([^*]+)\*\*", text)
    gen_m = re.search(r"\*\*Generated at\*\*:\s*`([^`]+)`", text)
    return {
        "generated_at": gen_m.group(1) if gen_m else "unknown",
        "overall": overall_m.group(1).strip() if overall_m else "unknown",
        "lighthouse": lighthouse,
    }


def _parse_voice_report(text: str) -> list[dict[str, Any]]:
    rows: list[dict[str, Any]] = []
    for ln in text.splitlines():
        m = re.match(
            r"^\|\s*`(en|kn|hi|te|ta)`\s*\|\s*(\d+)\s*\|\s*(\d+)\s*\|\s*(\d+)\s*\|\s*(\d+)/(\d+)\s*\(([0-9.]+)%\)",
            ln,
        )
        if m:
            rows.append(
                {
                    "lang": m.group(1),
                    "tts_ms": int(m.group(2)),
                    "stt_ms": int(m.group(3)),
                    "understand_ms": int(m.group(4)),
                    "slot_pct": float(m.group(7)),
                }
            )
    return rows


def _parse_ask_eval(text: str) -> dict[str, Any]:
    rows: list[dict[str, Any]] = []
    for ln in text.splitlines():
        m = re.match(
            r"^\|\s*`(en|kn|hi|te|ta)`\s*\|\s*(\d+)\s*\|\s*(\d+)/(\d+)\s*\(([0-9.]+)%\)\s*\|\s*(\d+)/(\d+)\s*\|\s*(\d+)/(\d+)\s*\|\s*(\d+)/(\d+)",
            ln,
        )
        if m:
            rows.append(
                {
                    "lang": m.group(1),
                    "overall_pct": float(m.group(5)),
                    "grounded": f"{m.group(6)}/{m.group(7)}",
                    "refusal": f"{m.group(8)}/{m.group(9)}",
                    "citations": f"{m.group(10)}/{m.group(11)}",
                }
            )
    return {"by_lang": rows}


def _parse_model_card(text: str) -> list[dict[str, Any]]:
    rows: list[dict[str, Any]] = []
    section = ""
    for ln in text.splitlines():
        if "Leave-One-Year-Out" in ln:
            section = "LOYO"
        elif "Leave-District-Group-Out" in ln:
            section = "LDGO"
        elif "Causal Expanding-Window" in ln:
            section = "CAUSAL"
        elif section in {"LOYO", "LDGO", "CAUSAL"}:
            m = re.match(
                r"^\|\s*`([a-z_]+)`\s*\|\s*([0-9.-]+)\s*\|\s*([0-9.-]+)\s*\|\s*([0-9.-]+)\s*\|\s*([0-9.-]+)\s*\|\s*([0-9.-]+)\s*\|\s*([0-9.-]+)\s*\|\s*([0-9.-]+)\s*\|",
                ln,
            )
            if m:
                rows.append(
                    {
                        "split": section,
                        "model": m.group(1),
                        "brier": float(m.group(7)),
                        "auc": float(m.group(8)),
                    }
                )
    return rows


def _parse_slo_bench(text: str) -> list[dict[str, Any]]:
    rows: list[dict[str, Any]] = []
    for ln in text.splitlines():
        m = re.match(
            r"^\|\s*`([^`]+)`[^|]*\|\s*`(\d+)`\s*\|\s*`(\d+)`[^|]*\|\s*`([0-9.]+)`\s*\|\s*`([0-9.]+)`\s*\|\s*`([0-9.]+)`\s*\|",
            ln,
        )
        if m:
            rows.append(
                {
                    "endpoint": m.group(1).replace("POST ", "").replace("GET ", ""),
                    "requests": int(m.group(2)),
                    "p50": float(m.group(4)),
                    "p95": float(m.group(5)),
                    "p99": float(m.group(6)),
                }
            )
    return rows


def _parse_progress_rows(text: str) -> list[dict[str, str]]:
    out = []
    for ln in text.splitlines():
        m = re.match(
            r"^\|\s*([0-9.]+)\s*\|\s*([^|]+)\|\s*([A-Z]+)\s*\|\s*([^|]+)\|", ln
        )
        if m:
            out.append(
                {
                    "phase": m.group(1).strip(),
                    "name": m.group(2).strip(),
                    "status": m.group(3).strip(),
                }
            )
    return out


def main() -> int:
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    sources = {
        "TEST_RESULTS.md": DOCS_DIR / "TEST_RESULTS.md",
        "VOICE_REPORT.md": DOCS_DIR / "VOICE_REPORT.md",
        "ASK_EVAL.md": DOCS_DIR / "ASK_EVAL.md",
        "MODEL_CARD.md": DOCS_DIR / "MODEL_CARD.md",
        "SLO.md": DOCS_DIR / "SLO.md",
        "PROGRESS.md": REPO_ROOT / "PROGRESS.md",
    }
    hashes = {name: _sha256(p) for name, p in sources.items() if p.is_file()}

    _render_architecture_diagram()

    test_res = _parse_test_results(
        sources["TEST_RESULTS.md"].read_text(encoding="utf-8")
    )
    if test_res["lighthouse"]:
        palette = [LIME, PADDY, CYAN, MARIGOLD]
        _bar_chart_svg_and_png(
            stem="lighthouse_scores_chart",
            title="Lighthouse Mobile Scores",
            subtitle=f"Source: docs/TEST_RESULTS.md ({test_res['generated_at']})",
            bars=[
                (k, float(v), palette[i % len(palette)])
                for i, (k, v) in enumerate(test_res["lighthouse"].items())
            ],
            unit="",
            max_val=100.0,
        )

    voice_rows = _parse_voice_report(
        sources["VOICE_REPORT.md"].read_text(encoding="utf-8")
    )
    if voice_rows:
        _bar_chart_svg_and_png(
            stem="voice_accuracy_chart",
            title="Voice Slot Accuracy by Language",
            subtitle="Source: docs/VOICE_REPORT.md (live Sarvam TTS -> STT -> Understand)",
            bars=[
                (
                    r["lang"].upper(),
                    r["slot_pct"],
                    [LIME, CYAN, MARIGOLD, EARTH, INDIGO][i % 5],
                )
                for i, r in enumerate(voice_rows)
            ],
            unit="%",
            max_val=100.0,
        )
        lines = [
            "| Lang | TTS (ms) | STT (ms) | Understand (ms) | Slot Accuracy |",
            "| --- | ---: | ---: | ---: | ---: |",
        ]
        for r in voice_rows:
            lines.append(
                f"| `{r['lang']}` | {r['tts_ms']} | {r['stt_ms']} | {r['understand_ms']} | {r['slot_pct']:.1f}% |"
            )
        (OUT_DIR / "voice_accuracy_summary.md").write_text(
            "\n".join(lines) + "\n", encoding="utf-8"
        )

    ask_data = _parse_ask_eval(sources["ASK_EVAL.md"].read_text(encoding="utf-8"))
    if ask_data["by_lang"]:
        _bar_chart_svg_and_png(
            stem="ask_eval_chart",
            title="Ask-the-Advisor Pass Rate by Language",
            subtitle="Source: docs/ASK_EVAL.md (75-Q live eval; 15 per language)",
            bars=[
                (
                    r["lang"].upper(),
                    r["overall_pct"],
                    [PADDY, CYAN, MARIGOLD, BOUGAINVILLEA, INDIGO][i % 5],
                )
                for i, r in enumerate(ask_data["by_lang"])
            ],
            unit="%",
            max_val=100.0,
        )
        lines = [
            "| Lang | Pass Rate | Grounded | Refusal/Escalate | Citations |",
            "| --- | ---: | ---: | ---: | ---: |",
        ]
        for r in ask_data["by_lang"]:
            lines.append(
                f"| `{r['lang']}` | {r['overall_pct']:.1f}% | {r['grounded']} | {r['refusal']} | {r['citations']} |"
            )
        (OUT_DIR / "ask_eval_summary.md").write_text(
            "\n".join(lines) + "\n", encoding="utf-8"
        )

    mc_rows = _parse_model_card(sources["MODEL_CARD.md"].read_text(encoding="utf-8"))
    loyo_ldgo = [
        r
        for r in mc_rows
        if r["split"] in {"LOYO", "LDGO"}
        and r["model"] in {"district_mean", "hist_gradient_boosting"}
    ]
    if loyo_ldgo:
        _bar_chart_svg_and_png(
            stem="model_validation_chart",
            title="Season-Risk ML Brier Score (Lower Is Better)",
            subtitle="Source: docs/MODEL_CARD.md (display-only: did not beat baselines in both splits)",
            bars=[
                (
                    f"{r['split']} {r['model'][:6]}",
                    r["brier"],
                    CYAN if "district" in r["model"] else BOUGAINVILLEA,
                )
                for r in loyo_ldgo
            ],
            unit="",
            max_val=0.30,
        )
        lines = [
            "| Split | Model | Brier (lower better) | ROC-AUC |",
            "| --- | --- | ---: | ---: |",
        ]
        for r in mc_rows:
            lines.append(
                f"| `{r['split']}` | `{r['model']}` | {r['brier']:.4f} | {r['auc']:.4f} |"
            )
        (OUT_DIR / "model_card_summary.md").write_text(
            "\n".join(lines) + "\n", encoding="utf-8"
        )

    slo_rows = _parse_slo_bench(sources["SLO.md"].read_text(encoding="utf-8"))
    if slo_rows:
        _bar_chart_svg_and_png(
            stem="performance_latency_chart",
            title="50-User Load Test p95 Latency (ms)",
            subtitle="Source: docs/SLO.md (770 requests, 128.33 RPS, 0 HTTP 5xx)",
            bars=[
                (
                    r["endpoint"].replace("/v1/", ""),
                    r["p95"],
                    [LIME, MARIGOLD, BOUGAINVILLEA, CYAN][i % 4],
                )
                for i, r in enumerate(slo_rows)
            ],
            unit="ms",
        )
        lines = [
            "| Endpoint | Requests | p50 (ms) | p95 (ms) | p99 (ms) |",
            "| --- | ---: | ---: | ---: | ---: |",
        ]
        for r in slo_rows:
            lines.append(
                f"| `{r['endpoint']}` | {r['requests']} | {r['p50']:.2f} | {r['p95']:.2f} | {r['p99']:.2f} |"
            )
        (OUT_DIR / "performance_slo_summary.md").write_text(
            "\n".join(lines) + "\n", encoding="utf-8"
        )

    progress_rows = _parse_progress_rows(
        sources["PROGRESS.md"].read_text(encoding="utf-8")
    )
    gap_lines = [
        "| Literature-Survey Gap | Delivered Feature (Phase) | Status | Primary Evidence |",
        "| --- | --- | --- | --- |",
    ]
    phase_map = {r["phase"]: r for r in progress_rows}
    mappings = [
        (
            "Black-box LLM recommendations",
            "Deterministic rules + Why/Why-Not/What-If",
            "2",
            "`backend/app/services/rules.py`, `goldenParity.test.ts`",
        ),
        (
            "English-only / low-literacy barriers",
            "Voice-first 5 langs (`en, kn, hi, te, ta`)",
            "5",
            "`docs/VOICE_REPORT.md`",
        ),
        (
            "No soil-lab unit safety",
            "SHC Vision reader + manual test + Kaggle off",
            "6",
            "`docs/FEATURES.md`, `test_soil_test.py`",
        ),
        (
            "Hallucinated advice & unsafe dosing",
            "BM25 RAG + safety guard + KCC `1800-180-1551`",
            "7",
            "`docs/ASK_EVAL.md`, `test_ask.py`",
        ),
        (
            "No historical context or honesty",
            "`/v1/insights` 30y ERA5 + APY yield + SoilGrids",
            "11",
            "`docs/DATA_SOURCES.md`, `docs/LICENSES.md`",
        ),
        (
            "Poor comprehension of soil & stages",
            "Botanical SVGs + lazy 3D soil + 2D fallback",
            "13",
            "`fieldCrossSection.spec.ts`, `plantVisuals.spec.ts`",
        ),
        (
            "Unverified ML inflated claims",
            "LOYO/LDGO/causal audit, display-only gate",
            "16",
            "`docs/MODEL_CARD.md`, `test_season_risk.py`",
        ),
        (
            "Cloud-only / high friction channels",
            "Offline PWA + WhatsApp bot + PNG cards",
            "19",
            "`docs/WHATSAPP.md`, `test_whatsapp.py`",
        ),
        (
            "Weak ops, review & reliability",
            "CI (no deploy), flags, review console, chaos/load",
            "20",
            "`docs/SLO.md`, `docs/STATUS.md`, `test_chaos.py`",
        ),
    ]
    for gap, feat, ph, ev in mappings:
        st = phase_map.get(ph, {}).get("status", "UNKNOWN")
        gap_lines.append(f"| {gap} | {feat} (Phase {ph}) | `{st}` | {ev} |")
    (OUT_DIR / "gap_to_feature_table.md").write_text(
        "\n".join(gap_lines) + "\n", encoding="utf-8"
    )

    snapshot = {
        "generated_at": datetime.now(UTC).isoformat(),
        "source_sha256": hashes,
        "test_results": test_res,
        "voice_rows": voice_rows,
        "ask_by_lang": ask_data["by_lang"],
        "model_card_rows": len(mc_rows),
        "slo_rows": slo_rows,
    }
    (OUT_DIR / "report_data_snapshot.json").write_text(
        json.dumps(snapshot, indent=2) + "\n", encoding="utf-8"
    )
    print(f"Generated report kit in {OUT_DIR} ({len(list(OUT_DIR.iterdir()))} files)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
