# FRAMORA — PHASE 2I.5: ACCOUNT SETTINGS, SECURITY & USER EXPERIENCE REPORT

**Executive Summary:**
Phase 2I.5 completes the foundational account, security, and workspace settings experience for FRAMORA. This release introduces a dedicated authenticated Studio Settings hub (`/settings`), enterprise-grade Argon2id credential mutation with session family invalidation, persisted studio and editor preferences that dynamically initialize the timeline and preview monitors, authoritative real-time NVMe storage utilization telemetry, and a multi-layered studio deactivation safeguard with auditability.

---

## 1. Architectural Overview & Design Direction

```
+-----------------------------------------------------------------------------------------+
|                                    FRAMORA FRONTEND                                     |
|     (SvelteKit 2 + Svelte 5 Runes: $state, $derived, Plus Jakarta Sans, Obsidian)      |
|                                                                                         |
|   +---------------------------------------------------------------------------------+   |
|   |                        STUDIO SETTINGS HUB (/settings)                          |   |
|   |                                                                                 |   |
|   |  [Studio Profile]   [Security & Access]  [Editor Defaults]  [Storage] [Danger]  |   |
|   |  - Display Name     - Argon2id Password  - 16:9 / 9:16      - Gauge   - Re-Auth |   |
|   |  - Handle (@slug)   - Active Sessions    - 24/30/60 FPS     - Assets  - Phrase  |   |
|   |  - Bio Tagline      - Revoke Devices     - Preview Quality  - Renders - Soft    |   |
|   |  - Email (Verified) - Replay Protection  - Magnet Snapping  - Quotas    Delete  |   |
|   +---------------------------------------------------------------------------------+   |
|                                            |                                            |
|                                (Bearer Authorization)                                   |
|                                            v                                            |
+-----------------------------------------------------------------------------------------+
|                                  FASTAPI APPLICATION                                    |
|                                                                                         |
|   +---------------------------------------------------------------------------------+   |
|   | /api/auth/profile             [PATCH] - Update studio name, handle, and bio     |   |
|   | /api/auth/change-password     [POST]  - Argon2id re-hashing & session invalidate|   |
|   | /api/auth/revoke-all-sessions [POST]  - Invalidate all refresh token families   |   |
|   | /api/auth/security            [GET]   - Active session counts & password age    |   |
|   | /api/auth/preferences         [GET/PATCH] - Persist editor and sequence defaults|   |
|   | /api/auth/storage             [GET]   - Authoritative NVMe metrics calculation  |   |
|   | /api/auth/account/delete      [POST]  - Re-auth + strict phrase confirmation    |   |
|   +---------------------------------------------------------------------------------+   |
|                                            |                                            |
|                    +-----------------------+-----------------------+                    |
|                    v                                               v                    |
|   +---------------------------------+             +---------------------------------+   |
|   |           AuthService           |             |      MediaAssetRepository       |   |
|   |  - Argon2id password management |             |  - Authoritative storage usage  |   |
|   |  - Token family revocation      |             |  - Asset and render breakdown   |   |
|   |  - Soft deactivation & audit    |             |  - Quota limit enforcement      |   |
|   +---------------------------------+             +---------------------------------+   |
+-----------------------------------------------------------------------------------------+
                                             |
                                             v
+-----------------------------------------------------------------------------------------+
|                                   DATABASE & STORAGE                                    |
|   - SQLite / PostgreSQL WAL schema:                                                     |
|     * `users`: `preferences_json` (JSON), `password_changed_at`, `deleted_at`           |
|     * `token_revocations`: JTI blocklist for invalidated access/refresh tokens          |
|     * `refresh_tokens`: Stateful family rotation with single-use replay detection       |
|     * `projects`: Soft-deletion cascades on account decommission                        |
+-----------------------------------------------------------------------------------------+
```

---

## 2. Implemented Features & Endpoints

### 2.1 Studio Profile Settings
- **Custom Studio Name & Handle:** Users can update their public creator name and unique studio slug (`@studio-handle`). Slugs are normalized automatically.
- **Studio Bio / Tagline:** Persisted in `user.preferences_json["bio"]` for attribution on shared review links and generated exports.
- **Email Anti-Hijacking Protection:** Primary email is displayed with a verified badge. Direct arbitrary email replacement in the client is forbidden to prevent account hijacking; explicit security workflows are maintained.

### 2.2 Security & Credentials Management
- **Argon2id Password Mutation:** Password updates require verifying the caller's current password via Argon2id before accepting changes.
- **Enforced Complexity:** Enforces minimum 8 characters, character diversity (uppercase, lowercase, numbers, symbols), and rejects identical new passwords.
- **Session Revocation on Password Change:** Upon changing password, all other active refresh tokens for the user are immediately revoked in the database, forcing stale devices to re-authenticate.
- **Revoke All Devices / Sessions (`POST /api/auth/revoke-all-sessions`):** Invalidates all active refresh tokens for the user in `refresh_tokens` and adds entries to `TokenRevocation`.
- **Security Telemetry (`GET /api/auth/security`):** Authoritatively reports active sessions count, password age, and enterprise security adherence.

