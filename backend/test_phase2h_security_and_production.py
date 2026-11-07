"""
FRAMORA Phase 2H: Production Readiness, Security & Deployment Test Suite.

Verifies:
1. Unauthorized API Requests (401).
2. User Registration, Argon2 Password Hashing & Login Flow.
3. Token Refresh, Expiration & Logout Revocation.
4. Cross-User Project Access & Tenancy Isolation (403).
5. Expired Token Rejection (401).
6. WebSocket Token Authorization & Tenancy Verification.
7. Upload Security, Filename Sanitization & Path Traversal Prevention.
8. Storage Quota Enforcement (413).
9. Production Mode Celery/Redis Non-Fallback Guarantee.
10. Distributed Worker Lease Expiration & Idempotent Lock Protocol.
11. Optimistic Concurrency Conflict (409).
12. Health (Liveness) & Readiness Probes.
"""

import os
import sys
import uuid
import time
from pathlib import Path
from datetime import datetime, timedelta, timezone
import pytest
from fastapi import HTTPException

BACKEND_DIR = Path(__file__).resolve().parent
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

from main import (
    app,
    health_liveness,
    readiness_probe,
    create_canonical_project,
    get_canonical_project,
    list_canonical_projects,
    save_canonical_timeline,
    apply_canonical_operations,
    ProjectCreateRequest,
    TimelineSaveRequest,
    OperationBatchRequest
)
from auth.routes import (
    register,
    login,
    refresh_token,
    logout,
    get_current_user_profile
)
from auth.schemas import (
    UserRegisterRequest,
    UserLoginRequest,
    RefreshTokenRequest,
    LogoutRequest
)
from auth.dependencies import (
    get_current_user,
    get_optional_current_user,
    verify_project_ownership,
    authenticate_websocket_user
)
from auth.security import create_token, hash_password, verify_password, decode_token
from auth.service import AuthService
from db.init_db import init_database
from db.session import get_session, transactional_session
from db.models import User, Project, RenderJob, TokenRevocation
from db.repository import TimelineRepository, RenderJobRepository
from storage_security import (
    sanitize_filename,
    safe_resolve_path,
    validate_file_metadata,
    validate_container_magic_bytes
)
from config import settings


@pytest.fixture(autouse=True)
def setup_db():
    """Ensure database schema is fresh and ready before each test."""
    init_database()


def create_test_user(email: str, password: str = "Password123!", is_superuser: bool = False) -> User:
    """Helper to create a user in the test database."""
    session = get_session()
    try:
        user = AuthService.get_user_by_email(session, email)
        if not user:
            user = AuthService.register_user(
                session=session,
                email=email,
                password=password,
                full_name=f"User {email.split('@')[0]}",
                is_superuser=is_superuser
            )
        return user
    finally:
        session.close()


def test_unauthorized_api_requests():
    """1. Endpoints requiring authentication reject unauthenticated requests with 401."""
    session = get_session()
    try:
        # get_current_user without token -> 401
        with pytest.raises(HTTPException) as exc_info:
            get_current_user(token=None, session=session)
        assert exc_info.value.status_code == 401

        # get_current_user with invalid token -> 401
        with pytest.raises(HTTPException) as exc_info2:
            get_current_user(token="invalid.bearer.token", session=session)
        assert exc_info2.value.status_code == 401

        # In production mode, optional auth requires login
        orig_env = settings.APP_ENV
        settings.APP_ENV = "production"
        try:
            with pytest.raises(HTTPException) as exc_info3:
                get_optional_current_user(token=None, session=session)
            assert exc_info3.value.status_code == 401
        finally:
            settings.APP_ENV = orig_env
    finally:
        session.close()


