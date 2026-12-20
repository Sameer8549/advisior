"""Check Twilio WhatsApp account senders & optionally provision Advisior Content templates.

Reads credentials strictly from gitignored backend/.env (never prints or logs secrets).
Usage:
    backend/.venv/Scripts/python.exe scripts/setup_twilio_whatsapp.py
    backend/.venv/Scripts/python.exe scripts/setup_twilio_whatsapp.py --create-templates
"""

from __future__ import annotations

import argparse
from pathlib import Path

import httpx

REPO_ROOT = Path(__file__).resolve().parents[1]
ENV_PATH = REPO_ROOT / "backend" / ".env"

QUICK_REPLY_TEMPLATES = [
    {
        "friendly_name": "advisior_welcome_optin",
        "language": "en",
        "types": {
            "twilio/quick-reply": {
                "body": "Welcome to Advisior Crop Advisor. Reply Start to begin or Stop to opt out.",
                "actions": [
                    {"title": "Start", "id": "opt:start"},
                    {"title": "Stop", "id": "opt:stop"},
                ],
            }
        },
    },
    {
        "friendly_name": "advisior_main_menu",
        "language": "en",
        "types": {
            "twilio/quick-reply": {
                "body": "Advisior Crop Advisor — how can I help today?",
                "actions": [
                    {"title": "Find my crop", "id": "menu:find"},
                    {"title": "Ask a question", "id": "menu:ask"},
                    {"title": "Language", "id": "menu:lang"},
                ],
            }
        },
    },
]


def _load_env() -> dict[str, str]:
    values: dict[str, str] = {}
    if not ENV_PATH.is_file():
        return values
    for line in ENV_PATH.read_text(encoding="utf-8").splitlines():
        if "=" in line and not line.strip().startswith("#"):
            k, v = line.split("=", 1)
            values[k.strip()] = v.strip()
    return values


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--create-templates", action="store_true")
    args = parser.parse_args()

    env = _load_env()
    sid = env.get("WHATSAPP_TWILIO_ACCOUNT_SID", "")
    tok = env.get("WHATSAPP_TWILIO_AUTH_TOKEN", "")
    if not sid or not tok:
        print(
            "Missing WHATSAPP_TWILIO_ACCOUNT_SID or WHATSAPP_TWILIO_AUTH_TOKEN in backend/.env"
        )
        return 1

    auth = (sid, tok)
    acct = httpx.get(
        f"https://api.twilio.com/2010-04-01/Accounts/{sid}.json",
        auth=auth,
        timeout=15.0,
    )
    print(f"Account HTTP={acct.status_code}")
    if acct.status_code == 200:
        data = acct.json()
        print(f"  status={data.get('status')} type={data.get('type')}")

    senders = httpx.get(
        "https://messaging.twilio.com/v2/Channels/Senders?Channel=whatsapp",
        auth=auth,
        timeout=15.0,
    )
    print(f"WhatsApp Senders HTTP={senders.status_code}")
    if senders.status_code == 200:
        for s in senders.json().get("senders", []):
            prof = s.get("profile") or {}
            print(
                f"  {s.get('sender_id')} status={s.get('status')} name={prof.get('name')!r}"
            )

    existing_tpl = httpx.get(
        "https://content.twilio.com/v1/Content", auth=auth, timeout=15.0
    )
    existing_names: set[str] = set()
    if existing_tpl.status_code == 200:
        for item in existing_tpl.json().get("contents", []):
            name = str(item.get("friendly_name") or "")
            existing_names.add(name)
            print(f"  Template: {name} sid={item.get('sid')}")

    if args.create_templates:
        for tpl in QUICK_REPLY_TEMPLATES:
            if tpl["friendly_name"] in existing_names:
                print(f"  Skipping existing template: {tpl['friendly_name']}")
                continue
            r = httpx.post(
                "https://content.twilio.com/v1/Content",
                auth=auth,
                json=tpl,
                timeout=15.0,
            )
            if r.status_code < 300:
                print(f"  Created {tpl['friendly_name']} sid={r.json().get('sid')}")
            else:
                err = r.json() if "json" in r.headers.get("content-type", "") else {}
                print(
                    f"  Failed {tpl['friendly_name']}: HTTP={r.status_code} "
                    f"code={err.get('code')} msg={err.get('message', '')[:120]}"
                )

    print(
        "\nNOTE: Custom 'Crop Advisor' WhatsApp display name/logo requires Twilio upgrade + "
        "Meta Business Manager Self Sign-up in Twilio Console -> Messaging -> Senders -> "
        "WhatsApp Senders."
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
