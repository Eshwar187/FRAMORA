# FRAMORA — Phase 2H.2: Critical Security Gap Closure & Remediation Report

**Date:** November 20, 2026  
**Auditor / Architect:** Antigravity Autonomous Agent  
**Status:** COMPLETE (104/104 Tests Passing — 13 Dedicated Security Integration Tests)

---

## Executive Summary

Phase 2H.1 smoke testing exposed four critical security gaps that prevented FRAMORA from safely hosting real multi-tenant workloads:
1. **Unrestricted Public Media Access:** `/storage` and `/renders` static directory mounts allowed unauthenticated arbitrary reads of raw uploads, proxies, audio files, and finished video exports across tenants.
2. **Missing Refresh Token Rotation & Replay Protection:** Refresh tokens were reusable throughout their 7-day lifetime with no invalidation on use, no family tracking, and no breach containment.
3. **Database & Cache Host Port Exposure:** PostgreSQL (`5432`) and Redis (`6379`) bound to `0.0.0.0` on the Docker host, exposing database and queue ports to the local network or public cloud interfaces.
4. **Permissive Production Configuration Defaults:** Insecure placeholder secrets (`FRAMORA_INSECURE_DEV_SECRET_DO_NOT_USE_IN_PRODUCTION`), `DEBUG=True`, and broad CORS origins could be accidentally launched in production environments without detection.

In Phase 2H.2, all four critical gaps were remediated at the core architecture and engine levels without breaking existing video playback, seeking, or rendering pipelines. All **104 backend tests** pass cleanly with zero regressions.

---

## 1. Remediation Details by Priority

### Priority 1: Private Media Access & Range Streaming

#### Root Cause
FastAPI static file mounts (`app.mount("/storage", StaticFiles(...))` and `app.mount("/renders", StaticFiles(...))`) bypassed the FastAPI dependency injection chain and routing middleware, serving all files on disk to anyone possessing the URL without authentication or ownership verification.

#### Architecture Solution Implemented
1. **Unmounted Public Directory Mounts:** Removed `app.mount("/storage", ...)` and `app.mount("/renders", ...)` from `backend/main.py`.
2. **Authenticated Secure Media Endpoints:** Replaced with explicit route handlers:
   - `GET /storage/{file_path:path}`
   - `GET /renders/{file_path:path}`
3. **Dual Authentication Mechanisms:**
   - Standard API requests: `Authorization: Bearer <access_token>` HTTP header.
   - HTML5 media tags: `?token=<access_token>` query parameter (necessary for native `<video src="...">`, `<audio src="...">`, and `<img>` tags which cannot send custom Authorization headers).
4. **Strict Multi-Tenant Ownership Verification:**
   - Inspects `MediaAsset`, `MediaRepresentation`, `MediaProcessingJob`, `SceneSegment`, and `Project` ownership in SQLite/PostgreSQL.
   - For renders, inspects `RenderJob.user_id` and parent `Project.user_id`.
   - Superusers retain administrative access; unauthorized users are rejected with `403 Forbidden`.
5. **Path Traversal Shield:**
   - Strips leading separators and enforces `Path.resolve().relative_to(base_dir)` containment. Traversal attempts (e.g. `../../etc/passwd` or `..\\..\\windows\\win.ini`) immediately raise `400 Bad Request`.
   - Non-existent files return `404 Not Found`.
6. **HTTP 206 Partial Content Byte-Range Streaming:**
   - Both endpoints use `stream_video_with_range()` to support RFC 7233 byte-range requests (`Range: bytes=start-end`).
   - Supports video seeking, scrub bar scrub preview, and media streaming across `.mp4`, `.webm`, `.mov`, `.png`, `.jpg`, `.wav`, `.mp3`, `.json`, and `.zip` assets.

---

### Priority 2: Single-Use Refresh Token Rotation & Replay Protection

#### Root Cause
Refresh tokens were stateless JWTs without database tracking. Replaying a leaked refresh token allowed persistent token generation until expiration.

