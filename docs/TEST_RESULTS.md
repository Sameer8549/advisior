# Verification Results

- **Generated at**: `2026-12-10T01:46:32+05:30`
- **Overall**: **NOT READY**
- **Python**: `3.11.9`

| Check | Status | Duration (s) | Details |
| --- | --- | ---: | --- |
| ruff check | PASS | 0.11 | All checks passed! |
| ruff format | PASS | 0.09 | 26 files already formatted |
| pip-audit | PASS | 71.02 | No known vulnerabilities found |
| backend pytest (unit) | PASS | 8.22 | 38 passed, 5 deselected, 1 warning in 6.39s |
| backend pytest (live) | PARTIAL | 16.62 | Skipped live tests detected: 4 passed, 1 skipped, 38 deselected, 1 warning in 14.05s |
| pnpm audit | PASS | 1.44 | No known vulnerabilities found |
| frontend tsc | FAIL | 7.31 | src/App.tsx(743,77): error TS2550: Property 'replaceAll' does not exist on type 'string'. Do you need to change your target library? Try changing the 'lib' compiler option to 'es2021' or later. |
| frontend vitest | BLOCKED | 0.00 | Vitest not installed/configured yet |
| frontend build | PASS | 3.52 | vite build succeeded |
| playwright | BLOCKED | 0.00 | Playwright config/tests not configured yet |
| lighthouse | BLOCKED | 0.00 | lighthouse CLI not installed yet |
