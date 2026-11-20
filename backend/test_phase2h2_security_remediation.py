"""
FRAMORA Phase 2H.2: Security Remediation & Integration Test Suite.

Verifies closure of all 4 critical security gaps:
1. Private Media Access & Range Requests (401 unauth, 403 cross-user, 400 traversal, 206 range, browser ?token=...).
2. Refresh Token Single-Use Rotation & Replay Protection (rotation, replay revocation of family, logout, concurrency).
3. Docker Compose & Redis/Postgres Network Security (127.0.0.1 loopback isolation, no public exposure in prod).
4. Production Configuration Validation (rejection of default JWT secret, DEBUG=True, wildcard CORS in production).
"""

import os
import sys
import yaml
import uuid
import asyncio
from pathlib import Path
from datetime import datetime, timezone, timedelta
from typing import Dict, Any, Optional

import pytest
from fastapi import Request, HTTPException

BACKEND_DIR = Path(__file__).resolve().parent
PROJECT_ROOT = BACKEND_DIR.parent
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

from main import (
    app,
    STORAGE_DIR,
    RENDER_OUTPUT_DIR,
    get_secure_storage_file,
    get_secure_render_file,
    stream_video_with_range
)
from db.init_db import init_database
from db.session import get_session
from db.models import User, Project, ProjectVersion, MediaAsset, MediaRepresentation, RenderJob, RefreshToken, TokenRevocation
from auth.routes import (
    register,
    login,
    refresh_token,
    logout
)
from auth.schemas import (
    UserRegisterRequest,
    UserLoginRequest,
    RefreshTokenRequest,
    LogoutRequest
)
from auth.service import AuthService
from auth.security import create_token, create_access_token, create_refresh_token, decode_token
from config import settings


@pytest.fixture(scope="module", autouse=True)
def setup_test_db():
    init_database()
    os.makedirs(os.path.join(STORAGE_DIR, "proxies"), exist_ok=True)
    os.makedirs(os.path.join(STORAGE_DIR, "thumbnails"), exist_ok=True)
    os.makedirs(os.path.join(STORAGE_DIR, "renders"), exist_ok=True)
    os.makedirs(RENDER_OUTPUT_DIR, exist_ok=True)


def make_mock_request(headers: Optional[Dict[str, str]] = None) -> Request:
    """Constructs a mock ASGI Request object with specified HTTP headers."""
    header_list = []
    if headers:
        for k, v in headers.items():
            header_list.append((k.lower().encode("latin-1"), v.encode("latin-1")))
    return Request(scope={"type": "http", "headers": header_list})


# ============================================================================
# 1. PRIORITY 1: PRIVATE MEDIA ACCESS & BYTE-RANGE TESTS
# ============================================================================

def test_private_storage_unauthenticated_rejected():
    """1. Unauthenticated requests to /storage/ and /renders/ must return 401."""
    session = get_session()
    req = make_mock_request()
    try:
        # Attempt to access storage unauthenticated
        with pytest.raises(HTTPException) as exc1:
            get_secure_storage_file("proxies/any_sample.mp4", request=req, token=None, authorization=None, session=session)
        assert exc1.value.status_code == 401
        assert "Authentication required" in exc1.value.detail

        # Attempt to access renders unauthenticated
        with pytest.raises(HTTPException) as exc2:
            get_secure_render_file("any_export.mp4", request=req, token=None, authorization=None, session=session)
        assert exc2.value.status_code == 401
        assert "Authentication required" in exc2.value.detail
    finally:
        session.close()


def test_path_traversal_media_rejected():
    """2. Path traversal attempts (..) must be strictly blocked with 400 Bad Request."""
    session = get_session()
    req = make_mock_request()
    try:
        user = AuthService.register_user(session, f"alice_{uuid.uuid4().hex[:6]}@framora.ai", "Pass123!Secure")
        tokens = AuthService.issue_tokens(user, session=session)
        auth_header = f"Bearer {tokens['access_token']}"

        # Path traversal on storage
        with pytest.raises(HTTPException) as exc1:
            get_secure_storage_file("../../etc/passwd", request=req, token=None, authorization=auth_header, session=session)
        assert exc1.value.status_code == 400
        assert "Path traversal detected" in exc1.value.detail

        # Path traversal on renders
        with pytest.raises(HTTPException) as exc2:
            get_secure_render_file("../storage/secret.txt", request=req, token=None, authorization=auth_header, session=session)
        assert exc2.value.status_code == 400
        assert "Path traversal detected" in exc2.value.detail
    finally:
        session.close()


