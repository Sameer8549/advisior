# Verification Results

- **Generated at**: `2026-12-10T05:15:26+05:30`
- **Overall**: **NOT READY**
- **Python**: `3.11.9`

| Check | Status | Duration (s) | Details |
| --- | --- | ---: | --- |
| language scope | PASS | 0.34 | OK: strict 5-language scope (en, kn, hi, te, ta) verified. |
| ruff check | PASS | 0.11 | All checks passed! |
| ruff format | PASS | 0.09 | 42 files already formatted |
| pip-audit | PASS | 107.76 | No known vulnerabilities found |
| backend pytest (unit) | PASS | 21.58 | 62 passed, 15 deselected, 1 warning in 19.59s |
| backend pytest (live) | PASS | 75.69 | 15 passed, 62 deselected, 1 warning in 73.88s (0:01:13) |
| pnpm audit | PASS | 1.77 | No known vulnerabilities found |
| frontend tsc | PASS | 7.73 | Typecheck passed (0 errors) |
| frontend vitest | BLOCKED | 0.00 | Vitest not installed/configured yet |
| frontend build | PASS | 3.22 | vite build succeeded |
| playwright | BLOCKED | 0.00 | Playwright config/tests not configured yet |
| lighthouse | BLOCKED | 0.00 | lighthouse CLI not installed yet |
