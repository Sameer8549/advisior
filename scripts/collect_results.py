"""Collect verification results across backend, frontend, E2E, and Lighthouse.

Writes docs/TEST_RESULTS.md and prints READY only when every required check is PASS.
Allowed statuses: PASS, FAIL, PARTIAL, BLOCKED.
"""

from __future__ import annotations

import json
import os
import re
import shutil
import socket
import subprocess
import sys
import time
import urllib.error
import urllib.request
from dataclasses import dataclass
from datetime import UTC, datetime
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent
BACKEND_DIR = REPO_ROOT / "backend"
FRONTEND_DIR = REPO_ROOT / "frontend"
ML_DIR = REPO_ROOT / "ml"
SCRIPTS_DIR = REPO_ROOT / "scripts"
DOCS_DIR = REPO_ROOT / "docs"
RESULTS_PATH = DOCS_DIR / "TEST_RESULTS.md"

VALID_STATUSES = {"PASS", "FAIL", "PARTIAL", "BLOCKED"}


@dataclass
class CheckResult:
    name: str
    status: str
    duration_s: float
    summary: str
    output: str = ""

    def __post_init__(self) -> None:
        if self.status not in VALID_STATUSES:
            raise ValueError(f"Invalid status {self.status!r} for {self.name}")


def venv_exe(name: str) -> str | None:
    """Resolve an executable inside backend/.venv first, then PATH."""
    candidates = [
        BACKEND_DIR / ".venv" / "Scripts" / f"{name}.exe",
        BACKEND_DIR / ".venv" / "Scripts" / name,
        BACKEND_DIR / ".venv" / "bin" / name,
    ]
    for candidate in candidates:
        if candidate.is_file():
            return str(candidate)
    return shutil.which(name)


def run_cmd(
    cmd: list[str],
    cwd: Path = REPO_ROOT,
    timeout_s: int = 300,
    env: dict[str, str] | None = None,
) -> tuple[int, str, float]:
    """Run a command and return (returncode, combined_output, duration_s)."""
    start = time.monotonic()
    merged_env = os.environ.copy()
    if env:
        merged_env.update(env)
    try:
        proc = subprocess.run(
            cmd,
            cwd=str(cwd),
            env=merged_env,
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
            timeout=timeout_s,
            check=False,
        )
        elapsed = time.monotonic() - start
        combined = (proc.stdout or "") + ("\n" + proc.stderr if proc.stderr else "")
        return proc.returncode, combined.strip(), elapsed
    except subprocess.TimeoutExpired as exc:
        elapsed = time.monotonic() - start
        out_str = (
            exc.stdout.decode("utf-8", "replace")
            if isinstance(exc.stdout, bytes)
            else (exc.stdout or "")
        )
        err_str = (
            exc.stderr.decode("utf-8", "replace")
            if isinstance(exc.stderr, bytes)
            else (exc.stderr or "")
        )
        combined = (
            out_str + "\n" + err_str + f"\nTimed out after {timeout_s}s"
        ).strip()
        return 124, combined, elapsed


def find_free_port(preferred: int) -> int:
    """Return preferred port if free, otherwise an ephemeral free port."""
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as sock:
        try:
            sock.bind(("127.0.0.1", preferred))
            return preferred
        except OSError:
            pass
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as sock:
        sock.bind(("127.0.0.1", 0))
        return int(sock.getsockname()[1])


def wait_for_http(url: str, timeout_s: float = 30.0) -> bool:
    """Poll an HTTP endpoint until it responds or timeout expires."""
    deadline = time.monotonic() + timeout_s
    while time.monotonic() < deadline:
        try:
            with urllib.request.urlopen(url, timeout=2) as resp:
                if resp.status < 500:
                    return True
        except (urllib.error.URLError, TimeoutError, OSError):
            time.sleep(0.4)
    return False


def stop_process(proc: subprocess.Popen[str] | None) -> None:
    """Terminate a spawned subprocess cleanly."""
    if proc is None or proc.poll() is not None:
        return
    proc.terminate()
    try:
        proc.wait(timeout=8)
    except subprocess.TimeoutExpired:
        proc.kill()
        proc.wait(timeout=5)