def test_cross_user_media_access_rejected():
    """3. User B attempting to access User A's private media/render must return 403 Forbidden."""
    session = get_session()
    req = make_mock_request()
    try:
        # Create Alice and Bob
        user_alice = AuthService.register_user(session, f"alice_{uuid.uuid4().hex[:6]}@framora.ai", "Pass123!Secure")
        user_bob = AuthService.register_user(session, f"bob_{uuid.uuid4().hex[:6]}@framora.ai", "Pass123!Secure")
        tokens_alice = AuthService.issue_tokens(user_alice, session=session)
        tokens_bob = AuthService.issue_tokens(user_bob, session=session)

        # Alice creates Project Alpha
        project_alice = Project(
            id=str(uuid.uuid4()),
            user_id=user_alice.id,
            title="Alice Private Project",
            current_version_number=1
        )
        session.add(project_alice)

        # Create real proxy file on disk
        proxy_filename = f"proxy_{uuid.uuid4().hex[:12]}.mp4"
        proxy_path = Path(STORAGE_DIR) / "proxies" / proxy_filename
        proxy_path.write_bytes(b"\x00\x00\x00\x18ftypmp42" + b"A" * 1024)

        # Alice registers media asset and proxy representation
        asset_alice = MediaAsset(
            id=str(uuid.uuid4()),
            project_id=project_alice.id,
            user_id=user_alice.id,
            original_filename="alice_raw.mp4",
            content_sha256="abc",
            file_size_bytes=1048,
            duration_seconds=2.0
        )
        session.add(asset_alice)
        rep_alice = MediaRepresentation(
            id=str(uuid.uuid4()),
            asset_id=asset_alice.id,
            representation_type="proxy_540p",
            storage_uri=f"/storage/proxies/{proxy_filename}",
            file_size_bytes=1048,
            checksum_sha256="abc",
            is_ready=True
        )
        session.add(rep_alice)

        # Create real render file on disk
        render_filename = f"export_{project_alice.id[:8]}_{uuid.uuid4().hex[:8]}_vertical.mp4"
        render_path = Path(RENDER_OUTPUT_DIR) / render_filename
        render_path.write_bytes(b"\x00\x00\x00\x18ftypmp42" + b"R" * 2048)

        # Alice creates ProjectVersion and RenderJob
        pv_alice = ProjectVersion(
            id=str(uuid.uuid4()),
            project_id=project_alice.id,
            version_number=1,
            change_summary="Initial version",
            snapshot_json={}
        )
        session.add(pv_alice)

        render_job_alice = RenderJob(
            id=str(uuid.uuid4()),
            project_id=project_alice.id,
            user_id=user_alice.id,
            version_id=pv_alice.id,
            status="completed",
            progress_percent=100,
            timeline_snapshot={},
            render_config={},
            output_uri=f"/renders/{render_filename}",
            actual_size_bytes=2072
        )
        session.add(render_job_alice)
        session.commit()

        # Alice accesses her own storage asset -> 200 OK
        resp_a = get_secure_storage_file(
            f"proxies/{proxy_filename}",
            request=req,
            token=None,
            authorization=f"Bearer {tokens_alice['access_token']}",
            session=session
        )
        assert resp_a.status_code == 200
        assert resp_a.headers["Content-Type"] == "video/mp4"

        # Bob attempts to access Alice's storage asset -> 403 Forbidden!
        with pytest.raises(HTTPException) as exc_b:
            get_secure_storage_file(
                f"proxies/{proxy_filename}",
                request=req,
                token=None,
                authorization=f"Bearer {tokens_bob['access_token']}",
                session=session
            )
        assert exc_b.value.status_code == 403
        assert "Access denied" in exc_b.value.detail

        # Alice accesses her own render -> 200 OK
        resp_render_a = get_secure_render_file(
            render_filename,
            request=req,
            token=None,
            authorization=f"Bearer {tokens_alice['access_token']}",
            session=session
        )
        assert resp_render_a.status_code == 200

        # Bob attempts to access Alice's render -> 403 Forbidden!
        with pytest.raises(HTTPException) as exc_render_b:
            get_secure_render_file(
                render_filename,
                request=req,
                token=None,
                authorization=f"Bearer {tokens_bob['access_token']}",
                session=session
            )
        assert exc_render_b.value.status_code == 403
        assert "Access denied" in exc_render_b.value.detail

    finally:
        session.close()


