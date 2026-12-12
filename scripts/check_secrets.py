"""Fail if tracked files or git history contain real API keys, private keys, or tracked .env files."""

from __future__ import annotations

import pathlib
import re
import subprocess
import sys

REPO_ROOT = pathlib.Path(__file__).resolve().parent.parent

SECRET_PATTERNS: list[tuple[str, re.Pattern[str]]] = [
    ("Sarvam API key", re.compile(r"\bsk_[A-Za-z0-9]{6,}_[A-Za-z0-9]{10,}\b")),
    ("Groq API key", re.compile(r"\bgsk_[A-Za-z0-9]{20,}\b")),
    ("Gnani API key", re.compile(r"\bvach_[A-Za-z0-9_]{20,}\b")),
    ("data.gov.in API key", re.compile(r"\b579b464db66ec[A-Za-z0-9]{10,}\b")),
    (
        "Private key block",
        re.compile(r"-----BEGIN (?:RSA |EC |OPENSSH )?PRIVATE KEY-----"),
    ),
]


def scan_repo_and_history() -> list[str]:
    findings: list[str] = []

    tracked_out = subprocess.check_output(
        ["git", "ls-files"], cwd=str(REPO_ROOT), text=True, encoding="utf-8"
    )
    tracked_files = [line.strip() for line in tracked_out.splitlines() if line.strip()]

    for rel in tracked_files:
        if rel.endswith(".env"):
            findings.append(f"Tracked .env file forbidden: {rel}")
        path = REPO_ROOT / rel
        if not path.is_file():
            continue
        text = path.read_text(encoding="utf-8", errors="replace")
        for label, pat in SECRET_PATTERNS:
            if pat.search(text):
                findings.append(f"Tracked file secret match ({label}): {rel}")

    git_log = subprocess.check_output(
        ["git", "log", "-p", "--all"],
        cwd=str(REPO_ROOT),
        text=True,
        encoding="utf-8",
        errors="replace",
    )
    for label, pat in SECRET_PATTERNS:
        matches = pat.findall(git_log)
        if matches:
            findings.append(
                f"Git history secret match ({label}): {len(matches)} occurrence(s)"
            )

    return findings


def main() -> int:
    findings = scan_repo_and_history()
    if findings:
        for item in findings:
            print(f"FAIL: {item}", file=sys.stderr)
        return 1
    print(
        "OK: secrets scan clean across tracked files and full git history (0 .env files, 0 key matches)."
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
