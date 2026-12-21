# Zoho Catalyst Data Store Setup (`docs/CATALYST_DATASTORE.md`)

> **Status:** **`VERIFIED LIVE (Development, 2026-12-21)`** on Catalyst India (`dc=in`, `env=Development`, commit `cdf5774`). All 12 tables responded to `POST /query` (ZCQL) and the synthetic `feedback` create → read → delete round-trip passed via `scripts/verify_catalyst_datastore.py`.
>
> **Important:** The currently running `advisior-api` Development container (`f1bd6c8`) predates `CatalystDataStoreAdapter` (`cfde4b9`), `DATASTORE_*` (`9ae0801`), and `/query` (`cdf5774`). Rebuild and redeploy `advisior-api` Development **before** switching `STORAGE_BACKEND=catalyst_datastore` and `PERSISTENT_STORE_VERIFIED=true` in Catalyst Console.

## 1. Create These 12 Tables in Catalyst Console (`Cloud Scale -> Data Store`)

| Table Name | Columns (VarChar / BigInt / Double / Boolean) |
| --- | --- |
| `saved_fields` | `field_id` (VarChar 64), `anonymous_id` (VarChar 64), `field_label` (VarChar 120), `soil` (VarChar 32), `season` (VarChar 16), `rain` (VarChar 16), `water` (VarChar 16), `crop_id` (VarChar 40), `lat_round` (Double), `lon_round` (Double), `sowing_date` (VarChar 32), `stage_override` (VarChar 40), `soil_test_json` (Text), `created_at` (VarChar 40) |
| `field_action_states` | `field_id` (VarChar 64), `action_key` (VarChar 120), `status` (VarChar 24), `snooze_until` (VarChar 40), `updated_at` (VarChar 40) |
| `field_season_history` | `history_id` (VarChar 64), `field_id` (VarChar 64), `anonymous_id` (VarChar 64), `crop_id` (VarChar 40), `season` (VarChar 16), `sowing_date` (VarChar 32), `harvest_date` (VarChar 32), `outcome_rating` (VarChar 16), `notes_short` (Text), `created_at` (VarChar 40) |
| `push_subscriptions` | `sub_id` (VarChar 64), `anonymous_id` (VarChar 64), `endpoint` (Text), `p256dh` (Text), `auth` (Text), `lat_round` (Double), `lon_round` (Double), `crop_id` (VarChar 40), `season` (VarChar 16), `lang` (VarChar 8), `created_at` (VarChar 40) |
| `feedback` | `feedback_id` (VarChar 64), `anonymous_id` (VarChar 64), `rating` (Int), `helpful` (Int), `crop_id` (VarChar 40), `lang` (VarChar 8), `category` (VarChar 32), `created_at` (VarChar 40) |
| `insights_archive_cache` | `cache_key` (VarChar 255), `payload_json` (Text), `fetched_at` (VarChar 40), `created_epoch` (Double) |
| `whatsapp_sessions` | `phone_hash` (VarChar 128), `locale` (VarChar 8), `opted_in` (Int), `opted_out` (Int), `step` (VarChar 32), `answers_json` (Text), `expires_at_epoch` (Double), `updated_at` (VarChar 40) |
| `whatsapp_seen_messages` | `message_key` (VarChar 255), `expires_at_epoch` (Double), `created_at` (VarChar 40) |
| `whatsapp_outbound_usage` | `month_key` (VarChar 16), `count` (Int), `cap_notified` (Int), `updated_at` (VarChar 40) |
| `expert_review_items` | `item_id` (VarChar 128), `file_name` (VarChar 120), `json_path` (VarChar 255), `status` (VarChar 24), `proposed_value_json` (Text), `reviewer_name` (VarChar 120), `institution` (VarChar 120), `notes` (Text), `updated_at` (VarChar 40) |
| `expert_review_audit` | `item_id` (VarChar 128), `action` (VarChar 32), `reviewer_name` (VarChar 120), `institution` (VarChar 120), `notes` (Text), `before_json` (Text), `after_json` (Text), `created_at` (VarChar 40) |
| `expert_review_signoff` | `reviewer_name` (VarChar 120), `institution` (VarChar 120), `rules_version` (VarChar 64), `reviewed_at` (VarChar 40) |

## 2. Create Zoho OAuth Refresh Token (India DC)

1. Open [Zoho API Console (India)](https://api-console.zoho.in/) → create a **Self Client** with scopes:
   `ZohoCatalyst.tables.rows.READ,ZohoCatalyst.tables.rows.CREATE,ZohoCatalyst.tables.rows.UPDATE,ZohoCatalyst.tables.rows.DELETE,ZohoCatalyst.zcql.CREATE`
2. Exchange the authorization code for a `refresh_token`.
3. Set these env vars privately (never commit or paste into chat; `DATASTORE_*` avoids AppSail's reserved `CATALYST` env-var keyword restriction):
   - `STORAGE_BACKEND=catalyst_datastore`
   - `DATASTORE_DC=in`
   - `DATASTORE_PROJECT_ID=43505000001127001`
   - `DATASTORE_ENVIRONMENT=Development` *(switch to `Production` only after verification)*
   - `DATASTORE_CLIENT_ID=<secret>`
   - `DATASTORE_CLIENT_SECRET=<secret>`
   - `DATASTORE_REFRESH_TOKEN=<secret>`

## 3. Verify Live Before Enabling Production Writes

```powershell
.\backend\.venv\Scripts\python.exe scripts/verify_catalyst_datastore.py
```

Only after it prints `PASS`:
1. Set `PERSISTENT_STORE_VERIFIED=true` in Catalyst Console.
2. Verify `POST /v1/feedback` returns `stored: true` and `GET /v1/stats` returns `200`.
3. Keep `WHATSAPP_ENABLED=false` in Production until an approved sender (Meta Business Verification or Twilio Production WhatsApp Sender) is also active.
