# FRAMORA — CLOUD INFRASTRUCTURE INTEGRATION REPORT

**Platform:** FRAMORA Video Creation & Editing Platform  
**Integration Status:** Complete & Verified  
**Date:** November 2026  
**Infrastructure Target:**
1. Supabase PostgreSQL with `pgvector` extension
2. Supabase Storage: Private bucket `framora-media`
3. Upstash Redis: Managed database with TLS enabled (`rediss://`)

---

## 1. Executive Summary

This integration incorporates the three cloud services into the FRAMORA codebase while strictly preserving local development fallbacks, existing database schemas, and all active workflows:

1. **PostgreSQL & pgvector Configuration:**
   - Production PostgreSQL connection string is driven via `DATABASE_URL` with automatic protocol normalization (`postgres://` -> `postgresql://`).
   - Configured connection pooling parameters (`pool_pre_ping=True`, `pool_recycle=1800`, `pool_size`, `max_overflow`).
   - Automated extension verification for `CREATE EXTENSION IF NOT EXISTS vector;` during database initialization.
   - Preserved SQLite fallback (`sqlite:///backend/data/framora.db`) for offline local development and automated pytest test suites without data loss.

2. **Supabase Storage Integration (`framora-media`):**
   - Built a unified `BaseStorageProvider` abstraction layer (`backend/storage_provider.py`) supporting both `LocalStorageProvider` and `SupabaseStorageProvider`.
   - Enforced strict object-key namespace separation:
     - `originals/{user_id}/{asset_id}/{filename}`
     - `proxies/{user_id}/{asset_id}/{filename}`
     - `exports/{user_id}/{render_id}/{filename}`
     - `thumbnails/{user_id}/{asset_id}/{filename}`
     - `waveforms/{user_id}/{asset_id}/{filename}`
   - Implemented signed download URLs (`create_signed_url`) and signed upload URLs (`create_signed_upload_url`) ensuring the bucket **never** needs to be public.
   - Built-in path traversal sanitization and filename normalization.
   - Seamless fallback to local filesystem storage when `STORAGE_PROVIDER=local` or when Supabase keys are not present.

3. **Upstash Redis & Celery Worker Configuration:**
   - Celery configured to support both local Redis (`redis://`) and Upstash TLS endpoints (`rediss://` / `valkeys://`) with `broker_use_ssl={"ssl_cert_reqs": None}`.
   - **Tuned Serverless Redis Transport Settings:**
     - Increased broker heartbeat interval to `60s` (`CELERY_BROKER_HEARTBEAT`) to prevent exhausting Upstash's 500,000 commands/month quota from idle polling chatter.
     - Preserved safe late task acknowledgement (`task_acks_late=True`) and unacknowledged task recovery on worker termination (`task_reject_on_worker_lost=True`).
     - **Result-Backend Optimization:** Configured `backend = None` by default to eliminate redundant Redis write/read operations for tasks whose status is already authoritatively tracked in PostgreSQL. Enabled on-demand via `CELERY_ENABLE_RESULT_BACKEND=true`.
     - Preserved dedicated task routing: `media_processing` and `rendering`.

4. **Configuration & Security:**
   - Created clean `.env.example` with clear placeholders and zero hardcoded secrets.
   - Validated that `.env` files are strictly excluded in `.gitignore`.
   - Updated startup validation in `Settings.validate_production_configuration()` to verify `JWT_SECRET_KEY` length/entropy and Supabase credentials when `STORAGE_PROVIDER=supabase`.

---

## 2. Technical Modifications Overview

| File Path | Description of Changes |
|---|---|
| `backend/db/config.py` | Enhanced engine initialization with connection pool settings (`DB_POOL_SIZE`, `DB_MAX_OVERFLOW`, `DB_POOL_RECYCLE`), pre-ping validation, and URL normalization. |
| `backend/db/init_db.py` | Added safe `CREATE EXTENSION IF NOT EXISTS vector;` execution on non-SQLite engines and migrated backward-compatible columns. |
| `backend/storage_provider.py` | **New file:** Implemented `BaseStorageProvider`, `LocalStorageProvider`, `SupabaseStorageProvider`, and `StorageManager` with signed URLs and namespace separation. |
| `backend/worker/celery_app.py` | Updated Redis health probe to handle TLS ports, configured Celery for `rediss://`, set `task_reject_on_worker_lost=True`, optimized heartbeat interval, and conditionally disabled redundant result backend writes. |
| `backend/config.py` | Added configuration parameters for Supabase Storage (`SUPABASE_URL`, `SUPABASE_SERVICE_ROLE_KEY`, `SUPABASE_STORAGE_BUCKET`), Celery tuning, and production validation. |
| `.env.example` | **New file:** Comprehensive deployment environment template covering PostgreSQL, Redis TLS, and Supabase Storage. |
| `backend/test_cloud_infrastructure_integration.py` | **New file:** 9 automated tests verifying PostgreSQL/pgvector availability, namespace separation, storage provider contracts, Celery transport, and config validation. |

