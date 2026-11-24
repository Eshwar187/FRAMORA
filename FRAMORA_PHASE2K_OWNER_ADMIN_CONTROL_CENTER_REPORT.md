# FRAMORA — PHASE 2K: OWNER CONTROL CENTER & PLATFORM ADMINISTRATION REPORT

**Platform:** FRAMORA Video Ingestion & AI Creation Platform  
**Phase Completed:** Phase 2K (Owner Control Center & Platform Administration)  
**Date:** November 2026  
**Status:** Verification Passed (All Backend & Frontend Suites Green)

---

## 1. Executive Summary

Phase 2K establishes FRAMORA's enterprise-grade, secure, production-ready **Owner Control Center & Platform Administration** suite. It provides authoritative platform operators with centralized oversight across all creators, project workspaces, media footprints, background render operations, AI service capability governance, feature flags, emergency maintenance switches, and live telemetry without altering or compromising any core creator capabilities.

### Key Milestones Delivered:
1. **Security & Authorization Framework:**
   - Role-Based Access Control (RBAC): Hierarchical privileges (`owner` > `admin` > `user`).
   - One-time owner bootstrap workflow (`bootstrap.py`) with anti-hijack locking and environment auto-provisioning via `FRAMORA_OWNER_EMAIL`.
   - Account suspension lifecycle with immediate session revocation across all active devices (`TokenRevocation` & `RefreshToken` cascading).
   - Strict self-suspension guardrails (owners/admins cannot suspend their own active accounts).
   - Sole-owner demotion protection (the last platform owner cannot be demoted or removed).

2. **Platform Management & Operations:**
   - **User Operations:** Search, filter, inspect details, elevate/demote roles, suspend/reactivate, and revoke sessions.
   - **Projects & Media Oversight:** Tenant-wide visibility with storage quotas, asset reference tracking, and safe orphaned media cleanup (requiring explicit double-confirmation).
   - **Render Operations:** Real-time job tracking, retry triggers for failed/cancelled jobs, and safe cancellation for queued/running renders.
   - **AI Capability Governance:** Granular enablement switches, execution duration ceilings, and per-minute rate limit throttling for Whisper, Scene Detection, AI Planner, Shorts Generation, B-Roll Suggester, Audio Finishing, and Captioning.
   - **Feature Flag Engine:** State switches, targeted user lists, and deterministic MD5-based rollout percentage hashing (`f"{key}:{user_id_or_email}" % 100 < rollout_percentage`).
   - **Emergency Maintenance Mode:** Platform-wide HTTP 503 maintenance gate via FastAPI middleware, with white-listed exemptions for administrator routes, health checks, and authentication.
   - **Authentic System Health Monitoring:** Real-time probing of PostgreSQL, Redis, storage volume writeability, and Celery queue depths — reporting strictly non-fabricated statuses.
   - **Immutable Administrative Audit Stream:** Comprehensive ledger recording actor ID, email, action, resource, target ID, before/after JSON states, justification reason, IP address, and status.

3. **Frontend Owner Control Center UI (`/admin`):**
   - Built on SvelteKit 2 and Svelte 5 runes (`$state`, `$derived`).
   - Obsidian and charcoal surfaces (`#0d0f12`, `#13171d`), high-density layout, and acid lime telemetry accents (`#c3f53b`).
   - Protected server-side and client-side by route hooks and auth role guards.
   - Integrated confirmation modals for high-risk actions (user suspension, role changes, orphaned file purging, and maintenance activation).

---

## 2. Technical Architecture & Component Structure

```
backend/
├── db/
│   ├── models.py                   # User (role, is_suspended, suspended_at, suspension_reason),
│   │                               # AdminAuditLog, FeatureFlag, AIServiceConfig, SystemSetting
├── auth/
│   ├── dependencies.py             # require_owner, require_owner_or_admin, get_client_ip
│   └── routes.py                   # Injected role and suspension data into current user profile
├── admin/
│   ├── __init__.py                 # Admin module export
│   ├── bootstrap.py                # Platform owner bootstrap logic & anti-hijacking guards
│   ├── service.py                  # AdminService core business logic & database queries
│   ├── schemas.py                  # Pydantic v2 validation models for all admin operations
│   └── routes.py                   # FastAPI router mounted at /api/v2/admin
└── main.py                         # Mounted admin router, maintenance middleware & env bootstrap

src/
├── hooks.server.ts                 # Added /admin to PROTECTED_PREFIXES
├── lib/
│   ├── types/auth.ts               # Extended User interface with role and suspension states
│   ├── api/adminClient.ts          # Typed REST API client for all admin operations
│   └── stores/adminStore.svelte.ts # Svelte 5 reactive store for administrative telemetry
└── routes/
    └── admin/
        └── +page.svelte            # Production-grade 10-section Owner Control Center UI
```

---

## 3. Verification & Test Results

### Backend Automated Unit Tests (`backend/test_phase2k_owner_control_center.py`):
```
collected 8 items

backend/test_phase2k_owner_control_center.py::test_bootstrap_owner_and_anti_hijack PASSED [ 12%]
backend/test_phase2k_owner_control_center.py::test_user_suspension_and_self_suspension_guard PASSED [ 25%]
backend/test_phase2k_owner_control_center.py::test_role_change_and_last_owner_protection PASSED [ 37%]
backend/test_phase2k_owner_control_center.py::test_orphaned_media_cleanup_protection PASSED [ 50%]
backend/test_phase2k_owner_control_center.py::test_ai_service_governance_and_rate_limits PASSED [ 62%]
backend/test_phase2k_owner_control_center.py::test_feature_flag_evaluation PASSED [ 75%]
backend/test_phase2k_owner_control_center.py::test_maintenance_mode_toggle PASSED [ 87%]
backend/test_phase2k_owner_control_center.py::test_admin_audit_logging PASSED [100%]

======================== 8 passed, 1 warning in 2.13s =========================
```

### Regression Suites:
- `backend/test_phase2j4_broll_intelligence.py`: **5 / 5 passed**.
- `backend/test_phase2j5_audio_captions_finishing.py`: **6 / 6 passed**.

### Frontend Type Safety & Production Build:
- `svelte-check`: **0 errors and 0 warnings**.
- `npm run build`: **Vite v6 SSR bundle & client build passed with exit code 0** (output verified at `.svelte-kit/output`).

---

## 4. Conclusion & Next Steps

FRAMORA Phase 2K is fully integrated, rigorously verified, and operational. Platform owners now possess complete visibility, governance, and emergency response capabilities over the application. Ordinary creator workflows remain unimpeded, and all administrative actions are strictly audited.
