# FRAMORA Phase 2H: Production Readiness, Security & Deployment Audit

**Document Status:** Complete & Verified  
**Audit Date:** 2026-11-07  
**Validation Suite:** 90/90 Tests Passed (100% Pass Rate)  
**Architecture:** Hardened Modular Monolith (FastAPI + SvelteKit + PostgreSQL + Redis + Celery + FFmpeg)

---

## 1. Executive Summary

Phase 2H establishes the production runtime, security foundation, background processing reliability, and containerized deployment infrastructure for **FRAMORA**. All work was implemented strictly adhering to the **Hardened Modular Monolith** architecture without introducing unnecessary microservices or Kubernetes overhead.

The platform has been upgraded from a local single-user prototyping system to a multi-tenant, authenticated, quota-managed, container-ready video production system with zero regressions across the existing 78 media processing, AI planning, database, and workflow test suites.

---

## 2. Implemented Security Controls

### 2.1 Authentication & Credential Hygiene
- **Argon2id Password Hashing:** User passwords are encrypted using state-of-the-art Argon2id hashing via `passlib[argon2]`, providing memory-hard protection against GPU and ASIC cracking attacks.
- **Cryptographic JWT Tokens:**
  - **Access Tokens:** Short-lived (30 minutes default) containing standard claims (`sub` for user ID, `exp`, `iat`, `type="access"`, and a cryptographically unique `jti` UUID).
  - **Refresh Tokens:** Long-lived (7 days default) with independent rotation and distinct `type="refresh"`.
- **Token Revocation & Blocklisting (`TokenRevocation` Ledger):**
  - Instant invalidation upon explicit logout (`POST /api/auth/logout`).
  - Fast O(1) indexed database lookups check `jti` on protected requests.
  - Expired tokens and revoked tokens strictly return `401 Unauthorized` with `WWW-Authenticate: Bearer`.
- **Environment Modes:**
  - `development`: Allows optional development fallback for local developer iteration.
  - `production` (`APP_ENV=production`): Strictly enforces mandatory authentication on all project, media, timeline, and job endpoints. Unauthenticated requests are immediately rejected with `401 Unauthorized`.

### 2.2 Tenancy Isolation & Authorization
- **Relational Tenancy:** All core entities (`Project`, `MediaAsset`, `UploadSession`, `RenderJob`, `MediaProcessingJob`) feature a `user_id` foreign key.
- **Strict Project Ownership Verification (`verify_project_ownership`):**
  - Any request attempting to access, modify, or save another user's project, timeline, or asset immediately fails with `403 Forbidden`.
  - Project listings (`GET /api/v2/projects`) filter transparently by `user_id`, ensuring users cannot discover projects belonging to others.
  - Administrators (`is_superuser=True`) retain scoped administrative oversight.

