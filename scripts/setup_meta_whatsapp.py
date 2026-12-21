"""Configure and inspect Meta WhatsApp Cloud API webhooks via the Graph API.

Reads credentials strictly from process environment or gitignored env files
(`backend/.env.whatsapp.local` then `backend/.env`) and NEVER prints secrets,
tokens, app secrets, or verify tokens.

Usage:
    backend/.venv/Scripts/python.exe scripts/setup_meta_whatsapp.py --status
    backend/.venv/Scripts/python.exe scripts/setup_meta_whatsapp.py --discover-waba
    backend/.venv/Scripts/python.exe scripts/setup_meta_whatsapp.py --configure-webhook --callback-url https://<host>.trycloudflare.com/v1/whatsapp/webhook
    backend/.venv/Scripts/python.exe scripts/setup_meta_whatsapp.py --subscribe-waba
    backend/.venv/Scripts/python.exe scripts/setup_meta_whatsapp.py --all --callback-url https://<host>.trycloudflare.com/v1/whatsapp/webhook

Optional flags:
    --app-id <id>        (or env WHATSAPP_META_APP_ID)
    --waba-id <id>       (or env WHATSAPP_META_WABA_ID)
    --env-file <path>    (override env file lookup)
    --dry-run            (validate inputs and print planned Graph API calls without sending)
"""

from __future__ import annotations

import argparse
import os
import re
import sys
from pathlib import Path
from urllib.parse import urlparse

import httpx

REPO_ROOT = Path(__file__).resolve().parents[1]
DEFAULT_ENV_FILES = (
    REPO_ROOT / "backend" / ".env.whatsapp.local",
    REPO_ROOT / "backend" / ".env",
)
WEBHOOK_PATH = "/v1/whatsapp/webhook"
GRAPH_BASE = "https://graph.facebook.com"


def _parse_env_file(path: Path) -> dict[str, str]:
    values: dict[str, str] = {}
    if not path.is_file():
        return values
    for raw_line in path.read_text(encoding="utf-8").splitlines():
        line = raw_line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        k, v = line.split("=", 1)
        val = v.strip()
        if len(val) >= 2 and val[0] == val[-1] and val[0] in {"'", '"'}:
            val = val[1:-1]
        values[k.strip()] = val
    return values


def _load_config(env_file: Path | None) -> dict[str, str]:
    merged: dict[str, str] = {}
    files = (env_file,) if env_file is not None else tuple(reversed(DEFAULT_ENV_FILES))
    for path in files:
        merged.update(_parse_env_file(path))
    for key in (
        "WHATSAPP_META_GRAPH_VERSION",
        "WHATSAPP_META_APP_ID",
        "WHATSAPP_META_APP_SECRET",
        "WHATSAPP_META_ACCESS_TOKEN",
        "WHATSAPP_META_PHONE_NUMBER_ID",
        "WHATSAPP_META_WABA_ID",
        "WHATSAPP_META_VERIFY_TOKEN",
    ):
        env_val = os.environ.get(key)
        if env_val:
            merged[key] = env_val.strip()
    return merged


def _redact(text: str, secrets_list: list[str]) -> str:
    out = text
    for s in secrets_list:
        if s and len(s) >= 6:
            out = out.replace(s, "[REDACTED]")
    out = re.sub(r"EAA[A-Za-z0-9_-]{12,}", "[REDACTED_TOKEN]", out)
    return out


def _print_graph_error(
    label: str, resp: httpx.Response, secrets_list: list[str]
) -> None:
    try:
        payload = resp.json()
        err = payload.get("error") if isinstance(payload, dict) else None
    except ValueError:
        err = None
    if isinstance(err, dict):
        code = err.get("code")
        subcode = err.get("error_subcode")
        etype = err.get("type")
        msg = _redact(str(err.get("message") or ""), secrets_list)
        print(
            f"{label}: HTTP {resp.status_code} (type={etype}, code={code}, subcode={subcode}): {msg}"
        )
    else:
        print(f"{label}: HTTP {resp.status_code}")


def _validate_callback_url(raw_url: str) -> str:
    parsed = urlparse(raw_url.strip())
    if parsed.scheme != "https" or not parsed.netloc:
        raise ValueError("Callback URL must be an https:// URL.")
    if parsed.path != WEBHOOK_PATH:
        raise ValueError(
            f"Callback URL path must be exactly {WEBHOOK_PATH} (got {parsed.path!r})."
        )
    return f"https://{parsed.netloc}{parsed.path}"


