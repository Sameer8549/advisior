"""Build BM25 knowledge-base index (backend/app/data/kb_index.json)."""

from __future__ import annotations

import sys
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent
BACKEND_DIR = REPO_ROOT / "backend"
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

from app.services.kb import KbIndex, build_and_save_kb_index


def main() -> int:
    chunks = build_and_save_kb_index()
    idx = KbIndex(chunks)
    sample = idx.retrieve("PM-KISAN installment documents", top_k=2)
    print(f"Built KB index with {len(chunks)} chunks -> backend/app/data/kb_index.json")
    for chunk, score in sample:
        print(f"  - [{chunk.id}] (score={score}): {chunk.title} -> {chunk.url}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
