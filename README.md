# Advisior (Crop Advisor)

A voice-first, multilingual Progressive Web App (PWA) giving Indian farmers deterministic crop advice, live weather and sowing windows, Agmarknet mandi prices and MSP, Soil Health Card extraction, government scheme guidance, and a grounded Ask-the-Advisor assistant.

> College mini-project (HKBK College of Engineering — ISE) engineered to be genuinely useful to real farmers, with real data provenance and strict safety guardrails.

## Repository Structure

```text
advisior/
├── AGENTS.md                  # Permanent engineering, data, privacy & safety rules
├── PROGRESS.md                # Phase 0–9 implementation tracker
├── README.md                  # Project overview and local Windows setup
├── .agents/workflows/         # Slash-command verification & live-check workflows
├── backend/
│   ├── app/                   # FastAPI backend, providers, deterministic crop rules
│   │   └── data/              # Rule tables and local SQLite cache (gitignored)
│   ├── tests/                 # Unit and budget-guarded live provider tests
│   │   └── fixtures/          # Local non-committed test fixtures (e.g., soil_card.jpg)
│   ├── .env.example           # Required environment variable names and defaults
│   └── requirements.txt       # Pinned Python dependencies for backend/.venv
├── docs/
│   ├── FEATURES.md            # Core product feature specifications
│   ├── PROVIDERS.md           # External API provider roles and official docs
│   └── TEST_RESULTS.md        # Machine-generated verification report (collect_results.py)
├── frontend/                  # React 19 + Vite 8 + Tailwind CSS v4 PWA
├── ml/
│   └── data/                  # ML dataset directory (Crop_recommendation.csv)
└── scripts/
    ├── setup_windows.ps1      # Idempotent Windows environment setup
    ├── verify_windows.ps1     # Windows wrapper for collect_results.py
    └── collect_results.py     # Runs all checks and generates docs/TEST_RESULTS.md
```

## Quick Start (Windows, Outside OneDrive)

1. Copy `backend/.env.example` to `backend/.env` and fill in your API keys (`SARVAM_API_KEY`, `GNANI_API_KEY`, `GROQ_API_KEY`, `DATA_GOV_IN_API_KEY`).
2. Run the idempotent setup script:
   ```powershell
   powershell -ExecutionPolicy Bypass -File scripts/setup_windows.ps1
   ```
3. Build the frontend:
   ```powershell
   cd frontend
   pnpm build
   ```
4. Run full verification:
   ```powershell
   powershell -ExecutionPolicy Bypass -File scripts/verify_windows.ps1
   ```

## Core Principles
- **Real, never simulated**: No mock or placeholder values in production code or UI; every live value shows its source and fetched-at timestamp or an explicit `"unavailable"` state.
- **Deterministic crop ranking**: LLMs never rank crops and never dispense dosing, medical, legal, loan, or price-prediction advice.
- **Privacy first**: Audio, soil card images, transcripts, and personal data are never stored or logged.