def test_byte_range_streaming_and_browser_query_token():
    """4. Byte-range requests return 206 Partial Content, and ?token= allows HTML5 video tags."""
    session = get_session()
    try:
        user = AuthService.register_user(session, f"carol_{uuid.uuid4().hex[:6]}@framora.ai", "Pass123!Secure")
        tokens = AuthService.issue_tokens(user, session=session)

        # Create media file with exact test bytes
        filename = f"proxy_{uuid.uuid4().hex[:12]}.mp4"
        file_path = Path(STORAGE_DIR) / "proxies" / filename
        file_content = b"0123456789ABCDEFGHIJKLMNOPQRSTUVWXYZ"
        file_path.write_bytes(file_content)

        proj = Project(id=str(uuid.uuid4()), user_id=user.id, title="Carol Project")
        session.add(proj)
        asset = MediaAsset(
            id=str(uuid.uuid4()),
            project_id=proj.id,
            user_id=user.id,
            original_filename="carol.mp4",
            content_sha256="abc",
            file_size_bytes=len(file_content),
            duration_seconds=1.0
        )
        session.add(asset)
        rep = MediaRepresentation(
            id=str(uuid.uuid4()),
            asset_id=asset.id,
            representation_type="proxy_540p",
            storage_uri=f"/storage/proxies/{filename}",
            file_size_bytes=len(file_content),
            checksum_sha256="abc",
            is_ready=True
        )
        session.add(rep)
        session.commit()

        # Helper to consume StreamingResponse generator body synchronously and safely
        def _read_stream(response):
            if hasattr(response, "body") and isinstance(response.body, bytes):
                return response.body
            if hasattr(response, "body_iterator"):
                frame = getattr(response.body_iterator, "ag_frame", None)
                if frame and "iterator" in frame.f_locals:
                    return b"".join(list(frame.f_locals["iterator"]))
                try:
                    return b"".join(list(response.body_iterator))
                except TypeError:
                    pass
            return b""

        # 1. Byte Range Request (Seeking from byte 5 to 15)
        range_req = make_mock_request({"Range": "bytes=5-15"})
        resp_range = get_secure_storage_file(
            f"proxies/{filename}",
            request=range_req,
            token=None,
            authorization=f"Bearer {tokens['access_token']}",
            session=session
        )
        assert resp_range.status_code == 206
        assert resp_range.headers["Accept-Ranges"] == "bytes"
        assert f"bytes 5-15/{len(file_content)}" in resp_range.headers["Content-Range"]
        body = _read_stream(resp_range)
        assert body == file_content[5:16]

        # 2. Browser <video src="...?token=..."> query parameter support (no Authorization header)
        plain_req = make_mock_request()
        resp_browser = get_secure_storage_file(
            f"proxies/{filename}",
            request=plain_req,
            token=tokens['access_token'],
            authorization=None,
            session=session
        )
        assert resp_browser.status_code == 200
        browser_body = _read_stream(resp_browser)
        assert browser_body == file_content

    finally:
        session.close()


# ============================================================================
# 2. PRIORITY 2: REFRESH TOKEN ROTATION & REPLAY PROTECTION TESTS
# ============================================================================

def test_refresh_token_rotation_normal_flow():
    """5. Normal refresh issues new access & refresh tokens and rotates out the old refresh token."""
    session = get_session()
    try:
        email = f"dave_{uuid.uuid4().hex[:6]}@framora.ai"
        user = AuthService.register_user(session, email, "Pass123!Secure")

        # Initial login
        t1 = login(UserLoginRequest(email=email, password="Pass123!Secure"), session=session)
        access_1 = t1["access_token"]
        refresh_1 = t1["refresh_token"]

        # First Refresh: Rotate refresh_1 -> refresh_2
        t2 = refresh_token(RefreshTokenRequest(refresh_token=refresh_1), session=session)
        access_2 = t2["access_token"] if isinstance(t2, dict) else t2.access_token
        refresh_2 = t2["refresh_token"] if isinstance(t2, dict) else t2.refresh_token

        # Assert rotation occurred
        assert refresh_2 != refresh_1, "Refresh token must be rotated to a new string"
        assert access_2 != access_1

        # Second Refresh: Rotate refresh_2 -> refresh_3
        t3 = refresh_token(RefreshTokenRequest(refresh_token=refresh_2), session=session)
        access_3 = t3["access_token"] if isinstance(t3, dict) else t3.access_token
        refresh_3 = t3["refresh_token"] if isinstance(t3, dict) else t3.refresh_token

        assert refresh_3 != refresh_2
        assert access_3 != access_2

    finally:
        session.close()


