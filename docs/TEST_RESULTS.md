# Verification Results

> **HISTORICAL SNAPSHOT (`2026-12-19T23:06:06+05:30`):** This file has **not** been regenerated on `HEAD`. Re-run `scripts/collect_results.py` on a clean commit before promoting to Production.

- **Generated at**: `2026-12-19T23:06:06+05:30`
- **Overall**: **NOT READY**
- **Python**: `3.11.9`

| Check | Status | Duration (s) | Details |
| --- | --- | ---: | --- |
| language scope | PASS | 0.31 | OK: strict 5-language scope (en, kn, hi, te, ta) verified. |
| openapi types | PASS | 12.12 | Using SQLiteStorageAdapter without verified persistent store (ephemeral disk risk on AppSail). |
| no simulation | PASS | 1.47 | OK: no simulation patterns found; synced crops/reasons verified; API paths verified against 44 OpenAPI endpoints. |
| ruff check | FAIL | 0.47 | RUF100 [*] Unused `noqa` directive (non-enabled: `E402`) |
| ruff format | FAIL | 0.22 | unformatted: File would be reformatted |
| pip-audit | FAIL | 139.47 | ERROR:pip_audit._cli:Failed to install packages: ['C:\\Users\\abdul\\AppData\\Local\\Temp\\tmp5wqeonqj\\Scripts\\python.exe', '-m', 'pip', 'install', '--no-input', '--keyring-provider=subprocess', '--dry-run', '--report', 'C:\\Users\\abdul\\AppData\\Local\\Temp\\tmpwpz954k9\\tmpjfiude5x', '-r', 'C:\\dev\\advisior\\backend\\requirements.prod.txt'] |
| backend pytest (unit) | FAIL | 119.31 | 2 failed, 190 passed, 29 deselected, 1 warning in 116.81s (0:01:56) |
| backend pytest (live) | FAIL | 50.53 | 28 failed, 1 passed, 192 deselected, 1 warning in 48.42s |
| pnpm audit | FAIL | 71.09 | at process.processTicksAndRejections (node:internal/process/task_queues:89:21) |
| frontend tsc | PASS | 16.25 | Typecheck passed (0 errors) |
| frontend vitest | PASS | 41.50 | This ensures that you're testing the behavior the user would see in the browser. Learn more at https://react.dev/link/wrap-tests-with-act |
| frontend build | PASS | 4.31 | vite build succeeded |
| playwright (chromium) | FAIL | 1169.30 | 37 passed (19.4m) |
| playwright (firefox) | FAIL | 672.81 | 34 passed (11.2m) |
| playwright (webkit) | FAIL | 622.31 | 34 passed (10.3m) |
| lighthouse | PASS | 23.73 | performance=99, accessibility=100, best-practices=100, seo=91 |