#### Architecture Solution Implemented
1. **`RefreshToken` Ledger Entity (`backend/db/models.py`):**
   ```python
   class RefreshToken(Base):
       __tablename__ = "refresh_tokens"
       id: Mapped[str]
       jti: Mapped[str]                # Unique JWT ID
       family_id: Mapped[str]          # Cryptographically links rotated tokens
       user_id: Mapped[str]            # Token subject
       is_revoked: Mapped[bool]        # Revocation status
       is_used: Mapped[bool]           # Set True immediately upon first rotation
       replaced_by_jti: Mapped[str]    # Successor token identifier
       expires_at: Mapped[datetime]
       rotated_at: Mapped[datetime]
   ```
2. **Cryptographic Token Family Tracking:**
   - Upon initial authentication (`POST /api/auth/login`), a fresh `family_id` (UUIDv4) is minted and embedded into the refresh token claims.
   - Every call to `POST /api/auth/refresh` issues a *new* access token and a *new* refresh token inheriting the identical `family_id`.
   - The presented token is atomically marked `is_used=True`, `rotated_at=utc_now()`, and `replaced_by_jti=new_jti`.
3. **Replay Detection & Family Revocation:**
   - If a refresh token is presented whose database record already indicates `is_used == True`, the system classifies this as token theft or replay attack.
   - **Remediation Action:** The system immediately revokes **every token in that `family_id`** (`is_revoked=True`) and records an entry in `token_revocations`.
   - Both the attacker and the compromised legitimate client are blocked (raising `401 Unauthorized: Refresh token reuse detected. Token family invalidated for security.`).
4. **Logout Revocation:**
   - When a user logs out via `POST /api/auth/logout`, providing their refresh token immediately invalidates the entire token family.

---

### Priority 3: Docker Compose & Network Security

#### Root Cause
Development Compose exposed `5432:5432` and `6379:6379` across all interfaces (`0.0.0.0`), allowing external network connections to reach unprotected development databases.

#### Architecture Solution Implemented
1. **Host Loopback Binding in Development (`docker-compose.yml`):**
   - Changed PostgreSQL port mapping from `"5432:5432"` to `"127.0.0.1:5432:5432"`.
   - Changed Redis port mapping from `"6379:6379"` to `"127.0.0.1:6379:6379"`.
   - Database and cache ports are accessible exclusively from `localhost` and container-internal networks.
2. **Production Network Isolation (`docker-compose.prod.yml`):**
   - Verified that neither PostgreSQL nor Redis maps any host ports in production.
   - Communication occurs strictly across the internal Docker bridge network (`framora-internal-net`).
   - Production secrets enforce mandatory environment variables without fallbacks (e.g., `${POSTGRES_PASSWORD:?Required}`, `${JWT_SECRET_KEY:?Required}`).

---

### Priority 4: Production Configuration Validation

#### Root Cause
Application settings defaulted to development secrets and insecure configurations if `APP_ENV=production` was set without providing required security overrides.

#### Architecture Solution Implemented
1. **Dynamic Secret Loader (`backend/auth/security.py`):**
   - Loads `settings.jwt_secret_key` at call time rather than module import time, ensuring test configuration overrides take effect.
2. **Startup Enforcement Guard (`backend/config.py` & `backend/main.py`):**
   - `validate_production_configuration()` runs during FastAPI startup lifecycle (`startup_db_init`).
   - If `APP_ENV=production`:
     - **Rejects Default Secrets:** Raises `RuntimeError` if `JWT_SECRET_KEY` matches known development defaults or is shorter than 32 characters.
     - **Rejects Debug Mode:** Raises `RuntimeError` if `DEBUG=True`.
     - **Rejects Wildcard CORS:** Raises `RuntimeError` if `ALLOWED_ORIGINS` contains `*` or `0.0.0.0`.
     - **Validates Storage Directories:** Verifies `STORAGE_DIR` and `RENDER_OUTPUT_DIR` exist and are writable.

