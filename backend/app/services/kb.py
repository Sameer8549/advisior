"""Lightweight pure-Python BM25 retrieval index over crops, schemes, reasons, and MSP excerpts."""

from __future__ import annotations

import json
import math
import re
from dataclasses import dataclass
from functools import lru_cache
from pathlib import Path
from typing import Any

from app.config import DATA_DIR

KB_INDEX_PATH = DATA_DIR / "kb_index.json"
TOKEN_RE = re.compile(r"[a-z0-9]+")


@dataclass(frozen=True)
class KbChunk:
    id: str
    title: str
    text: str
    source: str
    url: str


def tokenize_kb(text: str) -> list[str]:
    """Extract lowercase alphanumeric tokens for BM25 matching."""
    return TOKEN_RE.findall(text.lower())


def build_kb_chunks(data_dir: Path = DATA_DIR) -> list[KbChunk]:
    """Assemble approved short knowledge chunks from JSON data assets."""
    chunks: list[KbChunk] = []

    # 1. Government schemes & Kisan Call Centre helpline
    schemes_path = data_dir / "schemes.json"
    if schemes_path.is_file():
        sdata = json.loads(schemes_path.read_text(encoding="utf-8"))
        kcc_help = sdata.get("kisan_call_centre") or {}
        if kcc_help:
            chunks.append(
                KbChunk(
                    id="helpline:kcc",
                    title="Kisan Call Centre Helpline",
                    text=(
                        f"{kcc_help.get('name', 'Kisan Call Centre')}: Toll-free number "
                        f"{kcc_help.get('toll_free_number', '1800-180-1551')} "
                        f"(short code {kcc_help.get('short_code', '1551')}), available "
                        f"{kcc_help.get('hours', '6:00 AM to 10:00 PM')} across "
                        f"{kcc_help.get('languages_count', 22)} languages. Escalates complex "
                        "queries to SAU and ICAR experts and local agriculture offices."
                    ),
                    source="schemes.json (TODO-VERIFY)",
                    url=str(kcc_help.get("source_url", "https://mkisan.gov.in")),
                )
            )
        for sch in sdata.get("schemes", []):
            sid = str(sch["id"])
            name = str(sch["name"])
            url = str(sch["official_url"])
            docs_str = ", ".join(str(d) for d in sch.get("documents", []))
            chunks.append(
                KbChunk(
                    id=f"scheme:{sid}",
                    title=name,
                    text=(
                        f"{name} ({sid.replace('_', '-')}): {sch['what_it_is']} "
                        f"Eligibility: {sch['eligibility']} "
                        f"How to apply: {sch['how_to_apply']} "
                        f"Documents needed: {docs_str}. "
                        f"Last verified: {sch.get('last_verified', '')} "
                        f"({sch.get('verification', 'TODO-VERIFY')})."
                    ),
                    source=f"schemes.json ({sch.get('verification', 'TODO-VERIFY')})",
                    url=url,
                )
            )

    # 2. Crops agronomy profiles
    crops_path = data_dir / "crops.json"
    if crops_path.is_file():
        cdata = json.loads(crops_path.read_text(encoding="utf-8"))
        for crop in cdata.get("crops", []):
            cid = str(crop["id"])
            cname = str(crop["name"])
            soil_best = ", ".join(crop.get("soil", {}).get("best", []))
            soil_ok = ", ".join(crop.get("soil", {}).get("ok", []))
            seasons = ", ".join(crop.get("season", {}).get("best", []))
            rain_best = ", ".join(crop.get("rain", {}).get("best", []))
            water_best = ", ".join(crop.get("water", {}).get("best", []))
            sowing_parts = [
                f"{s_name}: {s_info.get('label', '')}"
                for s_name, s_info in crop.get("sowing_months", {}).items()
            ]
            caution = str(crop.get("cautions", {}).get("en", ""))
            dur = str(crop.get("duration_days", {}).get("harvest", ""))
            chunks.append(
                KbChunk(
                    id=f"crop:{cid}",
                    title=f"{cname} ({crop.get('names', {}).get('en', cname)}) Agronomy Profile",
                    text=(
                        f"{cname} ({cid}) agronomic profile: Best soils are {soil_best}; "
                        f"workable soils {soil_ok}. Primary season: {seasons}. "
                        f"Best rainfall: {rain_best}; best water sources: {water_best}. "
                        f"Sowing windows: {'; '.join(sowing_parts)}. Harvest duration: {dur}. "
                        f"Water need: {crop.get('water_need', '')}, risk: {crop.get('risk', '')}. "
                        f"Caution: {caution} ({crop.get('verification', 'TODO-VERIFY')})."
                    ),
                    source=f"crops.json ({crop.get('verification', 'TODO-VERIFY')})",
                    url="app://crops.json",
                )
            )

    # 3. Official MSP/FRP excerpts
    msp_path = data_dir / "msp.json"
    if msp_path.is_file():
        mdata = json.loads(msp_path.read_text(encoding="utf-8"))
        for cid, m in mdata.get("crops", {}).items():
            var_txt = "; ".join(
                f"{v.get('variety', '')}: Rs {v.get('msp', '')}/q" for v in m.get("variants", [])
            )
            chunks.append(
                KbChunk(
                    id=f"msp:{cid}",
                    title=f"{m.get('commodity_label', cid)} MSP ({m.get('year', '2026-27')})",
                    text=(
                        f"{m.get('commodity_label', cid)} ({cid}) official "
                        f"{m.get('price_type', 'MSP')} "
                        f"for {m.get('season', '')} {m.get('year', '2026-27')} is Rs {m.get('msp', '')} "
                        f"per quintal ({var_txt}). "
                        f"Note: Prices and MSP never affect crop ranking "
                        f"({m.get('verification', 'TODO-VERIFY')})."
                    ),
                    source=f"msp.json ({m.get('verification', 'TODO-VERIFY')})",
                    url=str(m.get("source_url", "https://pib.gov.in")),
                )
            )

    # 4. Reason templates & day-advice rules
    reasons_path = data_dir / "reasons.json"
    if reasons_path.is_file():
        rdata = json.loads(reasons_path.read_text(encoding="utf-8"))
        fit_txt = ", ".join(f"{k}: {v}" for k, v in rdata.get("fit_labels", {}).items())
        rain_txt = ", ".join(f"{k}: {v}" for k, v in rdata.get("rain_descriptions", {}).items())
        chunks.append(
            KbChunk(
                id="rules:scoring",
                title="Crop Suitability Rule Weights & Thresholds",
                text=(
                    "Crop Advisor ranks crops deterministically using weighted rules: "
                    "35% soil match, 30% season match (mismatch excludes crop), 20% rainfall "
                    f"({rain_txt}), and 15% water source, plus up to +/-10 rule points from "
                    f"Soil Health Card NPK/pH. Fit ratings: {fit_txt}."
                ),
                source="reasons.json",
                url="app://reasons.json",
            )
        )

    day_path = data_dir / "day_advice.json"
    if day_path.is_file():
        ddata = json.loads(day_path.read_text(encoding="utf-8"))
        en_msgs = [
            f"{k}: {v['en']}"
            for k, v in ddata.get("messages", {}).items()
            if isinstance(v, dict) and "en" in v
        ]
        chunks.append(
            KbChunk(
                id="rules:day_advice",
                title="Deterministic Farm Day Advisory Rules",
                text="Deterministic farm-day guidance (no LLM): " + " | ".join(en_msgs),
                source=f"day_advice.json ({ddata.get('verification', 'TODO-VERIFY')})",
                url="app://day_advice.json",
            )
        )

    return chunks


