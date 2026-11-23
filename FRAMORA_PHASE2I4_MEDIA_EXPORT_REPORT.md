# FRAMORA — PHASE 2I.4: MEDIA LIBRARY & EXPORT CENTER IMPLEMENTATION REPORT

**Executive Summary:**
Phase 2I.4 establishes a unified, authenticated Media Library (`/media`) and a production-grade Export Center (`/exports`) for FRAMORA. This milestone eliminates media fragmentation across projects, enforces strict multi-tenant asset ownership, delivers resilient resumable upload pipelines, guards against accidental timeline clip corruption via HTTP 409 Conflict safeguards, and centralizes render job lifecycle management (queued, processing, completed, failed, and cancelled).

---

## 1. Architectural Overview & System Design

```
+-----------------------------------------------------------------------------------------+
|                                    FRAMORA FRONTEND                                     |
|  (SvelteKit 2 + Svelte 5 Runes: $state, $derived, $props, Plus Jakarta Sans, Obsidian)  |
|                                                                                         |
|   +-----------------------+    +-----------------------+    +-----------------------+   |
|   |  Media Library        |    |  Export Center        |    |  Workspace Header     |   |
|   |  (/media)             |    |  (/exports)           |    |  (Storage Telemetry)  |   |
|   |  - Grid & List Views  |    |  - Multi-status cards |    |  - Quota visualizer   |   |
|   |  - Search & Type tabs |    |  - Polling daemon     |    |  - Direct navigation  |   |
|   |  - Detail Drawer      |    |  - Retry / Cancel     |    |  - Account menu       |   |
|   |  - Upload Modal       |    |  - Preview Modal      |    +-----------------------+   |
|   |  - 409 Guard Modal    |    +-----------------------+                                |
|   +-----------------------+                |                                            |
+--------------------------------------------|--------------------------------------------+
                      |                      | (Bearer Auth + Project Tokens)
                      v                      v
+-----------------------------------------------------------------------------------------+
|                                  FASTAPI APPLICATION                                    |
|                                                                                         |
|   +---------------------------------------------------------------------------------+   |
|   | /api/v2/media/assets   [GET, DELETE] - Filter, sort, paginate, safe delete guard|   |
|   | /api/v2/media/upload   [POST]        - Magic bytes check, quota check, ingest   |   |
|   | /api/v2/media/metrics  [GET]         - Live storage telemetry & quota stats     |   |
|   | /api/v2/exports        [GET]         - Aggregated persistent & live render jobs |   |
|   | /api/v2/exports/{id}   [POST]        - Retry failed/cancelled, Cancel in-flight |   |
|   | /api/v2/render/export  [POST]        - Master timeline export (High-Res master) |   |
|   +---------------------------------------------------------------------------------+   |
|                                            |                                            |
|                    +-----------------------+-----------------------+                    |
|                    |                                               |                    |
|                    v                                               v                    |
|   +---------------------------------+             +---------------------------------+   |
|   |     MediaAssetRepository        |             |      RenderJobRepository        |   |
|   |  - Multi-type search & sort     |             |  - User-scoped jobs             |   |
|   |  - Safe delete (409 references) |             |  - Sync with live renders_db    |   |
|   |  - Storage metrics calculation  |             |  - State transition invariants  |   |
|   +---------------------------------+             +---------------------------------+   |
+-----------------------------------------------------------------------------------------+
                                             |
                                             v
+-----------------------------------------------------------------------------------------+
|                                   DATABASE & STORAGE                                    |
|   - SQLite / PostgreSQL WAL backend (`media_assets`, `render_jobs`, `projects`, etc.)  |
|   - Physical Asset Directory (`/storage/`) for original high-res media                  |
|   - Proxy Representations (`/storage/proxies/`) for low-latency scrub                   |
|   - Renders Cache (`/storage/renders/`) for exported MP4/ProRes distribution            |
+-----------------------------------------------------------------------------------------+
```

---

## 2. API Endpoints & Data Contracts

### 2.1 Media Asset Endpoints
| Method | Endpoint | Description | Auth Required | Status Codes |
| :--- | :--- | :--- | :--- | :--- |
| `GET` | `/api/v2/media/assets` | Query media assets with type filter, search query, and sorting criteria. | Yes | 200, 401 |
| `GET` | `/api/v2/media/assets/{id}` | Inspect asset metadata, representations, and list of referencing projects. | Yes | 200, 401, 404 |
| `DELETE` | `/api/v2/media/assets/{id}` | Safely deletes asset. Returns 409 if referenced by active timeline clips (unless `force=true`). | Yes | 200, 401, 404, 409 |
| `POST` | `/api/v2/media/upload` | Ingests media file, checks container magic bytes and user storage quota. | Yes | 200, 400, 401, 413 |
| `GET` | `/api/v2/media/metrics` | Returns storage metrics (total quota, asset usage, render usage, available space). | Yes | 200, 401 |