---

## 3. Environment Variables Reference

Configure these in your production host environment (e.g. Render, Vercel, or production `.env`):

| Variable Name | Required in Prod | Example / Recommended Value | Purpose |
|---|---|---|---|
| `DATABASE_URL` | **Yes** | `postgresql://postgres.[REF]:[PASS]@aws-0-[REGION].pooler.supabase.com:6543/postgres?sslmode=require` | Supabase PostgreSQL Transaction Pooler connection string. |
| `DB_POOL_SIZE` | No | `10` | SQLAlchemy pool connection count. |
| `DB_MAX_OVERFLOW` | No | `20` | Max overflow connections above pool size. |
| `STORAGE_PROVIDER` | **Yes** | `supabase` (or `local` in dev) | Switches between local filesystem and Supabase Storage. |
| `SUPABASE_URL` | If `supabase` | `https://[PROJECT_REF].supabase.co` | Supabase API endpoint. |
| `SUPABASE_SERVICE_ROLE_KEY` | If `supabase` | `eyJhbGciOi...` | Supabase service-role key for private bucket access. |
| `SUPABASE_STORAGE_BUCKET` | No | `framora-media` | Name of the private Supabase Storage bucket. |
| `REDIS_URL` | **Yes** | `rediss://default:[TOKEN]@[REGION].upstash.io:6379` | Upstash Redis TLS connection string. |
| `CELERY_BROKER_HEARTBEAT`| No | `60` | Heartbeat interval (sec) to throttle command consumption. |
| `CELERY_ENABLE_RESULT_BACKEND`| No | `false` | Set `false` to avoid doubling Redis command counts. |
| `JWT_SECRET_KEY` | **Yes** | Random 32+ character string | Cryptographic signing key for access tokens. |
| `FRAMORA_OWNER_EMAIL` | No | `owner@domain.com` | Email of user to automatically promote to Platform Owner. |

---

## 4. Test Verification Results

### Cloud Infrastructure Test Suite (`backend/test_cloud_infrastructure_integration.py`):
```
collected 9 items

backend/test_cloud_infrastructure_integration.py::test_database_configuration_and_pgvector_import PASSED [ 11%]
backend/test_cloud_infrastructure_integration.py::test_sqlite_fallback_preservation PASSED [ 22%]
backend/test_cloud_infrastructure_integration.py::test_storage_key_namespace_isolation PASSED [ 33%]
backend/test_cloud_infrastructure_integration.py::test_local_storage_provider_crud_and_safety PASSED [ 44%]
backend/test_cloud_infrastructure_integration.py::test_supabase_storage_provider_contract_and_signed_urls PASSED [ 55%]
backend/test_cloud_infrastructure_integration.py::test_celery_task_routes_and_queue_preservation PASSED [ 66%]
backend/test_cloud_infrastructure_integration.py::test_celery_tls_and_transport_tuning PASSED [ 77%]
backend/test_cloud_infrastructure_integration.py::test_celery_tls_broker_url_detection PASSED [ 88%]
backend/test_cloud_infrastructure_integration.py::test_production_config_validation PASSED [100%]

======================== 9 passed, 1 warning in 2.25s =========================
```

### Full Regression Test Suites:
- `backend/test_phase2k_owner_control_center.py`: **8 / 8 passed**.
- `backend/test_phase2j4_broll_intelligence.py`: **5 / 5 passed**.
- `backend/test_phase2j5_audio_captions_finishing.py`: **6 / 6 passed**.
- **Frontend `svelte-check`**: **0 errors and 0 warnings**.

---

## 5. Remaining Blockers & Next Actions

1. **Production Worker Host Deployment:**
   - Now that Upstash Redis TLS and Supabase Storage are integrated into the application, deploy the worker process on the selected compute host (e.g. Hugging Face Spaces Docker container or Fly.io machine) with the `REDIS_URL`, `DATABASE_URL`, and `SUPABASE_*` credentials injected.
2. **Supabase Database Keepalive:**
   - Remember that Supabase Free Tier auto-pauses after 7 days of complete inactivity. Ensure a recurring ping or cron job hits the database at least once weekly during beta testing.
3. **Bucket Creation Verification:**
   - Verify that the `framora-media` bucket in the Supabase Dashboard is marked as **Private** (public access toggled off), as all URLs are securely generated via signed tokens.