def check_ruff(subcommand: list[str], label: str) -> CheckResult:
    ruff_bin = venv_exe("ruff")
    if not ruff_bin:
        return CheckResult(
            label, "BLOCKED", 0.0, "ruff executable not found in backend/.venv or PATH"
        )
    py_files = (
        list(BACKEND_DIR.rglob("*.py"))
        + list(ML_DIR.rglob("*.py"))
        + list(SCRIPTS_DIR.rglob("*.py"))
    )
    py_files = [p for p in py_files if ".venv" not in p.parts]
    if not py_files:
        return CheckResult(label, "BLOCKED", 0.0, "No Python files to lint")
    targets = [str(p) for p in py_files]
    rc, out, dur = run_cmd([ruff_bin, *subcommand, *targets])
    status = "PASS" if rc == 0 else "FAIL"
    first_line = out.splitlines()[0] if out else ("Clean" if rc == 0 else f"Exit {rc}")
    return CheckResult(label, status, dur, first_line, out)


def check_bootstrap_startup() -> CheckResult:
    """Start uvicorn app.bootstrap:app as a subprocess and assert GET /health 200 <= 2.0 s."""
    python_bin = venv_exe("python") or sys.executable
    port = find_free_port(9017)
    url = f"http://127.0.0.1:{port}/health"
    env = os.environ.copy()
    env["WHATSAPP_ENABLED"] = "false"
    start = time.monotonic()
    proc = subprocess.Popen(
        [
            python_bin,
            "-m",
            "uvicorn",
            "app.bootstrap:app",
            "--host",
            "127.0.0.1",
            "--port",
            str(port),
        ],
        cwd=str(BACKEND_DIR),
        env=env,
        stdout=subprocess.PIPE,
        stderr=subprocess.STDOUT,
        text=True,
        encoding="utf-8",
        errors="replace",
    )
    try:
        deadline = start + 2.0
        while time.monotonic() < deadline:
            try:
                with urllib.request.urlopen(url, timeout=0.5) as resp:
                    if resp.status == 200:
                        elapsed = time.monotonic() - start
                        return CheckResult(
                            "bootstrap startup (<2s)",
                            "PASS",
                            elapsed,
                            f"GET /health 200 in {elapsed:.3f}s (budget <= 2.0s)",
                        )
            except (urllib.error.URLError, TimeoutError, ConnectionError, OSError):
                time.sleep(0.05)
        elapsed = time.monotonic() - start
        return CheckResult(
            "bootstrap startup (<2s)",
            "FAIL",
            elapsed,
            f"GET /health did not return 200 within 2.0s (elapsed {elapsed:.3f}s)",
        )
    finally:
        stop_process(proc)


def check_network_and_quotas() -> CheckResult:
    py_bin = venv_exe("python") or sys.executable
    script = SCRIPTS_DIR / "check_network_and_quotas.py"
    if not script.is_file():
        return CheckResult(
            "network & quotas",
            "BLOCKED",
            0.0,
            "scripts/check_network_and_quotas.py missing",
        )
    rc, out, dur = run_cmd([py_bin, str(script)], timeout_s=60)
    try:
        data = json.loads(out)
        parts = []
        for k, v in data.items():
            if not isinstance(v, dict):
                continue
            tag = (
                "ok"
                if v.get("ok")
                else str(v.get("error") or v.get("status") or "fail")
            )
            if k == "groq" and v.get("remaining_requests") is not None:
                tag += f" (rem_req={v.get('remaining_requests')}, rem_tok={v.get('remaining_tokens')})"
            parts.append(f"{k}={tag}")
        summary = "; ".join(parts)
    except ValueError:
        summary = out.splitlines()[-1] if out else f"Exit {rc}"
    status = "PASS" if rc == 0 else "BLOCKED"
    return CheckResult("network & quotas", status, dur, summary, out)


def check_language_scope_script() -> CheckResult:
    py_bin = venv_exe("python") or sys.executable
    script = SCRIPTS_DIR / "check_language_scope.py"
    if not script.is_file():
        return CheckResult(
            "language scope", "BLOCKED", 0.0, "scripts/check_language_scope.py missing"
        )
    rc, out, dur = run_cmd([py_bin, str(script)])
    status = "PASS" if rc == 0 else "FAIL"
    summary = out.splitlines()[-1] if out else f"Exit {rc}"
    return CheckResult("language scope", status, dur, summary, out)


def check_openapi_types_drift() -> CheckResult:
    py_bin = venv_exe("python") or sys.executable
    script = SCRIPTS_DIR / "gen_openapi_types.py"
    if not script.is_file():
        return CheckResult(
            "openapi types", "BLOCKED", 0.0, "scripts/gen_openapi_types.py missing"
        )
    rc, out, dur = run_cmd([py_bin, str(script), "--check"])
    status = "PASS" if rc == 0 else "FAIL"
    summary = out.splitlines()[-1] if out else f"Exit {rc}"
    return CheckResult("openapi types", status, dur, summary, out)


