# Agronomy Rules & Data Changelog

Every change to `backend/app/data/*.json` thresholds, weights, crop specifications, or approved expert review imports must bump `RULES_VERSION` and add an entry here.

## `2026.12.0-todo-verify` — 2026-12-19 (Baseline)
- Initial deterministic rule engine baseline:
  - Without soil test: `35% soil / 30% season / 20% rain / 15% water`
  - With soil test (`>= 2` sub-factors): `20% soil / 25% season / 15% rain / 10% water / 30% soil_test`
  - Season-risk ML pipeline shipped in display-only mode (`beats_baselines_both_loyo_and_ldgo=false`)
  - 8 crops (`rice`, `maize`, `ragi`, `jowar`, `cotton`, `tur`, `groundnut`, `sugarcane`)
  - **All unverified agronomy parameters remain marked `TODO-VERIFY` with `source` fields** pending formal sign-off by a qualified agronomist / agricultural university.
  - Approved human review badge stays hidden until a sign-off is recorded through `/v1/review/*` and imported via `scripts/import_reviewed_pack.py`.