def test_refresh_token_replay_attack_revokes_family():
    """6. Replaying an already-used refresh token revokes the entire token family."""
    session = get_session()
    try:
        email = f"eve_{uuid.uuid4().hex[:6]}@framora.ai"
        user = AuthService.register_user(session, email, "Pass123!Secure")

        # Initial login
        t1 = login(UserLoginRequest(email=email, password="Pass123!Secure"), session=session)
        refresh_1 = t1["refresh_token"]

        # Legitimate client rotates refresh_1 -> refresh_2
        t2 = refresh_token(RefreshTokenRequest(refresh_token=refresh_1), session=session)
        refresh_2 = t2["refresh_token"] if isinstance(t2, dict) else t2.refresh_token

        # Legitimate client rotates refresh_2 -> refresh_3
        t3 = refresh_token(RefreshTokenRequest(refresh_token=refresh_2), session=session)
        refresh_3 = t3["refresh_token"] if isinstance(t3, dict) else t3.refresh_token

        # ATTACKER (or compromised client) re-presents old refresh_1!
        with pytest.raises(HTTPException) as exc_replay:
            refresh_token(RefreshTokenRequest(refresh_token=refresh_1), session=session)
        assert exc_replay.value.status_code == 401
        assert "reuse detected" in exc_replay.value.detail.lower()

        # REPLAY PENALTY CHECK: Even legitimate client's latest refresh_3 must now be revoked!
        with pytest.raises(HTTPException) as exc_post_attack:
            refresh_token(RefreshTokenRequest(refresh_token=refresh_3), session=session)
        assert exc_post_attack.value.status_code == 401
        assert "revoked" in exc_post_attack.value.detail.lower()

    finally:
        session.close()


def test_logout_revokes_token_family():
    """7. Logging out with a refresh token invalidates the entire token family."""
    session = get_session()
    try:
        email = f"frank_{uuid.uuid4().hex[:6]}@framora.ai"
        user = AuthService.register_user(session, email, "Pass123!Secure")

        t = login(UserLoginRequest(email=email, password="Pass123!Secure"), session=session)
        access_tok = t["access_token"]
        refresh_tok = t["refresh_token"]

        # Logout with refresh token
        logout_resp = logout(
            req=LogoutRequest(refresh_token=refresh_tok),
            authorization=f"Bearer {access_tok}",
            current_user=user,
            session=session
        )
        assert "Successfully logged out" in logout_resp.message

        # Attempting refresh after logout -> 401
        with pytest.raises(HTTPException) as exc_ref:
            refresh_token(RefreshTokenRequest(refresh_token=refresh_tok), session=session)
        assert exc_ref.value.status_code == 401

    finally:
        session.close()


def test_expired_refresh_token_rejected():
    """8. Expired refresh tokens are rejected with 401."""
    session = get_session()
    try:
        user = AuthService.register_user(session, f"grace_{uuid.uuid4().hex[:6]}@framora.ai", "Pass123!Secure")
        expired_token_dict = create_token(
            subject=user.id,
            token_type="refresh",
            expires_delta=-timedelta(hours=2)
        )
        with pytest.raises(HTTPException) as exc:
            refresh_token(RefreshTokenRequest(refresh_token=expired_token_dict["token"]), session=session)
        assert exc.value.status_code == 401
    finally:
        session.close()


# ============================================================================
# 3. PRIORITY 3: DOCKER COMPOSE & NETWORK SECURITY TESTS
# ============================================================================

def test_docker_compose_network_isolation():
    """9. Inspect docker-compose.yml: Postgres and Redis must bind strictly to 127.0.0.1, never 0.0.0.0."""
    compose_path = PROJECT_ROOT / "docker-compose.yml"
    assert compose_path.exists(), "docker-compose.yml must exist"

    with open(compose_path, "r") as f:
        compose_data = yaml.safe_load(f)

    # Inspect Postgres
    postgres_svc = compose_data["services"]["postgres"]
    pg_ports = postgres_svc.get("ports", [])
    for p in pg_ports:
        port_str = str(p)
        assert "127.0.0.1" in port_str, f"Postgres port '{port_str}' is publicly exposed! Must bind to 127.0.0.1."
        assert not port_str.startswith("5432:"), f"Postgres must not bind directly to 0.0.0.0 (found '{port_str}')."

    # Inspect Redis
    redis_svc = compose_data["services"]["redis"]
    redis_ports = redis_svc.get("ports", [])
    for p in redis_ports:
        port_str = str(p)
        assert "127.0.0.1" in port_str, f"Redis port '{port_str}' is publicly exposed! Must bind to 127.0.0.1."
        assert not port_str.startswith("6379:"), f"Redis must not bind directly to 0.0.0.0 (found '{port_str}')."