### 2.3 Persisted Studio & Editor Preferences
- **Defaults Synced Across Sessions:**
  - `default_aspect_ratio`: `16:9` (Cinema), `9:16` (Vertical), `1:1` (Square), `4:5` (Social Portrait), `21:9` (Ultrawide).
  - `default_fps`: `24` (Cinematic), `30` (Broadcast), `60` (High Frame Rate).
  - `preferred_preview_quality`: `1080p` (Full scale), `720p` (Half scale), `540p` / `360p` (Quarter scale).
  - `default_export_preset`: `h264_high` (Master), `h264_fast` (Web), `prores` (Broadcast ProRes 422 HQ).
  - `snap_to_grid`: Magnetic snapping toggle for timeline clip boundaries.
  - `auto_save_interval_sec`: Configurable background save frequency.
- **Real Product Integration:**
  - `NewProjectModal.svelte`: Reads `auth.preferences` on mount and pre-selects the user's preferred aspect ratio and frame rate.
  - `editorStore.svelte.ts`: `applyPreferences()` dynamically configures `framing.aspectRatio`, `exportSettings.fps`, `isSnappingEnabled`, and `previewQuality`.
  - `src/routes/editor/+page.svelte`: Automatically applies user preferences upon loading.

### 2.4 Authoritative Storage Telemetry
- **Authoritative Calculations:** Reuses `MediaAssetRepository.get_user_storage_metrics` to calculate exact byte usage from media assets and completed render jobs on disk.
- **Multi-Segment Visualization:** Displays media asset usage (Sky Blue), export render usage (Purple), and free space (Obsidian) on a visual gauge.

### 2.5 Safe Studio Deactivation & Deletion
- **Two-Factor Safeguard:** Requires valid account password and typing the exact uppercase confirmation phrase: `DELETE MY STUDIO ACCOUNT`.
- **Soft-Deletion with Foreign Key Integrity:** Sets `user.is_active = False` and `user.deleted_at = now()`. Soft-deletes user's projects (`Project.deleted_at = now()`) to prevent orphaned foreign keys and preserve historical audit logs.
- **Immediate Session Destruction:** Terminates all active refresh tokens and logs out the client immediately.

---

## 3. Verification & Quality Assurance

### 3.1 Backend Test Results
All 21 unit and integration tests across all milestone phases pass cleanly:
```
============================= test session starts =============================
platform win32 -- Python 3.14.0, pytest-9.1.1, pluggy-1.6.0
rootdir: C:\Users\eshwar\Desktop\ai-video
plugins: anyio-4.11.0
collected 21 items

backend/test_phase2i5_account_settings.py::test_profile_update_and_metadata PASSED [  4%]
backend/test_phase2i5_account_settings.py::test_password_change_verification_and_revocation PASSED [  9%]
backend/test_phase2i5_account_settings.py::test_revoke_all_sessions PASSED [ 14%]
backend/test_phase2i5_account_settings.py::test_preferences_persistence_and_defaults PASSED [ 19%]
backend/test_phase2i5_account_settings.py::test_authoritative_storage_metrics PASSED [ 23%]
backend/test_phase2i5_account_settings.py::test_account_deactivation_safeguard PASSED [ 28%]
backend/test_phase2i4_media_export.py::test_user_media_listing_and_filtering PASSED [ 33%]
backend/test_phase2i4_media_export.py::test_referencing_projects_and_safe_delete_guard PASSED [ 38%]
backend/test_phase2i4_media_export.py::test_storage_metrics_telemetry PASSED [ 42%]
backend/test_phase2i4_media_export.py::test_export_center_listing_and_lifecycle PASSED [ 47%]
backend/test_phase2i4_media_export.py::test_user_ownership_isolation_on_delete_and_detail PASSED [ 52%]
backend/test_phase2i2_project_management.py::test_create_and_list_projects_for_user PASSED [ 57%]
backend/test_phase2i2_project_management.py::test_project_search_and_sorting PASSED [ 61%]
backend/test_phase2i2_project_management.py::test_rename_project PASSED  [ 66%]
backend/test_phase2i2_project_management.py::test_duplicate_project PASSED [ 71%]
backend/test_phase2i2_project_management.py::test_delete_project_soft_delete PASSED [ 76%]
backend/test_phase2i1_auth_integration.py::test_registration_success_and_duplicate_rejection PASSED [ 80%]
backend/test_phase2i1_auth_integration.py::test_login_success_and_invalid_credentials_failure PASSED [ 85%]
backend/test_phase2i1_auth_integration.py::test_forgot_password_and_token_validation PASSED [ 90%]
backend/test_phase2i1_auth_integration.py::test_password_reset_end_to_end_and_reuse_rejection PASSED [ 95%]
backend/test_phase2i1_auth_integration.py::test_user_profile_and_quota_metrics PASSED [100%]

======================= 21 passed, 3 warnings in 14.43s =======================
```