def check_license_script() -> CheckResult:
    py_bin = venv_exe("python") or sys.executable
    script = SCRIPTS_DIR / "check_license.py"
    if not script.is_file():
        return CheckResult(
            "license", "BLOCKED", 0.0, "scripts/check_license.py missing"
        )
    rc, out, dur = run_cmd([py_bin, str(script)])
    status = "PASS" if rc == 0 else "FAIL"
    summary = out.splitlines()[-1] if out else f"Exit {rc}"
    return CheckResult("license", status, dur, summary, out)


def check_no_simulation_script() -> CheckResult:
    py_bin = venv_exe("python") or sys.executable
    script = SCRIPTS_DIR / "check_no_simulation.py"
    if not script.is_file():
        return CheckResult(
            "no simulation", "BLOCKED", 0.0, "scripts/check_no_simulation.py missing"
        )
    rc, out, dur = run_cmd([py_bin, str(script)])
    status = "PASS" if rc == 0 else "FAIL"
    summary = out.splitlines()[-1] if out else f"Exit {rc}"
    return CheckResult("no simulation", status, dur, summary, out)


def check_pip_audit() -> CheckResult:
    pip_audit_bin = venv_exe("pip-audit")
    req_file = BACKEND_DIR / "requirements.prod.txt"
    if not req_file.is_file():
        req_file = BACKEND_DIR / "requirements.txt"
    if not pip_audit_bin:
        return CheckResult(
            "pip-audit", "BLOCKED", 0.0, "pip-audit not found in backend/.venv"
        )
    if not req_file.is_file():
        return CheckResult(
            "pip-audit", "BLOCKED", 0.0, "backend/requirements.prod.txt missing"
        )
    rc, out, dur = run_cmd([pip_audit_bin, "-r", str(req_file)])
    if rc != 0 and "Failed to install packages" in out:
        rc2, out2, dur2 = run_cmd(
            [pip_audit_bin, "--no-deps", "--disable-pip", "-r", str(req_file)]
        )
        status = "PASS" if rc2 == 0 else "FAIL"
        summary = (
            "No known vulnerabilities found (--no-deps --disable-pip fallback)"
            if rc2 == 0
            else (out2.splitlines()[-1] if out2 else f"Exit {rc2}")
        )
        return CheckResult("pip-audit", status, dur + dur2, summary, out2)
    status = "PASS" if rc == 0 else "FAIL"
    summary = (
        "No known vulnerabilities found"
        if rc == 0
        else (out.splitlines()[-1] if out else f"Exit {rc}")
    )
    return CheckResult("pip-audit", status, dur, summary, out)


def parse_pytest_summary(output: str) -> str:
    for line in reversed(output.splitlines()):
        if any(
            tok in line
            for tok in ("passed", "failed", "skipped", "error", "no tests ran")
        ):
            return line.strip().strip("=")
    return "No summary line"


def check_pytest(marker: str, label: str, *, is_live: bool) -> CheckResult:
    py_bin = venv_exe("python") or sys.executable
    tests_dir = BACKEND_DIR / "tests"
    test_files = list(tests_dir.rglob("test_*.py")) if tests_dir.is_dir() else []
    if not test_files:
        return CheckResult(
            label, "BLOCKED", 0.0, "No backend test_*.py files present yet"
        )
    test_env = {"WHATSAPP_ENABLED": "false"}
    rc, out, dur = run_cmd(
        [py_bin, "-m", "pytest", str(tests_dir), "-m", marker, "-q"],
        env=test_env,
    )
    summary = parse_pytest_summary(out)
    if rc == 5:
        return CheckResult(
            label, "BLOCKED", dur, f"No tests collected for marker {marker!r}", out
        )
    if rc != 0:
        return CheckResult(label, "FAIL", dur, summary, out)
    if is_live and re.search(r"\b\d+\s+skipped\b", out):
        return CheckResult(
            label, "PARTIAL", dur, f"Skipped live tests detected: {summary}", out
        )
    return CheckResult(label, "PASS", dur, summary, out)


def read_frontend_pkg() -> dict:
    pkg_path = FRONTEND_DIR / "package.json"
    if not pkg_path.is_file():
        return {}
    return json.loads(pkg_path.read_text(encoding="utf-8"))


