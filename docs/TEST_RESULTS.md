# Verification Results

- **Generated at**: `2026-12-12T14:08:38+05:30`
- **Overall**: **NOT READY**
- **Python**: `3.11.9`

| Check | Status | Duration (s) | Details |
| --- | --- | ---: | --- |
| language scope | PASS | 0.81 | OK: strict 5-language scope (en, kn, hi, te, ta) verified. |
| openapi types | PASS | 9.14 | Using SQLiteStorageAdapter without verified persistent store (ephemeral disk risk on AppSail). |
| no simulation | PASS | 0.42 | OK: no simulation patterns found; synced crops/reasons verified; API paths verified against 28 OpenAPI endpoints. |
| ruff check | PASS | 0.16 | All checks passed! |
| ruff format | PASS | 0.11 | 66 files already formatted |
| pip-audit | PASS | 118.89 | No known vulnerabilities found |
| backend pytest (unit) | PASS | 38.67 | 102 passed, 19 deselected, 1 warning in 34.71s |
| backend pytest (live) | FAIL | 123.38 | 2 failed, 17 passed, 102 deselected, 1 warning in 121.31s (0:02:01) |
| pnpm audit | PASS | 1.88 | No known vulnerabilities found |
| frontend tsc | PASS | 9.52 | Typecheck passed (0 errors) |
| frontend vitest | PASS | 10.00 | [2m   Duration [22m 7.73s[2m (environment 69%, setup 24%, tests 3%, import 1%, transform 1%, worker 1%)[22m |
| frontend build | PASS | 3.09 | vite build succeeded |
| playwright (chromium) | FAIL | 248.73 | 17 passed (4.1m) |
| playwright (firefox) | FAIL | 329.53 | 16 passed (5.4m) |
| playwright (webkit) | FAIL | 388.98 | 14 passed (6.4m) |
| lighthouse | PASS | 22.31 | performance=96, accessibility=100, best-practices=100, seo=91 |