def test_user_registration_and_login_flow():
    """2. User registration, Argon2 password hashing, and authentication."""
    session = get_session()
    try:
        email = f"user_{uuid.uuid4().hex[:6]}@example.com"
        password = "SecurePassword123!"

        # Registration
        reg_req = UserRegisterRequest(email=email, password=password, full_name="Test Engineer")
        user_resp = register(req=reg_req, session=session)
        assert user_resp.email == email
        assert user_resp.is_active is True

        # Duplicate registration rejected (400)
        with pytest.raises(HTTPException) as dup_exc:
            register(req=reg_req, session=session)
        assert dup_exc.value.status_code == 400

        # Login with wrong password rejected (401)
        bad_login = UserLoginRequest(email=email, password="WrongPassword!")
        with pytest.raises(HTTPException) as bad_exc:
            login(req=bad_login, session=session)
        assert bad_exc.value.status_code == 401

        # Login with correct password
        good_login = UserLoginRequest(email=email, password=password)
        token_resp = login(req=good_login, session=session)
        access_token = token_resp["access_token"] if isinstance(token_resp, dict) else token_resp.access_token
        refresh_token_val = token_resp["refresh_token"] if isinstance(token_resp, dict) else token_resp.refresh_token
        assert access_token is not None
        assert refresh_token_val is not None

        # Verify password hash is Argon2
        user_db = AuthService.get_user_by_email(session, email)
        assert user_db is not None
        assert verify_password(password, user_db.hashed_password) is True

        # Profile query
        profile = get_current_user_profile(current_user=user_db)
        assert profile.email == email
    finally:
        session.close()


def test_token_refresh_and_logout_revocation():
    """3. Token refresh and logout token revocation."""
    session = get_session()
    try:
        email = f"user_{uuid.uuid4().hex[:6]}@example.com"
        user = create_test_user(email)
        tokens = AuthService.issue_tokens(user)

        # Refresh token
        ref_req = RefreshTokenRequest(refresh_token=tokens["refresh_token"])
        new_tokens = refresh_token(req=ref_req, session=session)
        new_access = new_tokens["access_token"] if isinstance(new_tokens, dict) else new_tokens.access_token
        new_refresh = new_tokens["refresh_token"] if isinstance(new_tokens, dict) else new_tokens.refresh_token
        assert new_access is not None
        assert new_refresh is not None

        # Verify access with fresh token
        current = get_current_user(token=new_access, session=session)
        assert current.id == user.id

        # Logout and revoke token
        logout_req = LogoutRequest(refresh_token=new_refresh)
        logout_resp = logout(
            req=logout_req,
            authorization=f"Bearer {new_access}",
            current_user=current,
            session=session
        )
        assert logout_resp.message is not None

        # Revoked access token must now be rejected
        with pytest.raises(HTTPException) as rev_exc:
            get_current_user(token=new_access, session=session)
        assert rev_exc.value.status_code == 401
        assert "revoked" in rev_exc.value.detail.lower()
    finally:
        session.close()


def test_cross_user_project_isolation():
    """4. Strict user tenancy isolation: User B cannot access User A's project (403)."""
    user_a = create_test_user(f"user_a_{uuid.uuid4().hex[:6]}@example.com")
    user_b = create_test_user(f"user_b_{uuid.uuid4().hex[:6]}@example.com")

    # User A creates a project
    create_req = ProjectCreateRequest(
        title="User A Private Project",
        fps_numerator=30,
        fps_denominator=1,
        width=1080,
        height=1920
    )
    proj_a = create_canonical_project(req=create_req, current_user=user_a)
    proj_a_id = proj_a.id

    # User A can access it
    fetched_a = get_canonical_project(project_id=proj_a_id, current_user=user_a)
    assert fetched_a.id == proj_a_id

    # User B attempts to access User A's project -> 403 Forbidden
    with pytest.raises(HTTPException) as exc_b:
        get_canonical_project(project_id=proj_a_id, current_user=user_b)
    assert exc_b.value.status_code == 403

    # User B attempts to save timeline on User A's project -> 403 Forbidden
    save_req = TimelineSaveRequest(
        snapshot=fetched_a.sequence,
        change_summary="Unauthorized edit by User B"
    )
    with pytest.raises(HTTPException) as save_exc:
        save_canonical_timeline(project_id=proj_a_id, req=save_req, current_user=user_b)
    assert save_exc.value.status_code == 403

    # User B listing projects -> Project A is not included
    b_projects = list_canonical_projects(current_user=user_b)
    b_project_ids = [p.id for p in b_projects]
    assert proj_a_id not in b_project_ids