def check_pnpm_audit(pnpm_bin: str | None) -> CheckResult:
    if not pnpm_bin:
        return CheckResult(
            "pnpm audit", "BLOCKED", 0.0, "pnpm not found via shutil.which"
        )
    if not (FRONTEND_DIR / "pnpm-lock.yaml").is_file():
        return CheckResult(
            "pnpm audit", "BLOCKED", 0.0, "frontend/pnpm-lock.yaml missing"
        )
    rc, out, dur = run_cmd([pnpm_bin, "audit"], cwd=FRONTEND_DIR)
    status = "PASS" if rc == 0 else "FAIL"
    summary = out.splitlines()[-1] if out else f"Exit {rc}"
    return CheckResult("pnpm audit", status, dur, summary, out)


def check_tsc(pnpm_bin: str | None) -> CheckResult:
    if not pnpm_bin:
        return CheckResult(
            "frontend tsc", "BLOCKED", 0.0, "pnpm not found via shutil.which"
        )
    if not (FRONTEND_DIR / "tsconfig.json").is_file():
        return CheckResult(
            "frontend tsc", "BLOCKED", 0.0, "frontend/tsconfig.json missing"
        )
    rc, out, dur = run_cmd([pnpm_bin, "exec", "tsc", "--noEmit"], cwd=FRONTEND_DIR)
    status = "PASS" if rc == 0 else "FAIL"
    summary = (
        "Typecheck passed (0 errors)"
        if rc == 0
        else (out.splitlines()[0] if out else f"Exit {rc}")
    )
    return CheckResult("frontend tsc", status, dur, summary, out)


def check_vitest(pnpm_bin: str | None, pkg: dict) -> CheckResult:
    if not pnpm_bin:
        return CheckResult(
            "frontend vitest", "BLOCKED", 0.0, "pnpm not found via shutil.which"
        )
    deps = {**pkg.get("dependencies", {}), **pkg.get("devDependencies", {})}
    if "vitest" not in deps:
        return CheckResult(
            "frontend vitest", "BLOCKED", 0.0, "Vitest not installed/configured yet"
        )
    rc, out, dur = run_cmd([pnpm_bin, "exec", "vitest", "run"], cwd=FRONTEND_DIR)
    status = "PASS" if rc == 0 else "FAIL"
    summary = out.splitlines()[-1] if out else f"Exit {rc}"
    return CheckResult("frontend vitest", status, dur, summary, out)


def check_frontend_build(pnpm_bin: str | None) -> CheckResult:
    if not pnpm_bin:
        return CheckResult(
            "frontend build", "BLOCKED", 0.0, "pnpm not found via shutil.which"
        )
    rc, out, dur = run_cmd([pnpm_bin, "build"], cwd=FRONTEND_DIR)
    status = "PASS" if rc == 0 else "FAIL"
    summary = (
        "vite build succeeded"
        if rc == 0
        else (out.splitlines()[-1] if out else f"Exit {rc}")
    )
    return CheckResult("frontend build", status, dur, summary, out)


def start_servers(
    pnpm_bin: str | None,
) -> tuple[subprocess.Popen[str] | None, subprocess.Popen[str] | None, str | None]:
    """Start backend (if present) and vite preview (if dist exists)."""
    backend_proc: subprocess.Popen[str] | None = None
    preview_proc: subprocess.Popen[str] | None = None
    preview_url: str | None = None

    preview_port = find_free_port(4173)
    if pnpm_bin and (FRONTEND_DIR / "dist" / "index.html").is_file():
        preview_url = f"http://127.0.0.1:{preview_port}"
        preview_proc = subprocess.Popen(
            [
                pnpm_bin,
                "preview",
                "--host",
                "127.0.0.1",
                "--port",
                str(preview_port),
                "--strictPort",
            ],
            cwd=str(FRONTEND_DIR),
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
            text=True,
        )
        if not wait_for_http(preview_url, timeout_s=25.0):
            stop_process(preview_proc)
            preview_proc = None
            preview_url = None

    backend_main = BACKEND_DIR / "app" / "main.py"
    py_bin = venv_exe("python") or sys.executable
    if backend_main.is_file():
        backend_port = find_free_port(8000)
        backend_env = os.environ.copy()
        backend_env["FRONTEND_ORIGIN"] = (
            f"http://127.0.0.1:{preview_port},http://localhost:{preview_port},"
            "http://127.0.0.1:8443,http://localhost:8443"
        )
        backend_env.setdefault("RATE_LIMIT_MAX_REQUESTS", "600")
        backend_env["WHATSAPP_ENABLED"] = "false"
        backend_proc = subprocess.Popen(
            [
                py_bin,
                "-m",
                "uvicorn",
                "app.main:app",
                "--host",
                "127.0.0.1",
                "--port",
                str(backend_port),
            ],
            cwd=str(BACKEND_DIR),
            env=backend_env,
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
            text=True,
        )
        wait_for_http(f"http://127.0.0.1:{backend_port}/health", timeout_s=20.0)

    return backend_proc, preview_proc, preview_url


