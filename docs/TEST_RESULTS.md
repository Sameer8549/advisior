# Verification Results

- **Generated at**: `2026-12-14T22:24:28+05:30`
- **Overall**: **NOT READY**
- **Python**: `3.11.9`

| Check | Status | Duration (s) | Details |
| --- | --- | ---: | --- |
| language scope | PASS | 0.58 | OK: strict 5-language scope (en, kn, hi, te, ta) verified. |
| openapi types | PASS | 24.88 | Using SQLiteStorageAdapter without verified persistent store (ephemeral disk risk on AppSail). |
| no simulation | PASS | 0.61 | OK: no simulation patterns found; synced crops/reasons verified; API paths verified against 29 OpenAPI endpoints. |
| ruff check | PASS | 0.31 | All checks passed! |
| ruff format | PASS | 0.11 | 72 files already formatted |
| pip-audit | PASS | 119.45 | No known vulnerabilities found |
| backend pytest (unit) | PASS | 64.81 | 117 passed, 20 deselected, 1 warning in 62.21s (0:01:02) |
| backend pytest (live) | FAIL | 161.53 | 1 failed, 19 passed, 117 deselected, 1 warning in 158.76s (0:02:38) |
| pnpm audit | PASS | 2.97 | No known vulnerabilities found |
| frontend tsc | PASS | 15.86 | Typecheck passed (0 errors) |
| frontend vitest | PASS | 21.33 | Not implemented: HTMLCanvasElement's getContext() method: without installing the @napi-rs/canvas npm package |
| frontend build | PASS | 4.48 | vite build succeeded |
| playwright (chromium) | FAIL | 1187.64 | Timed out after 720s |
| playwright (firefox) | FAIL | 476.26 | 29 passed (7.9m) |
| playwright (webkit) | FAIL | 513.06 | 29 passed (8.5m) |
| lighthouse | PASS | 23.20 | performance=91, accessibility=100, best-practices=100, seo=91 |