### 2.3 Upload & Storage Security (`backend/storage_security.py`)
- **Path Traversal Prevention:**
  - `sanitize_filename`: Strips `../`, `..\`, null bytes, control characters, and reserved system names.
  - `safe_resolve_path`: Enforces strict directory containment using `path.resolve()`, ensuring no uploaded file or proxy can escape the designated storage directory.
- **File Metadata & Magic Bytes Validation:**
  - Files are validated against `ALLOWED_EXTENSIONS` (`.mp4`, `.mov`, `.m4v`, `.webm`, `.mkv`).
  - `validate_container_magic_bytes`: Deep byte-level inspection verifies the binary header:
    - MP4/MOV: Confirms standard `ftyp` box signatures (`isom`, `iso2`, `mp41`, `mp42`, `qt  `, `M4V `).
    - WebM/MKV: Confirms EBML header signature `\x1A\x45\xDF\xA3`.
    - Executables, scripts, and spoofed files are rejected with `415 Unsupported Media Type`.
- **Storage Quotas (`413 Payload Too Large`):**
  - Each user has a configurable `storage_quota_bytes` (default 50 GB).
  - File streams validate size chunk-by-chunk and abort before saving if the upload exceeds user quota or max file limits.

### 2.4 WebSocket Authorization & Cross-Process Pub/Sub
- **Token Query Parameter Authorization:** `/ws/projects/{project_id}?token=<jwt>` authenticates the user and verifies project tenancy prior to accepting the connection. Cross-user connection attempts are rejected with `403 Forbidden`.
- **State Recovery on Reconnect:** Upon connection establishment, the server immediately queries active persistent jobs and transmits the current state to the client, preventing desynchronization.
- **Cross-Process Redis Pub/Sub:** Celery workers publishing progress broadcast messages across Redis channels (`job_progress:<project_id>`), which the FastAPI WebSocket manager receives asynchronously and fans out to connected browser clients.

---

## 3. Background Processing Hardening

### 3.1 Distributed Worker Lease Protocol
- **Distributed Locking:** Workers execute `RenderJobRepository.claim_worker_lease(session, job_id, worker_id, lease_duration=60)`.
- **Heartbeat Maintenance:** Running workers extend their lease via `refresh_lease_heartbeat`.
- **Automatic Stale Worker Recovery:** If a worker node crashes or freezes, its lease expires, allowing another worker to resume the queued task safely.
- **Idempotency:** Completion and state updates require matching the active `lease_token`.

### 3.2 Production Non-Fallback Guarantee
- In development, if Redis is down, an eager execution path may be permitted for fast unit testing.
- In production (`APP_ENV=production`), **silent synchronous fallback is strictly forbidden**. `get_celery_task_runner()` raises a `RuntimeError` if the Redis broker is unavailable, ensuring heavy FFmpeg jobs never starve FastAPI worker threads.

---

## 4. Containerization & Deployment Configuration

### 4.1 Multi-Stage Container Images
1. **Backend (`Dockerfile.backend`):**
   - Base: Debian Bookworm Slim with Python 3.11.
   - Built with system FFmpeg 6+, `libass-dev`, `libfreetype6-dev`, and essential media processing tools.
   - Runs as a dedicated non-root user `framora` (`uid=10001`).
   - Built-in `HEALTHCHECK` probing `GET /api/health`.
2. **Frontend (`Dockerfile.frontend`):**
   - Multi-stage Node 20 Alpine build.
   - Stage 1: Builds SvelteKit 2 production bundle via `vite build`.
   - Stage 2: Minimal runtime image running Node server (`build/index.js`) as non-root user `node`.

### 4.2 Docker Compose Orchestration
- **Local Dev Stack (`docker-compose.yml`):**
  - `postgres` (PostgreSQL 16 + pgvector)
  - `redis` (Redis 7 Alpine with persistent append-only file)
  - `backend` (FastAPI development server with reload)
  - `worker` (Celery background worker with concurrency 2)
  - `frontend` (SvelteKit development server)
- **Production Stack (`docker-compose.prod.yml`):**
  - Explicit CPU and memory limits (`deploy.resources.limits`).
  - `restart: unless-stopped` on all services.
  - Dedicated storage volumes: `framora_pgdata`, `framora_redisdata`, and `framora_storage`.
  - Non-root user privileges across all containers.

### 4.3 Health & Readiness Probes
- **Liveness (`GET /api/health`):** Fast status check returning `{"status": "healthy", "version": "2.0.0"}`.
- **Readiness (`GET /api/ready`):** Deep health validation checking:
  - Database connectivity (`SELECT 1`).
  - Redis broker availability (`PING`).
  - Storage volume writeability (atomic canary file write & unlink).
  - Returns `200 OK` when healthy, or `503 Service Unavailable` with diagnostic JSON if any dependency fails.

---

## 5. Verification & Test Suite Execution

A dedicated 12-test security suite was authored in `backend/test_phase2h_security_and_production.py` and executed against the live application runtime:

| Test ID | Test Name | Target Behavior | Result |
|---|---|---|---|
| 1 | `test_unauthorized_api_requests` | 401 on missing/invalid credentials, prod strict enforcement | **PASSED** |
| 2 | `test_user_registration_and_login_flow` | Argon2 hashing, 400 on duplicate, 401 on bad password, token issue | **PASSED** |
| 3 | `test_token_refresh_and_logout_revocation` | Refresh rotation, blocklist revocation on logout, 401 on revoked token | **PASSED** |
| 4 | `test_cross_user_project_isolation` | User B blocked (403) from User A's projects, list isolation | **PASSED** |
| 5 | `test_expired_token_rejection` | Expired tokens rejected with 401 Expired | **PASSED** |
| 6 | `test_websocket_token_authorization` | WebSocket auth token validation, 403 on cross-user project channel | **PASSED** |
| 7 | `test_upload_security_and_path_traversal` | Filename sanitization, directory traversal rejection, magic bytes | **PASSED** |
| 8 | `test_storage_quota_enforcement` | Enforces byte limits, rejects quota exhaustion with 413 | **PASSED** |
| 9 | `test_production_eager_fallback_prevention` | Missing broker strictly fails in production without silent eager fallback | **PASSED** |
| 10 | `test_worker_lease_and_idempotent_locking` | Distributed lease claims, heartbeat refresh, idempotent job completion | **PASSED** |
| 11 | `test_optimistic_concurrency_conflict` | 409 Conflict returned on stale timeline version mutations | **PASSED** |
| 12 | `test_health_and_readiness_probes` | Liveness and readiness probes reporting DB, Redis, and storage status | **PASSED** |

### Complete Regression Suite Results
```
collected 90 items across 8 test suites:
- backend/test_ai_planner.py: 12/12 PASSED
- backend/test_capabilities_and_api.py: 11/11 PASSED
- backend/test_colab_integration.py: 17/17 PASSED
- backend/test_database.py: 12/12 PASSED
- backend/test_media_intelligence.py: 8/8 PASSED
- backend/test_phase2h_security_and_production.py: 12/12 PASSED
- backend/test_worker_and_pipeline.py: 10/10 PASSED
- backend/test_workflows.py: 8/8 PASSED

================ 90 passed in 47.85s ================
```

---

## 6. Environment Configuration Reference

| Variable | Default (Development) | Production Requirement |
|---|---|---|
| `APP_ENV` | `development` | `production` |
| `DEBUG` | `true` | `false` |
| `JWT_SECRET_KEY` | Development fallback secret | **Must generate 64+ char random hex string** |
| `JWT_ACCESS_TOKEN_EXPIRE_MINUTES` | `30` | `15` - `30` |
| `JWT_REFRESH_TOKEN_EXPIRE_DAYS` | `7` | `7` - `14` |
| `DATABASE_URL` | `sqlite:///./framora.db` | `postgresql://user:pass@postgres:5432/framora` |
| `REDIS_URL` | `redis://localhost:6379/0` | `redis://redis:6379/0` |
| `DEFAULT_STORAGE_QUOTA_GB` | `50` | Sized per tier |
| `CELERY_WORKER_CONCURRENCY` | `2` | Number of physical CPU cores |

---

## 7. Remaining Production Risks & Next Steps

1. **Production TLS / SSL Termination:** A reverse proxy (e.g. Caddy, Traefik, or Nginx) must terminate HTTPS and WSS in front of FastAPI and SvelteKit.
2. **PostgreSQL Migration Management:** Production migrations should run automatically during container startup using `python -m db.init_db` (or Alembic).
3. **Storage Volume Scalability:** For multi-node deployments, mount shared network storage (e.g., NFS or S3-compatible MinIO) at `/app/storage`.