def _discover_waba_ids(
    client: httpx.Client,
    graph_version: str,
    access_token: str,
    app_token: str | None,
    secrets_list: list[str],
) -> list[str]:
    if not app_token:
        print(
            "Discover WABA: skipped (requires WHATSAPP_META_APP_ID and WHATSAPP_META_APP_SECRET)."
        )
        return []
    resp = client.get(
        f"{GRAPH_BASE}/{graph_version}/debug_token",
        params={"input_token": access_token},
        headers={"Authorization": f"Bearer {app_token}"},
    )
    if resp.status_code != 200:
        _print_graph_error("Discover WABA", resp, secrets_list)
        return []
    data = resp.json().get("data") or {}
    print(
        f"Token check: is_valid={data.get('is_valid')} type={data.get('type')} "
        f"app_id={data.get('app_id')} expires_at={data.get('expires_at')}"
    )
    waba_ids: list[str] = []
    for scope in data.get("granular_scopes") or []:
        if scope.get("scope") in {
            "whatsapp_business_management",
            "whatsapp_business_messaging",
        }:
            for tid in scope.get("target_ids") or []:
                s = str(tid)
                if s and s not in waba_ids:
                    waba_ids.append(s)
    if waba_ids:
        print(f"Discovered WABA IDs: {', '.join(waba_ids)}")
    else:
        print(
            "Discovered WABA IDs: none in granular_scopes (pass --waba-id explicitly)."
        )
    return waba_ids


def _print_env_presence(cfg: dict[str, str], app_id: str, waba_id: str) -> None:
    print("Config presence check (values never printed):")
    for label, val in (
        (
            "WHATSAPP_META_GRAPH_VERSION",
            cfg.get("WHATSAPP_META_GRAPH_VERSION") or "v21.0",
        ),
        ("WHATSAPP_META_APP_ID (--app-id)", app_id),
        ("WHATSAPP_META_APP_SECRET", cfg.get("WHATSAPP_META_APP_SECRET", "")),
        ("WHATSAPP_META_ACCESS_TOKEN", cfg.get("WHATSAPP_META_ACCESS_TOKEN", "")),
        ("WHATSAPP_META_PHONE_NUMBER_ID", cfg.get("WHATSAPP_META_PHONE_NUMBER_ID", "")),
        ("WHATSAPP_META_WABA_ID (--waba-id)", waba_id),
        ("WHATSAPP_META_VERIFY_TOKEN", cfg.get("WHATSAPP_META_VERIFY_TOKEN", "")),
    ):
        print(f"  {label}: {'PRESENT' if val else 'MISSING'}")