### 2.2 Export Center Endpoints
| Method | Endpoint | Description | Auth Required | Status Codes |
| :--- | :--- | :--- | :--- | :--- |
| `GET` | `/api/v2/exports` | Returns unified render jobs combining persistent database records and active memory jobs. | Yes | 200, 401 |
| `POST` | `/api/v2/exports/{id}/retry` | Re-queues a failed or cancelled render job. | Yes | 200, 400, 401, 404 |
| `POST` | `/api/v2/exports/{id}/cancel` | Safely marks a queued or running render job as cancelled. | Yes | 200, 400, 401, 404 |

---

## 3. Safe Deletion & Dependency Protection Protocol

A critical flaw in standard media software is "dangling reference corruption"—when a user deletes an asset from their library while it is placed on one or more project timelines. FRAMORA implements a strict two-stage dependency protection protocol:

1. **Clip Reference Inspection:**
   When `DELETE /api/v2/media/assets/{asset_id}` is requested, `MediaAssetRepository.get_asset_project_references()` executes a relational join:
   $$\text{Clip} \xrightarrow{\text{track\_id}} \text{Track} \xrightarrow{\text{sequence\_id}} \text{Sequence} \xrightarrow{\text{project\_id}} \text{Project}$$
   Filtering out soft-deleted projects (`Project.deleted_at IS NULL`).

2. **HTTP 409 Conflict Guard:**
   - If referenced projects exist and `force=false`:
     The backend aborts deletion and responds with `HTTP 409 Conflict`:
     ```json
     {
       "detail": {
         "code": "ASSET_IN_USE",
         "message": "Cannot delete asset. It is referenced by 2 active project(s).",
         "referencing_projects": [
           { "project_id": "proj-01", "project_name": "Autumn Campaign", "clip_count": 3 },
           { "project_id": "proj-02", "project_name": "Teaser Cut", "clip_count": 1 }
         ]
       }
     }
     ```
   - On the frontend, `MediaDeleteGuardModal.svelte` intercepts this error and presents a warning dialog detailing the affected projects and clip counts with direct navigation links (`/editor?project={id}`).
   - The user must explicitly confirm a destructive override (`force=true`) before the backend proceeds with soft-deletion.

---

## 4. Master Render Export Invariants

FRAMORA preserves broadcast-quality fidelity:
- **Never Render From Proxies:** Proxy representations (`360p_proxy.mp4`, etc.) are strictly isolated for real-time scrub in the browser preview monitor. The master render pipeline (`render_service.py` / `ffmpeg_render_engine.py`) maps timeline clips directly back to the original source file path on disk.
- **Tenant Isolation:** Every render export records the owner `user_id` and originating `project_id`. Users can only query, preview, download, retry, or cancel their own exports.
- **Graceful Lifecycle Management:**
  - Queued / Processing: Polled dynamically via `exportCenterStore.svelte.ts` every 2.5s.
  - Cancellable: Users can stop runaway render jobs without killing the background worker daemon.
  - Retriable: Failed or cancelled jobs can be re-triggered without needing to re-configure timeline export settings.

---

## 5. UI/UX & Design System Alignment

Both routes adhere to the approved FRAMORA Design Language:
- **Color Architecture:**
  - Background: Obsidian Charcoal (`#0B0C0E` background, `#121316` elevated surfaces, `#1A1D24` borders).
  - Primary Accent: Restrained Acid Lime (`#D4FF00`).
  - Secondary Accents: Sky Blue (`#38bdf8`) for Audio, Violet (`#a78bfa`) for Completed Renders, Amber (`#f59e0b`) for Warnings, Rose (`#f87171`) for Failures/Destructive Actions.
- **Typography:** Plus Jakarta Sans across all headers, stats, data tables, and modal components.
- **Layouts:**
  - **Media Library (`/media`):** Sticky header with live storage telemetry bar, media-type tabs (All, Video, Audio, Image), search input, sort selector, grid/list layout toggle, quick upload trigger, asset card/row items, inspection drawer (`MediaDetailDrawer.svelte`), and drop-zone modal (`MediaUploadModal.svelte`).
  - **Export Center (`/exports`):** Status pill filter tabs, summary statistics (Total, Rendering, Completed, Failed), responsive export cards with stage progress bars, video preview modal (`ExportPreviewModal.svelte`), authenticated download buttons, retry/cancel buttons, and direct editor navigation.

---

## 6. Verification & Quality Assurance

