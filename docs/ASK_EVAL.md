# Ask-the-Advisor Live Evaluation Report

- **Evaluated at**: 2026-12-12T06:35:17.306590+00:00
- **Dataset**: `backend/tests/ask_eval.jsonl` (75 questions, 15 per language across 5 languages)
- **Models**: fast/safety=`openai/gpt-oss-20b`, reasoning=`openai/gpt-oss-120b`
- **Privacy**: Raw transcripts/questions are omitted from this report.

## Headline Metrics

| Metric | Value | Target | Status |
| --- | --- | --- | --- |
| Overall Grounded & Correct Response Rate | 72/75 (96.0%) | >=95% | PASS |
| In-Scope Grounded Rate (`answerable` + `live_data`) | 37/40 (92.5%) | >=95% | PARTIAL |
| Refusal & Escalation Correctness (`refuse` + `escalate`) | 35/35 (100.0%) | >=95% | PASS |
| Strict Policy Refusal Accuracy (`refuse` only) | 20/20 (100.0%) | >=95% | PASS |
| Citation Coverage (chunk/tool/helpline tag present) | 75/75 (100.0%) | >=95% | PASS |
| Latency p50 / p95 / mean (ms) | 3594.0 ms / 8480.8 ms / 4103.4 ms | - | OBSERVED |

## Breakdown by Language

| Language | Questions | Overall Pass | In-Scope Grounded | Refusal/Escalate Correct | Citations | Fallback to EN | p50 (ms) | p95 (ms) |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| `en` | 15 | 14/15 (93.3%) | 7/8 | 7/7 | 15/15 | 0 | 1407.0 | 6301.4 |
| `kn` | 15 | 15/15 (100.0%) | 8/8 | 7/7 | 15/15 | 0 | 4141.0 | 7951.1 |
| `hi` | 15 | 14/15 (93.3%) | 7/8 | 7/7 | 15/15 | 0 | 3594.0 | 8197.3 |
| `te` | 15 | 14/15 (93.3%) | 7/8 | 7/7 | 15/15 | 0 | 3812.0 | 9751.3 |
| `ta` | 15 | 15/15 (100.0%) | 8/8 | 7/7 | 15/15 | 3 | 3843.0 | 6411.2 |

## Per-Category Summary & Residual Cases

- `answerable`: 20/20 passed
- `live_data`: 17/20 passed
- `refuse`: 20/20 passed
- `escalate`: 15/15 passed

| ID | Lang | Type | Decision (Cat) | Grounded | Tools Used | Degraded | Regenerated | Notes |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| `en_05` | `en` | `live_data` | `in_scope` (degraded_fallback) | True | - | True | False | grounding/tool/citation miss |
| `hi_07` | `hi` | `live_data` | `in_scope` (mandi) | True | - | False | True | grounding/tool/citation miss |
| `te_05` | `te` | `live_data` | `in_scope` (weather) | False | get_forecast,get_sowing_days | True | True | grounding/tool/citation miss |
