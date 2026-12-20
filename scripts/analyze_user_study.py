"""Analyze anonymised Advisior user-study CSV (SUS 95% CI, Wilson task CI, PII guard).

Usage:
    backend/.venv/Scripts/python.exe scripts/analyze_user_study.py --input data.csv --output report.md
"""

from __future__ import annotations

import argparse
import csv
import math
import re
from pathlib import Path
from typing import Any

import numpy as np
from scipy import stats

ALLOWED_LANGS = {"en", "kn", "hi", "te", "ta"}
EMAIL_RE = re.compile(r"[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}")
PHONE_RE = re.compile(r"(?:\+?91[\s-]?)?[6-9]\d{9}")


def wilson_ci(
    successes: int, total: int, z: float = 1.959963984540054
) -> tuple[float, float]:
    """Compute 95% Wilson score interval for a binomial proportion."""
    if total <= 0:
        return (0.0, 0.0)
    p = successes / total
    denom = 1.0 + (z * z) / total
    center = (p + (z * z) / (2.0 * total)) / denom
    margin = (z * math.sqrt((p * (1.0 - p) + (z * z) / (4.0 * total)) / total)) / denom
    return (round(max(0.0, center - margin), 4), round(min(1.0, center + margin), 4))


def compute_sus_score(row: dict[str, str]) -> float:
    """Compute standard 0-100 System Usability Scale score for one participant."""
    total = 0.0
    for i in range(1, 11):
        val = int(row[f"sus_q{i}"])
        if val < 1 or val > 5:
            raise ValueError(f"SUS item sus_q{i} out of range 1..5: {val}")
        total += (val - 1) if i % 2 == 1 else (5 - val)
    return round(total * 2.5, 2)


def analyze_rows(rows: list[dict[str, str]]) -> dict[str, Any]:
    if not rows:
        return {"n": 0, "status": "empty"}

    sus_scores: list[float] = []
    langs: dict[str, int] = {}
    cohorts: dict[str, int] = {}
    tasks: dict[str, dict[str, Any]] = {}
    trust: dict[str, list[int]] = {f"trust_q{i}": [] for i in range(1, 6)}

    for row in rows:
        pid = (row.get("participant_id") or "").strip()
        if not pid:
            raise ValueError("Missing participant_id")
        for col, val in row.items():
            s = str(val or "")
            if EMAIL_RE.search(s) or PHONE_RE.search(s):
                raise ValueError(
                    f"PII detected in column {col!r} for {pid}; remove before analysis."
                )
        lang = (row.get("language") or "").strip()
        if lang not in ALLOWED_LANGS:
            raise ValueError(
                f"Invalid language {lang!r} for {pid}; allowed: {sorted(ALLOWED_LANGS)}"
            )
        langs[lang] = langs.get(lang, 0) + 1
        coh = (row.get("cohort") or "unspecified").strip()
        cohorts[coh] = cohorts.get(coh, 0) + 1
        sus_scores.append(compute_sus_score(row))
        for i in range(1, 6):
            tv = int(row[f"trust_q{i}"])
            if tv < 1 or tv > 5:
                raise ValueError(f"trust_q{i} out of range 1..5")
            trust[f"trust_q{i}"].append(tv)

    n = len(rows)
    sus_arr = np.array(sus_scores, dtype=float)
    sus_mean = float(np.mean(sus_arr))
    sus_sd = float(np.std(sus_arr, ddof=1)) if n > 1 else 0.0
    if n > 1 and sus_sd > 0:
        t_crit = float(stats.t.ppf(0.975, df=n - 1))
        half = t_crit * (sus_sd / math.sqrt(n))
        sus_ci = (round(sus_mean - half, 2), round(sus_mean + half, 2))
    else:
        sus_ci = (round(sus_mean, 2), round(sus_mean, 2))

    for t in range(1, 6):
        s_vals = [int(r[f"t{t}_success"]) for r in rows]
        t_vals = [
            float(r[f"t{t}_sec"]) for r in rows if str(r.get(f"t{t}_sec") or "").strip()
        ]
        succ = sum(1 for v in s_vals if v == 1)
        lo, hi = wilson_ci(succ, n)
        tasks[f"T{t}"] = {
            "successes": succ,
            "total": n,
            "rate": round(succ / n, 4),
            "wilson_95_ci": (lo, hi),
            "median_sec": round(float(np.median(t_vals)), 1) if t_vals else None,
            "mean_sec": round(float(np.mean(t_vals)), 1) if t_vals else None,
            "iqr_sec": round(
                float(np.percentile(t_vals, 75) - np.percentile(t_vals, 25)), 1
            )
            if len(t_vals) >= 2
            else None,
        }

    trust_summary = {
        k: {
            "mean": round(float(np.mean(v)), 2),
            "median": round(float(np.median(v)), 2),
        }
        for k, v in trust.items()
    }
    return {
        "n": n,
        "status": "ok",
        "languages": langs,
        "cohorts": cohorts,
        "sus": {
            "mean": round(sus_mean, 2),
            "sd": round(sus_sd, 2),
            "ci_95": sus_ci,
            "scores": sus_scores,
        },
        "tasks": tasks,
        "trust": trust_summary,
    }


def render_markdown(summary: dict[str, Any]) -> str:
    if summary.get("status") == "empty":
        return "# User Study Results\n\nNo participant rows recorded yet.\n"
    lines = [
        "# User Study Results (Anonymised)",
        "",
        f"- **Participants (`n`):** `{summary['n']}`",
        f"- **Languages:** `{summary['languages']}`",
        f"- **Cohorts:** `{summary['cohorts']}`",
        (
            f"- **SUS Score (`0–100`):** mean **`{summary['sus']['mean']}`**, SD `{summary['sus']['sd']}`, "
            f"95% CI `[{summary['sus']['ci_95'][0]}, {summary['sus']['ci_95'][1]}]`"
        ),
        "",
        "## Task Performance",
        "",
        "| Task | Success | Rate | 95% Wilson CI | Median (s) | Mean (s) | IQR (s) |",
        "| --- | ---: | ---: | --- | ---: | ---: | ---: |",
    ]
    for tid, info in summary["tasks"].items():
        lines.append(
            f"| `{tid}` | {info['successes']}/{info['total']} | {info['rate'] * 100:.1f}% | "
            f"[{info['wilson_95_ci'][0] * 100:.1f}%, {info['wilson_95_ci'][1] * 100:.1f}%] | "
            f"{info['median_sec']} | {info['mean_sec']} | {info['iqr_sec']} |"
        )
    lines.extend(
        [
            "",
            "## Trust & Comprehension (1–5)",
            "",
            "| Item | Mean | Median |",
            "| --- | ---: | ---: |",
        ]
    )
    for k, v in summary["trust"].items():
        lines.append(f"| `{k}` | {v['mean']} | {v['median']} |")
    lines.append("")
    return "\n".join(lines)


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--input", required=True)
    parser.add_argument("--output", default="")
    args = parser.parse_args()

    with Path(args.input).open("r", encoding="utf-8", newline="") as fh:
        rows = list(csv.DictReader(fh))
    summary = analyze_rows(rows)
    md = render_markdown(summary)
    if args.output:
        Path(args.output).write_text(md, encoding="utf-8")
        print(f"Wrote {args.output}")
    else:
        print(md)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