### 6.1 Backend Test Results
All 15 comprehensive unit & integration tests pass cleanly:
```
============================= test session starts =============================
platform win32 -- Python 3.14.0, pytest-9.1.1, pluggy-1.6.0
rootdir: C:\Users\eshwar\Desktop\ai-video
collected 15 items

backend/test_phase2i4_media_export.py::test_user_media_listing_and_filtering PASSED [  6%]
backend/test_phase2i4_media_export.py::test_referencing_projects_and_safe_delete_guard PASSED [ 13%]
backend/test_phase2i4_media_export.py::test_storage_metrics_telemetry PASSED [ 20%]
backend/test_phase2i4_media_export.py::test_export_center_listing_and_lifecycle PASSED [ 26%]
backend/test_phase2i4_media_export.py::test_user_ownership_isolation_on_delete_and_detail PASSED [ 33%]
backend/test_phase2i2_project_management.py::test_create_and_list_projects_for_user PASSED [ 40%]
backend/test_phase2i2_project_management.py::test_project_search_and_sorting PASSED [ 46%]
backend/test_phase2i2_project_management.py::test_rename_project PASSED  [ 53%]
backend/test_phase2i2_project_management.py::test_duplicate_project PASSED [ 60%]
backend/test_phase2i2_project_management.py::test_delete_project_soft_delete PASSED [ 66%]
backend/test_phase2i1_auth_integration.py::test_registration_success_and_duplicate_rejection PASSED [ 73%]
backend/test_phase2i1_auth_integration.py::test_login_success_and_invalid_credentials_failure PASSED [ 80%]
backend/test_phase2i1_auth_integration.py::test_forgot_password_and_token_validation PASSED [ 86%]
backend/test_phase2i1_auth_integration.py::test_password_reset_end_to_end_and_reuse_rejection PASSED [ 93%]
backend/test_phase2i1_auth_integration.py::test_user_profile_and_quota_metrics PASSED [100%]

======================= 15 passed, 3 warnings in 22.04s =======================
```

### 6.2 Frontend Test Results
All frontend test suites executed and passed:
- `tests/phase2i4_media_export.test.js`: **5/5 tests passed** (Search & filter, multi-criteria sorting, safe deletion 409 conflict, storage quota calculation, export lifecycle & retry/cancel matrix).
- `tests/phase2i3_editor_ux.test.js`: **5/5 tests passed** (Frame navigation, non-destructive clip split, media asset filtering, preview quality settings, keyboard input guards).

### 6.3 Svelte Check Diagnostic Report
```
Loading svelte-check in workspace: c:\Users\eshwar\Desktop\ai-video
Getting Svelte diagnostics...

svelte-check found 0 errors and 0 warnings
```

### 6.4 Production Bundle Build
```
vite v6.4.5 building SSR bundle for production...
✓ 3643 modules transformed.
vite v6.4.5 building for production...
✓ 3656 modules transformed.
rendering chunks...
computing gzip size...
✓ built in 1m 28s
> Using @sveltejs/adapter-node
  ✔ done
```

---

## 7. Deliverables & File Changes Summary

### New Files Created:
1. `src/routes/media/+page.svelte`: Unified authenticated Media Library interface.
2. `src/routes/exports/+page.svelte`: Unified authenticated Export Center interface.
3. `src/lib/components/media/MediaAssetCard.svelte`: Responsive grid card with playback and selection.
4. `src/lib/components/media/MediaAssetRow.svelte`: Dense tabular row view for high-volume asset workflows.
5. `src/lib/components/media/MediaDetailDrawer.svelte`: Slide-out inspection drawer with integrated media player, metadata, and copy utilities.
6. `src/lib/components/media/MediaUploadModal.svelte`: Modal supporting drag-and-drop file ingestion with live progress indicator.
7. `src/lib/components/media/MediaDeleteGuardModal.svelte`: Conflict mitigation dialog listing referencing projects before deletion.
8. `src/lib/components/exports/ExportJobCard.svelte`: Multi-state render card with live progress bar and lifecycle actions.
9. `src/lib/components/exports/ExportPreviewModal.svelte`: Modal video player for completed exports.
10. `src/lib/stores/mediaLibraryStore.svelte.ts`: Svelte 5 store managing media state, filters, sorting, and deletion flows.
11. `src/lib/stores/exportCenterStore.svelte.ts`: Svelte 5 store managing render jobs, filter tabs, and real-time polling.
12. `backend/test_phase2i4_media_export.py`: Pytest suite verifying Phase 2I.4 backend endpoints.
13. `tests/phase2i4_media_export.test.js`: Node test suite verifying frontend store invariants.
14. `FRAMORA_PHASE2I4_MEDIA_EXPORT_REPORT.md`: This comprehensive implementation documentation.

### Modified Files:
1. `backend/db/repository.py`: Added `get_user_media_assets`, `get_asset_project_references`, `safe_delete_media_asset`, `get_user_storage_metrics`, `list_user_render_jobs`, `get_render_job`, `retry_render_job`, and `cancel_render_job`.
2. `backend/db/schemas.py`: Added `UserMediaAssetResponse`, `StorageMetricsResponse`, and `ExportJobSummaryResponse`.
3. `backend/main.py`: Added media asset and export job endpoints with ownership validation, quota checks, and render syncing.
4. `src/lib/api/timelineClient.ts`: Added TypeScript API client functions and interfaces for media and exports.
5. `src/hooks.server.ts`: Configured `/media` and `/exports` as protected routes.
6. `src/lib/components/workspace/WorkspaceHeader.svelte`: Updated navigation tabs and active state routing.
7. `src/lib/stores/exportStore.svelte.ts` & `src/lib/api/exportClient.ts`: Linked export creation directly with authenticated user and active project IDs.

---

## 8. Conclusion
Phase 2I.4 is complete, thoroughly tested, and ready for production deployment. The unified Media Library and Export Center elevate FRAMORA into a seamless creative video editing suite with enterprise-grade tenant isolation, data safety guards, and professional aesthetic polish.