### 3.2 Frontend Unit & Invariant Tests
```
=== FRAMORA Phase 2I.5 Account Settings & Security Test Suite ===

[Test 1] Testing Studio Profile Normalization & Invariants...
  -> PASSED: Studio profile normalization & validation verified.

[Test 2] Testing Password Strength & Invariant Rules...
  -> PASSED: Password strength & validation invariants verified.

[Test 3] Testing User Preferences Merging & Editor Translation...
  -> PASSED: Preferences merging & editor scale mapping verified.

[Test 4] Testing Storage Calculations & Multi-Segment Allocation...
  -> PASSED: Authoritative storage breakdown calculations verified.

[Test 5] Testing Account Deactivation Phrase & Re-Auth Guard...
  -> PASSED: Deactivation safety checks & phrase confirmation verified.

======================================================
  ALL PHASE 2I.5 UNIT & INVARIANT TESTS PASSED (5/5)
======================================================
```

### 3.3 Svelte Check Diagnostics
```
Loading svelte-check in workspace: c:\Users\eshwar\Desktop\ai-video
Getting Svelte diagnostics...

svelte-check found 0 errors and 0 warnings
```

### 3.4 Production Vite / SvelteKit Build
```
vite v6.4.5 building SSR bundle for production...
✓ 3645 modules transformed.
vite v6.4.5 building for production...
✓ 3659 modules transformed.
rendering chunks...
computing gzip size...
✓ built in 17.98s
> Using @sveltejs/adapter-node
  ✔ done
```

---

## 4. Deliverables & File Changes Summary

### New Files Created:
1. `src/routes/settings/+page.svelte`: Dedicated studio settings hub with tabs for Profile, Security, Editor Defaults, Storage Quota, and Deactivation.
2. `backend/test_phase2i5_account_settings.py`: Pytest suite for Phase 2I.5 backend endpoints and security invariants.
3. `tests/phase2i5_account_settings.test.js`: Node test suite verifying client validation and preference calculations.
4. `FRAMORA_PHASE2I5_ACCOUNT_SETTINGS_REPORT.md`: This comprehensive report.

### Modified Files:
1. `backend/db/models.py`: Added `preferences_json`, `password_changed_at`, and `deleted_at` columns to `User` model.
2. `backend/db/init_db.py`: Added automatic SQLite schema migration for missing `users` columns.
3. `backend/auth/schemas.py`: Added `UpdateProfileRequest`, `ChangePasswordRequest`, `UserPreferences`, `UpdatePreferencesRequest`, `AccountSecurityResponse`, `AuthoritativeStorageResponse`, and `DeleteAccountRequest`.
4. `backend/auth/service.py`: Added `update_profile`, `change_password`, `revoke_all_user_sessions`, `get_security_summary`, `get_user_preferences`, `update_user_preferences`, `get_authoritative_storage`, and `deactivate_user_account`.
5. `backend/auth/routes.py`: Added endpoints for profile update, password change, session revocation, security telemetry, preferences get/patch, storage metrics, and account deactivation.
6. `src/lib/types/auth.ts`: Added TypeScript interfaces for preferences, security info, storage calculations, and payloads.
7. `src/lib/api/authClient.ts`: Added client methods for all settings endpoints.
8. `src/lib/stores/authStore.svelte.ts`: Added reactive `preferences`, `security`, and `storageMetrics` runes with async loaders.
9. `src/lib/stores/editorStore.svelte.ts`: Added `applyPreferences()` connecting user preferences to timeline framing, fps, snapping, and preview scale.
10. `src/routes/editor/+page.svelte`: Initialized and applied user preferences on editor mount.
11. `src/lib/components/workspace/NewProjectModal.svelte`: Pre-populated preferred aspect ratio and frame rate from `auth.preferences`.
12. `src/lib/components/workspace/WorkspaceHeader.svelte`: Linked "Studio Settings" dropdown directly to `/settings`.
13. `src/lib/components/workspace/AccountSettingsModal.svelte`: Added direct link to `/settings`.
14. `src/hooks.server.ts`: Protected `/settings` route against unauthenticated access.

---

## 5. Conclusion
Phase 2I.5 completes the user management, security, and settings foundation of FRAMORA. All security standards (Argon2id, session rotation, replay protection, soft-deletion guards) and user experience workflows (persisted editor preferences, live NVMe storage metrics, responsive studio administration) are fully operational and verified.