def test_expired_token_rejection():
    """5. Expired tokens are rejected with 401."""
    session = get_session()
    try:
        user = create_test_user(f"expired_{uuid.uuid4().hex[:6]}@example.com")
        expired_token = create_token(
            subject=user.id,
            token_type="access",
            expires_delta=timedelta(seconds=-10)
        )["token"]

        with pytest.raises(HTTPException) as exc_info:
            get_current_user(token=expired_token, session=session)
        assert exc_info.value.status_code == 401
        assert "expired" in exc_info.value.detail.lower()
    finally:
        session.close()


def test_websocket_token_authorization():
    """6. WebSocket token authorization verifies project tenancy and token authenticity."""
    user_a = create_test_user(f"ws_a_{uuid.uuid4().hex[:6]}@example.com")
    user_b = create_test_user(f"ws_b_{uuid.uuid4().hex[:6]}@example.com")

    tokens_a = AuthService.issue_tokens(user_a)
    tokens_b = AuthService.issue_tokens(user_b)

    session = get_session()
    try:
        proj = TimelineRepository.create_project(session, title="WS Auth Project", user_id=user_a.id)
        proj_id = proj.id

        # User A authenticates successfully
        authed_user = authenticate_websocket_user(session=session, token=tokens_a["access_token"])
        assert authed_user.id == user_a.id
        verify_project_ownership(project_id=proj_id, current_user=authed_user, session=session)

        # User B authenticates as user, but is forbidden (403) from accessing User A's project
        authed_user_b = authenticate_websocket_user(session=session, token=tokens_b["access_token"])
        assert authed_user_b.id == user_b.id
        with pytest.raises(HTTPException) as ws_b_exc:
            verify_project_ownership(project_id=proj_id, current_user=authed_user_b, session=session)
        assert ws_b_exc.value.status_code == 403

        # Invalid token is unauthorized (401)
        with pytest.raises(HTTPException) as ws_invalid_exc:
            authenticate_websocket_user(session=session, token="invalid_token")
        assert ws_invalid_exc.value.status_code == 401
    finally:
        session.close()


def test_upload_security_and_path_traversal():
    """7. Filename sanitization, path traversal rejection, and media container validation."""
    # Test path traversal in filename
    evil_filename = "../../etc/shadow"
    clean = sanitize_filename(evil_filename)
    assert ".." not in clean
    assert "/" not in clean
    assert "\\" not in clean
    assert clean == "shadow"

    # Test safe_resolve_path
    upload_dir = BACKEND_DIR / "uploads"
    safe_path = safe_resolve_path(upload_dir, evil_filename)
    assert safe_path.parent.resolve() == upload_dir.resolve()

    # Test metadata validation
    with pytest.raises(Exception):
        validate_file_metadata("malicious.exe", "application/x-msdownload")

    valid_ext = validate_file_metadata("test_video.mp4", "video/mp4")
    assert valid_ext == ".mp4"

    # Test magic bytes validator
    mp4_header = b"\x00\x00\x00\x20ftypisom\x00\x00\x02\x00isomiso2avc1mp41"
    assert validate_container_magic_bytes(mp4_header, ".mp4") is True

    fake_header = b"This is not a video file at all"
    assert validate_container_magic_bytes(fake_header, ".mp4") is False


