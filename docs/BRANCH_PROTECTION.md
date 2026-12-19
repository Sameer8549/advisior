# Branch Protection & Repository Settings

These settings **must be enabled manually** in GitHub UI (**Settings → Branches / Code security**).

## 1. Branch Protection Rule for `main`

1. Go to **Settings → Branches → Add branch protection rule** (or **Rules → Rulesets**).
2. Branch name pattern: `main`.
3. Enable:
   - **Require a pull request before merging**
     - Required approvals: **1**
     - **Dismiss stale pull request approvals when new commits are pushed**
     - **Require review from Code Owners** (reads `.github/CODEOWNERS`)
   - **Require status checks to pass before merging**
     - **Require branches to be up to date before merging**
     - Select required checks once CI runs once on `main`:
       - `Secret Scan & Repo Guards`
       - `Backend (ruff, pytest, pip-audit, OpenAPI drift)`
       - `Frontend (tsc, Vitest, build, pnpm audit)`
       - `Playwright E2E (mocked providers, Chromium & WebKit)`
       - `Lighthouse CI Budgets`
   - **Require conversation resolution before merging**
   - **Require linear history**
   - **Do not allow bypassing the above settings**
   - Leave **Allow force pushes** and **Allow deletions** **OFF**.

## 2. Code Security & Secret Scanning

Under **Settings → Code security**:
- **Secret scanning:** ON
- **Push protection:** ON (blocks commits containing provider keys/tokens)
- **Dependabot alerts:** ON
- **Dependabot security updates:** ON (pairs with `.github/dependabot.yml`)

## 3. Repository Secrets (Only for `nightly-live.yml`)

Under **Settings → Secrets and variables → Actions**, add:
- `SARVAM_API_KEY`
- `GNANI_API_KEY`
- `GROQ_API_KEY`
- `DATA_GOV_IN_API_KEY`

> Never commit secrets into the repository and never expose nightly live secrets to fork PRs.
> **No deploy workflows exist** in `.github/workflows/` per `AGENTS.md` §6.