def check_playwright(
    pnpm_bin: str | None, preview_url: str | None
) -> list[CheckResult]:
    has_pw_config = any(
        (FRONTEND_DIR / name).is_file()
        for name in ("playwright.config.ts", "playwright.config.js")
    )
    if not has_pw_config:
        return [
            CheckResult(
                "playwright",
                "BLOCKED",
                0.0,
                "Playwright config/tests not configured yet",
            )
        ]
    if not pnpm_bin or not preview_url:
        return [
            CheckResult(
                "playwright", "BLOCKED", 0.0, "Frontend preview server unavailable"
            )
        ]

    results: list[CheckResult] = []
    for browser in ("chromium", "firefox", "webkit"):
        pw_env = {"PLAYWRIGHT_BASE_URL": preview_url}
        if browser == "firefox" and sys.platform == "win32":
            pw_env["MOZ_DISABLE_CONTENT_SANDBOX"] = "1"
        rc, out, dur = run_cmd(
            [pnpm_bin, "exec", "playwright", "test", f"--project={browser}"],
            cwd=FRONTEND_DIR,
            timeout_s=3600,
            env=pw_env,
        )
        status = "PASS" if rc == 0 else "FAIL"
        if status == "FAIL":
            fail_lines = [
                ln.strip()
                for ln in out.splitlines()
                if "[chromium]" in ln or "[firefox]" in ln or "[webkit]" in ln
            ]
            # Extract failed test titles if present after summary header
            tail_idx = next(
                (
                    i
                    for i, ln in enumerate(out.splitlines())
                    if "failed" in ln.lower() and "passed" not in ln.lower()
                ),
                None,
            )
            if tail_idx is not None:
                tail = [
                    ln.strip()
                    for ln in out.splitlines()[tail_idx : tail_idx + 8]
                    if ln.strip()
                ]
                summary = " | ".join(tail)[:400]
            elif fail_lines:
                summary = (
                    f"{out.splitlines()[-1]} | " + " ; ".join(fail_lines[-3:])[:300]
                )
            else:
                summary = out.splitlines()[-1] if out else f"Exit {rc}"
        else:
            summary = out.splitlines()[-1] if out else f"Exit {rc}"
        results.append(
            CheckResult(f"playwright ({browser})", status, dur, summary, out)
        )
    return results


def check_lighthouse(npx_bin: str | None, preview_url: str | None) -> CheckResult:
    if not preview_url:
        return CheckResult(
            "lighthouse", "BLOCKED", 0.0, "Frontend preview server unavailable"
        )
    if not npx_bin:
        return CheckResult(
            "lighthouse", "BLOCKED", 0.0, "npx not found via shutil.which"
        )
    lh_bin = shutil.which("lighthouse")
    local_lh = FRONTEND_DIR / "node_modules" / ".bin" / "lighthouse.cmd"
    if not lh_bin and not local_lh.is_file():
        return CheckResult(
            "lighthouse", "BLOCKED", 0.0, "lighthouse CLI not installed yet"
        )
    chrome_env: dict[str, str] = {}
    if not os.environ.get("CHROME_PATH"):
        pw_cache = Path.home() / "AppData" / "Local" / "ms-playwright"
        for cand in sorted(
            pw_cache.glob("chromium-*/chrome-win64/chrome.exe"), reverse=True
        ):
            if cand.is_file():
                chrome_env["CHROME_PATH"] = str(cand)
                break
    lh_dir = DOCS_DIR / "lighthouse"
    lh_dir.mkdir(parents=True, exist_ok=True)
    ts_slug = datetime.now(UTC).strftime("%Y%m%dT%H%M%SZ")
    sha_rc, sha_out, _ = run_cmd(["git", "rev-parse", "--short", "HEAD"])
    sha_slug = sha_out.strip() if sha_rc == 0 and sha_out.strip() else "unknown"
    out_json = lh_dir / f"{ts_slug}-{sha_slug}.json"
    rel_json = f"docs/lighthouse/{out_json.name}"
    try:
        lh_exec = str(local_lh) if local_lh.is_file() else (lh_bin or npx_bin)
        cmd = [
            lh_exec,
            preview_url,
            "--only-categories=performance,accessibility,best-practices,seo",
            "--output=json",
            f"--output-path={out_json}",
            "--chrome-flags=--headless --no-sandbox",
            "--quiet",
        ]
        rc, out, dur = run_cmd(
            cmd, cwd=FRONTEND_DIR, timeout_s=180, env=chrome_env or None
        )
        if rc != 0 or not out_json.is_file():
            return CheckResult(
                "lighthouse",
                "FAIL",
                dur,
                out.splitlines()[-1] if out else f"Exit {rc}",
                out,
            )
        data = json.loads(out_json.read_text(encoding="utf-8"))
        cats = data.get("categories", {})
        scores = {k: round((v.get("score") or 0) * 100) for k, v in cats.items()}
        summary = ", ".join(f"{k}={v}" for k, v in scores.items()) + f" ({rel_json})"
        required = ("performance", "accessibility", "best-practices", "seo")
        status = "PASS" if all(scores.get(cat, 0) >= 90 for cat in required) else "FAIL"
        return CheckResult(
            "lighthouse", status, dur, summary, out if status == "FAIL" else ""
        )
    except Exception as exc:  # noqa: BLE001
        return CheckResult("lighthouse", "FAIL", 0.0, str(exc), str(exc))