def _check_status(
    client: httpx.Client,
    graph_version: str,
    access_token: str,
    app_token: str | None,
    phone_id: str,
    app_id: str,
    waba_id: str,
    secrets_list: list[str],
) -> int:
    rc = 0
    if phone_id and access_token:
        resp = client.get(
            f"{GRAPH_BASE}/{graph_version}/{phone_id}",
            params={
                "fields": (
                    "id,display_phone_number,verified_name,quality_rating,"
                    "code_verification_status,platform_type"
                )
            },
            headers={"Authorization": f"Bearer {access_token}"},
        )
        if resp.status_code == 200:
            p = resp.json()
            print(
                f"Phone number: HTTP 200 id={p.get('id')} verified_name={p.get('verified_name')!r} "
                f"quality={p.get('quality_rating')} status={p.get('code_verification_status')} "
                f"platform={p.get('platform_type')}"
            )
        else:
            _print_graph_error("Phone number", resp, secrets_list)
            rc = 1
    else:
        print(
            "Phone number: skipped (missing WHATSAPP_META_PHONE_NUMBER_ID or ACCESS_TOKEN)."
        )

    if app_id and app_token:
        resp = client.get(
            f"{GRAPH_BASE}/{graph_version}/{app_id}/subscriptions",
            headers={"Authorization": f"Bearer {app_token}"},
        )
        if resp.status_code == 200:
            subs = resp.json().get("data") or []
            wa_subs = [
                s for s in subs if s.get("object") == "whatsapp_business_account"
            ]
            print(
                f"App subscriptions: HTTP 200 (whatsapp_business_account count={len(wa_subs)})"
            )
            for sub in wa_subs:
                fields = [
                    f.get("name")
                    for f in (sub.get("fields") or [])
                    if isinstance(f, dict)
                ]
                print(
                    f"  active={sub.get('active')} callback_url={sub.get('callback_url')!r} "
                    f"fields={fields}"
                )
        else:
            _print_graph_error("App subscriptions", resp, secrets_list)
            rc = 1
    else:
        print(
            "App subscriptions: skipped (missing --app-id or WHATSAPP_META_APP_SECRET)."
        )

    if waba_id and access_token:
        resp = client.get(
            f"{GRAPH_BASE}/{graph_version}/{waba_id}/subscribed_apps",
            headers={"Authorization": f"Bearer {access_token}"},
        )
        if resp.status_code == 200:
            apps = resp.json().get("data") or []
            print(f"WABA subscribed_apps: HTTP 200 (count={len(apps)})")
            for item in apps:
                biz = item.get("whatsapp_business_api_data") or {}
                print(f"  app_id={biz.get('id')} name={biz.get('name')!r}")
        else:
            _print_graph_error("WABA subscribed_apps", resp, secrets_list)
            rc = 1
    else:
        print("WABA subscribed_apps: skipped (missing --waba-id or ACCESS_TOKEN).")
    return rc