---

## 2. Test Verification & Evidence

### Test Suite: `backend/test_phase2h2_security_remediation.py`
13 targeted integration tests were developed and executed against the live database and API routing layer.

| Test Case | Description | Result |
| :--- | :--- | :--- |
| `test_private_storage_unauthenticated_rejected` | Unauthenticated request to `/storage/...` returns 401 Unauthorized | **PASSED** |
| `test_path_traversal_media_rejected` | Path traversal patterns (`../../etc/passwd`) return 400 Bad Request | **PASSED** |
| `test_cross_user_media_access_rejected` | User B requesting User A's media or render returns 403 Forbidden | **PASSED** |
| `test_byte_range_streaming_and_browser_query_token` | HTTP 206 partial content range requests and HTML5 `?token=` parameter | **PASSED** |
| `test_refresh_token_rotation_normal_flow` | Refreshing issues new tokens and updates database ledger | **PASSED** |
| `test_refresh_token_replay_attack_revokes_family` | Replaying rotated token revokes entire family and locks out attacker | **PASSED** |
| `test_logout_revokes_token_family` | Logout invalidates token family | **PASSED** |
| `test_expired_refresh_token_rejected` | Expired refresh token returns 401 Unauthorized | **PASSED** |
| `test_docker_compose_network_isolation` | Dev docker-compose binds DB and Redis to 127.0.0.1 | **PASSED** |
| `test_docker_compose_prod_secrets_and_ports` | Prod docker-compose isolates ports and enforces required secrets | **PASSED** |
| `test_production_rejects_insecure_default_secret` | Production mode rejects default or weak JWT secret keys | **PASSED** |
| `test_production_rejects_debug_mode` | Production mode rejects DEBUG=True | **PASSED** |
| `test_production_rejects_insecure_cors` | Production mode rejects wildcard CORS configurations | **PASSED** |

### Complete Regression Test Suite
Executed the entire backend test suite:
```
============================== test session starts ==============================
104 passed, 177 warnings in 39.15s
=========================== 100% PASS (104 of 104) ===========================
```

---

## 3. Files Modified

| File | Changes |
| :--- | :--- |
| `backend/db/models.py` | Added `RefreshToken` entity with family tracking, usage flags, and timestamps. Added `refresh_tokens` relationship to `User`. |
| `backend/auth/security.py` | Added `get_jwt_secret_key()` dynamic loader; attached `family_id` to refresh token claims. |
| `backend/auth/service.py` | Implemented single-use refresh token rotation, replay attack family revocation, and active family logout revocation. |
| `backend/auth/routes.py` | Updated `/refresh` endpoint to handle token validation, rotation, and PyJWT error handling; updated `/login` to persist tokens. |
| `backend/config.py` | Added insecure secret blocklist, sanitized CORS defaults, and implemented `validate_production_configuration()`. |
| `backend/main.py` | Removed unauthenticated `/storage` and `/renders` static mounts; created authenticated `/storage/{file_path:path}` and `/renders/{file_path:path}` endpoints with ownership verification, traversal prevention, and HTTP 206 range streaming. |
| `docker-compose.yml` | Bound PostgreSQL and Redis port exposures strictly to `127.0.0.1`. |
| `backend/test_phase2h2_security_remediation.py` | Created 13 end-to-end security integration tests. |

---

## 4. Operational Recommendations & Next Steps

1. **Frontend HTML5 Video Elements:**  
   Ensure SvelteKit video players (`<video src="...">`) append `?token=${$authStore.accessToken}` when requesting proxy media or rendered outputs.
2. **Token Expiry Sync:**  
   Configure frontend axios/fetch interceptors to transparently call `POST /api/auth/refresh` on 401 responses, replacing the stored refresh and access tokens.
3. **Public Share Links (Future Roadmap):**  
   If public share links are needed in the future, implement a distinct `ShareLink` model with time-bounded, cryptographic access tokens and explicit project permissions rather than exposing raw storage mounts.