def write_report(results: list[CheckResult], ready: bool) -> None:
    DOCS_DIR.mkdir(parents=True, exist_ok=True)
    now_iso = datetime.now(UTC).astimezone().isoformat(timespec="seconds")
    overall = "READY" if ready else "NOT READY"
    lines = [
        "# Verification Results",
        "",
        f"- **Generated at**: `{now_iso}`",
        f"- **Overall**: **{overall}**",
        f"- **Python**: `{sys.version.split()[0]}`",
        "",
        "| Check | Status | Duration (s) | Details |",
        "| --- | --- | ---: | --- |",
    ]
    for r in results:
        safe_summary = r.summary.replace("|", "\\|").replace("\n", " ").strip()
        lines.append(f"| {r.name} | {r.status} | {r.duration_s:.2f} | {safe_summary} |")
    lines.append("")
    RESULTS_PATH.write_text("\n".join(lines), encoding="utf-8")


def main() -> int:
    pnpm_bin = shutil.which("pnpm")
    npx_bin = shutil.which("npx")
    pkg = read_frontend_pkg()

    results: list[CheckResult] = []
    checks = [
        check_network_and_quotas,
        check_bootstrap_startup,
        check_language_scope_script,
        check_license_script,
        check_openapi_types_drift,
        check_no_simulation_script,
        lambda: check_ruff(["check"], "ruff check"),
        lambda: check_ruff(["format", "--check"], "ruff format"),
        check_pip_audit,
        lambda: check_pytest("not live", "backend pytest (unit)", is_live=False),
        lambda: check_pytest("live", "backend pytest (live)", is_live=True),
        lambda: check_pnpm_audit(pnpm_bin),
        lambda: check_tsc(pnpm_bin),
        lambda: check_vitest(pnpm_bin, pkg),
        lambda: check_frontend_build(pnpm_bin),
    ]
    for fn in checks:
        res = fn()
        results.append(res)
        print(
            f"[{res.name}] {res.status} ({res.duration_s:.1f}s): {res.summary}",
            flush=True,
        )

    backend_proc: subprocess.Popen[str] | None = None
    preview_proc: subprocess.Popen[str] | None = None
    try:
        backend_proc, preview_proc, preview_url = start_servers(pnpm_bin)
        for res in check_playwright(pnpm_bin, preview_url):
            results.append(res)
            print(
                f"[{res.name}] {res.status} ({res.duration_s:.1f}s): {res.summary}",
                flush=True,
            )
        lh_res = check_lighthouse(npx_bin, preview_url)
        results.append(lh_res)
        print(
            f"[{lh_res.name}] {lh_res.status} ({lh_res.duration_s:.1f}s): {lh_res.summary}",
            flush=True,
        )
    finally:
        stop_process(preview_proc)
        stop_process(backend_proc)

    ready = all(r.status == "PASS" for r in results)
    write_report(results, ready)
    print("READY" if ready else "NOT READY")
    return 0 if ready else 1


if __name__ == "__main__":
    raise SystemExit(main())