def main() -> int:
    parser = argparse.ArgumentParser(
        description="Configure Meta WhatsApp Cloud API via Graph API."
    )
    parser.add_argument(
        "--env-file", type=Path, default=None, help="Explicit env file path."
    )
    parser.add_argument(
        "--app-id", default="", help="Meta App ID (or WHATSAPP_META_APP_ID)."
    )
    parser.add_argument("--waba-id", default="", help="WhatsApp Business Account ID.")
    parser.add_argument(
        "--callback-url",
        default="",
        help="HTTPS webhook URL ending in /v1/whatsapp/webhook.",
    )
    parser.add_argument(
        "--status",
        action="store_true",
        help="Inspect phone, app webhook, and WABA subscriptions.",
    )
    parser.add_argument(
        "--discover-waba",
        action="store_true",
        help="Inspect token metadata & discover WABA IDs.",
    )
    parser.add_argument(
        "--configure-webhook",
        action="store_true",
        help="POST /{app_id}/subscriptions for messages.",
    )
    parser.add_argument(
        "--subscribe-waba", action="store_true", help="POST /{waba_id}/subscribed_apps."
    )
    parser.add_argument(
        "--all",
        action="store_true",
        help="Discover WABA (if missing), configure webhook, subscribe WABA, then show status.",
    )
    parser.add_argument(
        "--dry-run",
        action="store_true",
        help="Validate and show planned calls without sending.",
    )
    args = parser.parse_args()

    if not any(
        (
            args.status,
            args.discover_waba,
            args.configure_webhook,
            args.subscribe_waba,
            args.all,
        )
    ):
        args.status = True

    cfg = _load_config(args.env_file)
    graph_version = cfg.get("WHATSAPP_META_GRAPH_VERSION") or "v21.0"
    app_id = (args.app_id or cfg.get("WHATSAPP_META_APP_ID", "")).strip()
    app_secret = cfg.get("WHATSAPP_META_APP_SECRET", "").strip()
    access_token = cfg.get("WHATSAPP_META_ACCESS_TOKEN", "").strip()
    phone_id = cfg.get("WHATSAPP_META_PHONE_NUMBER_ID", "").strip()
    waba_id = (args.waba_id or cfg.get("WHATSAPP_META_WABA_ID", "")).strip()
    verify_token = cfg.get("WHATSAPP_META_VERIFY_TOKEN", "").strip()
    app_token = f"{app_id}|{app_secret}" if (app_id and app_secret) else None
    secrets_list = [app_secret, access_token, verify_token, app_token or ""]

    _print_env_presence(cfg, app_id, waba_id)

    callback_url = ""
    if args.configure_webhook or args.all:
        if not args.callback_url:
            print("ERROR: --callback-url is required for --configure-webhook / --all.")
            return 2
        try:
            callback_url = _validate_callback_url(args.callback_url)
        except ValueError as exc:
            print(f"ERROR: {exc}")
            return 2

    if args.dry_run:
        print("\nDry run — planned Graph API calls (nothing sent):")
        if args.discover_waba or (args.all and not waba_id):
            print(
                f"  GET  {GRAPH_BASE}/{graph_version}/debug_token (Bearer <app_id>|<app_secret>)"
            )
        if args.configure_webhook or args.all:
            print(
                f"  POST {GRAPH_BASE}/{graph_version}/{app_id or '<APP_ID>'}/subscriptions "
                f"(object=whatsapp_business_account, fields=messages, callback_url={callback_url}, "
                "verify_token=[REDACTED])"
            )
        if args.subscribe_waba or args.all:
            print(
                f"  POST {GRAPH_BASE}/{graph_version}/{waba_id or '<WABA_ID>'}/subscribed_apps "
                "(Bearer <ACCESS_TOKEN>)"
            )
        if args.status or args.all:
            print(
                f"  GET  {GRAPH_BASE}/{graph_version}/{phone_id or '<PHONE_NUMBER_ID>'}"
            )
            print(
                f"  GET  {GRAPH_BASE}/{graph_version}/{app_id or '<APP_ID>'}/subscriptions"
            )
            print(
                f"  GET  {GRAPH_BASE}/{graph_version}/{waba_id or '<WABA_ID>'}/subscribed_apps"
            )
        return 0

    exit_code = 0
    with httpx.Client(timeout=20.0) as client:
        if args.discover_waba or (args.all and not waba_id):
            if not access_token:
                print("ERROR: Missing WHATSAPP_META_ACCESS_TOKEN.")
                return 1
            discovered = _discover_waba_ids(
                client, graph_version, access_token, app_token, secrets_list
            )
            if not waba_id and len(discovered) == 1:
                waba_id = discovered[0]
            elif (
                not waba_id
                and len(discovered) > 1
                and (args.subscribe_waba or args.all)
            ):
                print("Multiple WABA IDs found; re-run with --waba-id <id>.")
                return 1

        if args.configure_webhook or args.all:
            if not (app_id and app_token and verify_token):
                print(
                    "ERROR: --configure-webhook requires WHATSAPP_META_APP_ID (--app-id), "
                    "WHATSAPP_META_APP_SECRET, and WHATSAPP_META_VERIFY_TOKEN."
                )
                return 1
            resp = client.post(
                f"{GRAPH_BASE}/{graph_version}/{app_id}/subscriptions",
                headers={"Authorization": f"Bearer {app_token}"},
                data={
                    "object": "whatsapp_business_account",
                    "callback_url": callback_url,
                    "verify_token": verify_token,
                    "fields": "messages",
                },
            )
            if resp.status_code == 200 and resp.json().get("success") is True:
                print(
                    f"Configure webhook: SUCCESS (callback_url={callback_url}, fields=['messages'])"
                )
            else:
                _print_graph_error("Configure webhook", resp, secrets_list)
                print(
                    "Hint: ensure backend (127.0.0.1:8000) and `node scripts/wa_tunnel.mjs` "
                    "are BOTH running BEFORE calling --configure-webhook."
                )
                return 1

        if args.subscribe_waba or args.all:
            if not (waba_id and access_token):
                print(
                    "ERROR: --subscribe-waba requires --waba-id (or WHATSAPP_META_WABA_ID) and WHATSAPP_META_ACCESS_TOKEN."
                )
                return 1
            resp = client.post(
                f"{GRAPH_BASE}/{graph_version}/{waba_id}/subscribed_apps",
                headers={"Authorization": f"Bearer {access_token}"},
            )
            if resp.status_code == 200 and resp.json().get("success") is True:
                print(f"Subscribe WABA ({waba_id}): SUCCESS")
            else:
                _print_graph_error(f"Subscribe WABA ({waba_id})", resp, secrets_list)
                exit_code = 1

        if args.status or args.all:
            rc = _check_status(
                client,
                graph_version,
                access_token,
                app_token,
                phone_id,
                app_id,
                waba_id,
                secrets_list,
            )
            exit_code = exit_code or rc

    return exit_code


if __name__ == "__main__":
    sys.exit(main())
