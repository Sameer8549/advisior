# Verification Results

- **Generated at**: `2026-12-14T19:06:02+05:30`
- **Overall**: **NOT READY**
- **Python**: `3.11.9`

| Check | Status | Duration (s) | Details |
| --- | --- | ---: | --- |
| language scope | PASS | 0.31 | OK: strict 5-language scope (en, kn, hi, te, ta) verified. |
| openapi types | PASS | 8.16 | Using SQLiteStorageAdapter without verified persistent store (ephemeral disk risk on AppSail). |
| no simulation | PASS | 0.44 | OK: no simulation patterns found; synced crops/reasons verified; API paths verified against 28 OpenAPI endpoints. |
| ruff check | FAIL | 0.16 | E501 Line too long (116 > 110) |
| ruff format | FAIL | 0.14 | unformatted: File would be reformatted |
| pip-audit | PASS | 150.11 | No known vulnerabilities found |
| backend pytest (unit) | PASS | 43.22 | 111 passed, 19 deselected, 1 warning in 40.75s |
| backend pytest (live) | PASS | 100.30 | 19 passed, 111 deselected, 1 warning in 98.44s (0:01:38) |
| pnpm audit | PASS | 2.61 | No known vulnerabilities found |
| frontend tsc | PASS | 11.20 | Typecheck passed (0 errors) |
| frontend vitest | PASS | 15.56 | [2m            [22m [2mlearn more: https://vitest.dev/guide/improving-performance#test-environments[22m |
| frontend build | PASS | 3.22 | vite build succeeded |
| playwright (chromium) | PASS | 448.19 | 34 passed (7.4m) |
| playwright (firefox) | FAIL | 478.16 | 31 passed (7.9m) |
| playwright (webkit) | FAIL | 615.89 | 30 passed (10.2m) |
| lighthouse | PASS | 28.39 | performance=91, accessibility=100, best-practices=100, seo=91 |