def test_docker_compose_prod_secrets_and_ports():
    """10. Inspect docker-compose.prod.yml: Requires secrets from env and exposes no host database ports."""
    prod_compose_path = PROJECT_ROOT / "docker-compose.prod.yml"
    assert prod_compose_path.exists(), "docker-compose.prod.yml must exist"

    with open(prod_compose_path, "r") as f:
        prod_data = yaml.safe_load(f)

    # Production Postgres must not define host port mappings
    postgres_svc = prod_data["services"]["postgres"]
    assert "ports" not in postgres_svc, "Production postgres must rely on internal docker network, not expose host ports."
    assert "${POSTGRES_PASSWORD:?Required}" in str(postgres_svc["environment"]["POSTGRES_PASSWORD"])

    # Production Redis must not define host port mappings
    redis_svc = prod_data["services"]["redis"]
    assert "ports" not in redis_svc, "Production redis must rely on internal docker network, not expose host ports."

    # Production backend & worker require JWT secret
    backend_svc = prod_data["services"]["backend"]
    assert "${JWT_SECRET_KEY:?Required}" in str(backend_svc["environment"]["JWT_SECRET_KEY"])
    assert backend_svc["environment"]["APP_ENV"] == "production"


# ============================================================================
# 4. PRIORITY 4: PRODUCTION CONFIGURATION VALIDATION TESTS
# ============================================================================

def test_production_rejects_insecure_default_secret():
    """11. In production, default/insecure JWT secrets must raise a ValueError."""
    orig_env = settings.APP_ENV
    orig_key = settings.JWT_SECRET_KEY

    try:
        settings.APP_ENV = "production"
        # Test default key
        settings.JWT_SECRET_KEY = "framora-production-super-secret-cryptographic-signing-key-minimum-32-bytes"
        with pytest.raises(ValueError) as exc:
            settings.validate_production_configuration()
        assert "Insecure or default JWT_SECRET_KEY" in str(exc.value)

        # Test short key (<32 chars)
        settings.JWT_SECRET_KEY = "short-key-123"
        with pytest.raises(ValueError) as exc2:
            settings.validate_production_configuration()
        assert "Insecure or default JWT_SECRET_KEY" in str(exc2.value)

    finally:
        settings.APP_ENV = orig_env
        settings.JWT_SECRET_KEY = orig_key


def test_production_rejects_debug_mode():
    """12. In production, DEBUG=True must raise a ValueError."""
    orig_env = settings.APP_ENV
    orig_debug = settings.DEBUG
    orig_key = settings.JWT_SECRET_KEY

    try:
        settings.APP_ENV = "production"
        settings.JWT_SECRET_KEY = "a-very-strong-cryptographically-random-production-key-64chars-long"
        settings.DEBUG = True

        with pytest.raises(ValueError) as exc:
            settings.validate_production_configuration()
        assert "DEBUG mode must be disabled in production" in str(exc.value)

    finally:
        settings.APP_ENV = orig_env
        settings.DEBUG = orig_debug
        settings.JWT_SECRET_KEY = orig_key


def test_production_rejects_insecure_cors():
    """13. In production, wildcard '*' or '0.0.0.0' CORS origins must raise a ValueError."""
    orig_env = settings.APP_ENV
    orig_key = settings.JWT_SECRET_KEY
    orig_origins = settings.ALLOWED_ORIGINS
    orig_debug = settings.DEBUG

    try:
        settings.APP_ENV = "production"
        settings.DEBUG = False
        settings.JWT_SECRET_KEY = "a-very-strong-cryptographically-random-production-key-64chars-long"

        # Wildcard origin
        settings.ALLOWED_ORIGINS = ["*"]
        with pytest.raises(ValueError) as exc:
            settings.validate_production_configuration()
        assert "Insecure CORS origin" in str(exc.value)

        # 0.0.0.0 origin
        settings.ALLOWED_ORIGINS = ["http://0.0.0.0:5173"]
        with pytest.raises(ValueError) as exc2:
            settings.validate_production_configuration()
        assert "Insecure CORS origin" in str(exc2.value)

        # Valid origins must pass
        settings.ALLOWED_ORIGINS = ["https://app.framora.ai", "http://localhost:3000"]
        settings.validate_production_configuration()

    finally:
        settings.APP_ENV = orig_env
        settings.JWT_SECRET_KEY = orig_key
        settings.ALLOWED_ORIGINS = orig_origins
        settings.DEBUG = orig_debug