class KbIndex:
    """In-memory BM25 retriever over approved KB chunks (no vector DB)."""

    def __init__(self, chunks: list[KbChunk], *, k1: float = 1.5, b: float = 0.75) -> None:
        self.chunks = chunks
        self.k1 = k1
        self.b = b
        self._doc_tokens: list[list[str]] = [tokenize_kb(f"{c.id} {c.title} {c.text}") for c in chunks]
        self._doc_tf: list[dict[str, int]] = []
        self._df: dict[str, int] = {}
        total_len = 0
        for toks in self._doc_tokens:
            total_len += len(toks)
            tf: dict[str, int] = {}
            for tok in toks:
                tf[tok] = tf.get(tok, 0) + 1
            self._doc_tf.append(tf)
            for tok in tf:
                self._df[tok] = self._df.get(tok, 0) + 1
        self._avgdl = (total_len / len(chunks)) if chunks else 1.0
        self._n = len(chunks)

    def retrieve(self, query: str, *, top_k: int = 5) -> list[tuple[KbChunk, float]]:
        """Return top_k (KbChunk, score) pairs sorted descending by BM25 score."""
        q_tokens = tokenize_kb(query)
        if not q_tokens or self._n == 0:
            return []

        scores: list[tuple[KbChunk, float]] = []
        q_set = set(q_tokens)
        for idx, chunk in enumerate(self.chunks):
            tf = self._doc_tf[idx]
            dl = len(self._doc_tokens[idx]) or 1
            score = 0.0
            for tok in q_tokens:
                f = tf.get(tok, 0)
                if f == 0:
                    continue
                df = self._df.get(tok, 0)
                idf = math.log((self._n - df + 0.5) / (df + 0.5) + 1.0)
                denom = f + self.k1 * (1.0 - self.b + self.b * (dl / self._avgdl))
                score += idf * ((f * (self.k1 + 1.0)) / denom)
            # Mild exact entity boost when chunk id tag token matches query
            id_tokens = set(tokenize_kb(chunk.id.replace("_", " ")))
            if id_tokens & q_set:
                score += 1.5
            if score > 0.0:
                scores.append((chunk, round(score, 4)))

        scores.sort(key=lambda pair: (-pair[1], pair[0].id))
        return scores[:top_k]


def build_and_save_kb_index(
    data_dir: Path = DATA_DIR,
    index_path: Path = KB_INDEX_PATH,
) -> list[KbChunk]:
    """Build KB chunks from data sources and write kb_index.json."""
    chunks = build_kb_chunks(data_dir)
    payload: dict[str, Any] = {
        "chunk_count": len(chunks),
        "retriever": "bm25",
        "chunks": [
            {
                "id": c.id,
                "title": c.title,
                "text": c.text,
                "source": c.source,
                "url": c.url,
            }
            for c in chunks
        ],
    }
    index_path.write_text(json.dumps(payload, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    load_kb_index.cache_clear()
    return chunks


@lru_cache(maxsize=1)
def load_kb_index() -> KbIndex:
    """Load kb_index.json if built, otherwise construct dynamically from data_dir."""
    if KB_INDEX_PATH.is_file():
        raw = json.loads(KB_INDEX_PATH.read_text(encoding="utf-8"))
        chunks = [
            KbChunk(
                id=str(item["id"]),
                title=str(item["title"]),
                text=str(item["text"]),
                source=str(item["source"]),
                url=str(item["url"]),
            )
            for item in raw.get("chunks", [])
        ]
        return KbIndex(chunks)
    return KbIndex(build_kb_chunks(DATA_DIR))
