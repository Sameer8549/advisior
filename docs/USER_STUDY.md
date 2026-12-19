# Usability & Trust User Study Protocol (`n = 10–20`)

> **Ethics & Honesty Rule:** Never populate `docs/user_study/study_data_template.csv` with fabricated or test participants. Store **only anonymised participant codes (`P01..P20`)** — zero names, phone numbers, emails, exact village GPS, photos, or voice recordings.

---

## 1. Study Design

- **Target sample:** `10–20` participants (farmers preferred; otherwise students + relatives who actively farm).
- **Languages:** Choose each participant's preferred language from **`en`, `kn`, `hi`, `te`, `ta` only**.
- **Session length:** ~20–25 minutes per participant (1-on-1, quiet setting).
- **Devices:** Mid-range Android smartphone (primary) or laptop browser at mobile viewport (`390×844`).
- **Facilitator stance:** Read neutral prompts only; do **not** point to buttons or give hints until a participant asks to stop or hits the task timeout (`3 min`).

---

## 2. Step-by-Step Session Flow

1. **Welcome & Informed Consent (3 min):** Read or hand over `docs/user_study/consent_form_<lang>.md`. Obtain verbal or signed consent separately (do **not** link names to `P01..P20` data rows). Remind participant: *"You can stop anytime. This app is guidance only — not a substitute for KVK or agriculture officers."*
2. **Warm-up (1 min):** Record only `cohort` (`farmer` / `student_farming_family` / `student`), `language`, and `device_type`.
3. **5 Core Benchmark Tasks (12–15 min):** Start timer per task; record `success` (`1` = completed without help, `0` = failed/skipped) and `time_sec`.
   - **T1 (Language & Crop Finder):** Switch to your preferred language and find crop recommendations using **voice or tiles**.
   - **T2 (Optional Soil Test):** Locate the optional Soil Test step and either enter sample pH/NPK values or intentionally skip it.
   - **T3 (Explainability & Warning):** On the Results screen, name the #1 crop, open **Why this crop**, read one factor explaining why it fits, and identify one caution/warning.
   - **T4 (Ask & Helpline):** Open **Ask about this crop**, ask a farming/scheme question (e.g., PM-KISAN), identify a cited source, and locate the **Kisan Call Centre (`1800-180-1551`)**.
   - **T5 (Offline & Today):** Turn Airplane Mode on briefly to notice the offline indicator and cached data, then return to Home and point out Today's actions card.
4. **Questionnaire (5 min):** Administer `docs/user_study/questionnaire_<lang>.md`:
   - Standard **10-item System Usability Scale (SUS)** (`1 = Strongly disagree` to `5 = Strongly agree`)
   - **5-item Trust & Comprehension** scale (`1` to `5`)
5. **Debrief (2 min):** Ask *"What felt confusing?"* and *"What would you double-check with a local expert?"* Record non-identifying summary notes only (`notes_no_pii`).

---

## 3. Scoring & Statistical Analysis

Use the provided analysis script (rejects raw phone/email strings automatically):

```powershell
backend\.venv\Scripts\python.exe scripts\analyze_user_study.py `
  --input path\to\completed_anonymised_study.csv `
  --output docs\USER_STUDY_RESULTS.md
```

Computes:
- **Task success rate** per task with **95% Wilson score confidence interval**
- **Time on task:** median, mean, and IQR (seconds)
- **SUS score (`0–100`):** standard formula `2.5 * (sum(odd_i - 1) + sum(5 - even_i))`, reporting **mean, SD, and 95% Student-t confidence interval**
- **Trust & Comprehension:** mean & median per item and overall
- **Breakdown by language** (`en`, `kn`, `hi`, `te`, `ta`) and **cohort**

---

## 4. Files in `docs/user_study/`

- `consent_form_{en,kn,hi,te,ta}.md`
- `questionnaire_{en,kn,hi,te,ta}.md`
- `study_data_template.csv` *(headers only — zero fake rows)*