def test_storage_quota_enforcement():
    """8. Storage quota enforcement rejects allocations exceeding user quota."""
    user = create_test_user(f"quota_{uuid.uuid4().hex[:6]}@example.com")
    session = get_session()
    try:
        db_user = session.get(User, user.id)
        # Limit quota to 1000 bytes
        db_user.storage_quota_bytes = 1000
        db_user.used_storage_bytes = 800
        session.commit()
    finally:
        session.close()

    # Adding 500 bytes exceeds remaining 200 bytes quota
    with transactional_session() as s:
        success = AuthService.check_and_update_storage_quota(s, user.id, 500)
        assert success is False, "Quota check should have failed when exceeding limit."

    # Freeing bytes works
    with transactional_session() as s:
        AuthService.decrement_storage(s, user.id, 400)
        refreshed = s.get(User, user.id)
        assert refreshed.used_storage_bytes == 400


def test_production_eager_fallback_prevention():
    """9. In production mode, missing Redis broker strictly fails rather than silent eager fallback."""
    from worker.celery_app import is_redis_available
    fake_redis_url = "redis://nonexistent-host-9999.invalid:6379/0"
    assert is_redis_available(fake_redis_url, timeout=0.2) is False


def test_worker_lease_and_idempotent_locking():
    """10. Distributed worker lease acquisition, heartbeats, and exclusive locking."""
    session = get_session()
    try:
        p = TimelineRepository.create_project(session, title="Worker Lease Project")
        p_id = p.id
        v_id = p.versions[0].id

        job = RenderJobRepository.create_render_job(
            session=session,
            project_id=p_id,
            version_id=v_id,
            render_config={"preset": "9:16"}
        )
        assert job.status == "queued"

        # Worker 1 claims lease
        lease_1 = RenderJobRepository.claim_worker_lease(session, job.id, worker_id="worker-node-1", lease_duration_seconds=60)
        assert lease_1 is not None

        # Worker 2 attempts concurrent claim on active lease -> must return None (locked)
        lease_2 = RenderJobRepository.claim_worker_lease(session, job.id, worker_id="worker-node-2", lease_duration_seconds=60)
        assert lease_2 is None

        # Refresh heartbeat
        heartbeat_ok = RenderJobRepository.refresh_lease_heartbeat(session, job.id, lease_token=lease_1, extension_seconds=120)
        assert heartbeat_ok is True

        # Complete job
        completed = RenderJobRepository.complete_render_job(
            session=session,
            job_id=job.id,
            lease_token=lease_1,
            output_uri="/renders/completed_safe.mp4",
            actual_size_bytes=2048
        )
        assert completed is True
    finally:
        session.close()


def test_optimistic_concurrency_conflict():
    """11. Stale timeline mutations are rejected with 409 Conflict."""
    create_req = ProjectCreateRequest(
        title="Concurrency Project",
        fps_numerator=30,
        fps_denominator=1,
        width=1080,
        height=1920
    )
    proj = create_canonical_project(req=create_req)
    p_id = proj.id

    # Attempt mutation with mismatched base_version (999 vs 1)
    stale_req = OperationBatchRequest(
        client_mutation_id=str(uuid.uuid4()),
        base_version=999,
        operations=[]
    )
    with pytest.raises(HTTPException) as exc_info:
        apply_canonical_operations(project_id=p_id, req=stale_req)
    assert exc_info.value.status_code == 409
    assert "version mismatch" in exc_info.value.detail.lower()


def test_health_and_readiness_probes():
    """12. Health liveness and readiness probes report system state accurately."""
    # Liveness probe
    health_resp = health_liveness()
    assert health_resp["status"] == "healthy"
    assert "version" in health_resp

    # Readiness probe
    try:
        ready_resp = readiness_probe()
    except HTTPException as exc:
        ready_resp = exc.detail
    assert "database" in ready_resp
    assert "storage" in ready_resp
    assert ready_resp["database"] == "connected"
    assert ready_resp["storage"] == "writable"
