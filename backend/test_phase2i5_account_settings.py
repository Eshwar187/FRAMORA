"""
FRAMORA Phase 2I.5 Account Settings, Security & User Experience Tests.
Verifies profile updates, password changes with Argon2id, session revocation,
persisted user preferences, authoritative storage telemetry, and account deactivation safeguards.
"""

import pytest
import uuid
from datetime import datetime, timezone

from db.session import transactional_session, get_session
from db.models import User, Project, MediaAsset, RenderJob, RefreshToken
from auth.service import AuthService
from auth.security import verify_password


@pytest.fixture
def test_user():
    """Creates a unique test user for settings testing."""
    uid = str(uuid.uuid4())[:8]
    email = f"settings_{uid}@framora.creative"
    password = "MasterPassword2026!"
    with transactional_session() as session:
        user = AuthService.register_user(
            session=session,
            email=email,
            password=password,
            full_name="Alpha Studio"
        )
        user_id = user.id

    yield {"id": user_id, "email": email, "password": password}

    # Cleanup
    with transactional_session() as session:
        u = session.get(User, user_id)
        if u:
            session.delete(u)


def test_profile_update_and_metadata(test_user):
    """Verifies updating creator/studio name, bio, and studio handle."""
    with transactional_session() as session:
        updated = AuthService.update_profile(
            session=session,
            user_id=test_user["id"],
            full_name="Apex Cinema Studio",
            bio="Award-winning post-production laboratory.",
            studio_handle="apex-cinema"
        )
        assert updated.full_name == "Apex Cinema Studio"
        assert updated.preferences_json.get("bio") == "Award-winning post-production laboratory."
        assert updated.preferences_json.get("studio_handle") == "apex-cinema"

    # Verify retrieval
    with get_session() as session:
        u = AuthService.get_user_by_id(session, test_user["id"])
        assert u.full_name == "Apex Cinema Studio"
        assert u.preferences_json.get("studio_handle") == "apex-cinema"


def test_password_change_verification_and_revocation(test_user):
    """
    Verifies:
    1. Incorrect current password is rejected.
    2. Identical new password is rejected.
    3. Short password is rejected.
    4. Valid change updates password with Argon2id and revokes active refresh tokens.
    """
    with transactional_session() as session:
        # Issue an active refresh token
        tokens = AuthService.issue_tokens(AuthService.get_user_by_id(session, test_user["id"]), session=session)
        assert "refresh_token" in tokens

        # 1. Incorrect current password rejected
        with pytest.raises(ValueError, match="Current password verification failed"):
            AuthService.change_password(
                session=session,
                user_id=test_user["id"],
                current_password="WrongPassword123!",
                new_password="NewSecurePassword2026!"
            )

        # 2. Identical new password rejected
        with pytest.raises(ValueError, match="must be distinct"):
            AuthService.change_password(
                session=session,
                user_id=test_user["id"],
                current_password=test_user["password"],
                new_password=test_user["password"]
            )

        # 3. Short password rejected
        with pytest.raises(ValueError, match="at least 8 characters"):
            AuthService.change_password(
                session=session,
                user_id=test_user["id"],
                current_password=test_user["password"],
                new_password="short"
            )

        # 4. Valid password change
        new_pass = "VantageVault999!"
        u = AuthService.change_password(
            session=session,
            user_id=test_user["id"],
            current_password=test_user["password"],
            new_password=new_pass
        )
        assert verify_password(new_pass, u.hashed_password)
        assert u.password_changed_at is not None

        # Confirm old refresh token is marked revoked
        from sqlalchemy import select
        refresh_records = session.execute(
            select(RefreshToken).where(RefreshToken.user_id == test_user["id"])
        ).scalars().all()
        assert all(r.is_revoked for r in refresh_records)

        # Confirm user can authenticate with the new password
        auth_success = AuthService.authenticate_user(session, test_user["email"], new_pass)
        assert auth_success is not None
        assert auth_success.id == test_user["id"]


def test_revoke_all_sessions(test_user):
    """Verifies that revoking all sessions marks all active tokens as revoked."""
    with transactional_session() as session:
        u = AuthService.get_user_by_id(session, test_user["id"])
        # Issue 3 distinct session tokens
        AuthService.issue_tokens(u, session=session)
        AuthService.issue_tokens(u, session=session)
        AuthService.issue_tokens(u, session=session)

        # Revoke all sessions
        res = AuthService.revoke_all_user_sessions(session, test_user["id"])
        assert res is True

        # Verify all are revoked
        from sqlalchemy import select
        records = session.execute(
            select(RefreshToken).where(RefreshToken.user_id == test_user["id"])
        ).scalars().all()
        assert len(records) >= 3
        assert all(r.is_revoked for r in records)


def test_preferences_persistence_and_defaults(test_user):
    """Verifies reading studio defaults and updating preference overrides."""
    with get_session() as session:
        # Default preferences
        prefs = AuthService.get_user_preferences(session, test_user["id"])
        assert prefs["default_aspect_ratio"] == "16:9"
        assert prefs["default_fps"] == 30
        assert prefs["preferred_preview_quality"] == "720p"
        assert prefs["snap_to_grid"] is True

    # Update preferences
    with transactional_session() as session:
        updated = AuthService.update_user_preferences(
            session=session,
            user_id=test_user["id"],
            new_preferences={
                "default_aspect_ratio": "9:16",
                "default_fps": 60,
                "preferred_preview_quality": "1080p",
                "snap_to_grid": False
            }
        )
        assert updated["default_aspect_ratio"] == "9:16"
        assert updated["default_fps"] == 60
        assert updated["preferred_preview_quality"] == "1080p"
        assert updated["snap_to_grid"] is False

    # Verify persistent retrieval
    with get_session() as session:
        retrieved = AuthService.get_user_preferences(session, test_user["id"])
        assert retrieved["default_aspect_ratio"] == "9:16"
        assert retrieved["default_fps"] == 60
        assert retrieved["preferred_preview_quality"] == "1080p"
        assert retrieved["snap_to_grid"] is False


def test_authoritative_storage_metrics(test_user):
    """Verifies authoritative storage telemetry calculation."""
    with transactional_session() as session:
        # Create a project and asset for this user
        proj = Project(
            title="Interview Master",
            user_id=test_user["id"],
            current_version_number=1
        )
        session.add(proj)
        session.commit()

        asset = MediaAsset(
            project_id=proj.id,
            user_id=test_user["id"],
            original_filename="raw_interview.mp4",
            content_sha256="abcdef1234567890abcdef1234567890abcdef1234567890abcdef1234567890",
            file_size_bytes=50 * 1024 * 1024, # 50 MB
            duration_seconds=60.0,
            indexing_status="ready"
        )
        session.add(asset)
        session.commit()

        metrics = AuthService.get_authoritative_storage(session, test_user["id"])
        assert metrics["total_quota_bytes"] == 5368709120
        assert metrics["used_asset_bytes"] == 50 * 1024 * 1024
        assert metrics["asset_count"] >= 1
        assert metrics["available_bytes"] < metrics["total_quota_bytes"]


def test_account_deactivation_safeguard(test_user):
    """
    Verifies:
    1. Incorrect password halts deactivation.
    2. Missing/invalid confirmation text halts deactivation.
    3. Correct inputs deactivate account, revoke sessions, and soft-delete user projects.
    """
    with transactional_session() as session:
        # Create a project owned by this user
        proj = Project(
            title="Active Cinema Cut",
            user_id=test_user["id"],
            current_version_number=1
        )
        session.add(proj)
        session.commit()
        proj_id = proj.id

        # 1. Bad password
        with pytest.raises(ValueError, match="Incorrect password"):
            AuthService.deactivate_user_account(
                session=session,
                user_id=test_user["id"],
                current_password="WrongPassword123!",
                confirmation_text="DELETE MY STUDIO ACCOUNT"
            )

        # 2. Bad confirmation text
        with pytest.raises(ValueError, match="Confirmation text must exactly match"):
            AuthService.deactivate_user_account(
                session=session,
                user_id=test_user["id"],
                current_password=test_user["password"],
                confirmation_text="delete"
            )

        # 3. Successful deactivation
        success = AuthService.deactivate_user_account(
            session=session,
            user_id=test_user["id"],
            current_password=test_user["password"],
            confirmation_text="DELETE MY STUDIO ACCOUNT"
        )
        assert success is True

    # Verify user state is deactivated
    with get_session() as session:
        u = session.get(User, test_user["id"])
        assert u.is_active is False
        assert u.deleted_at is not None

        # Verify authentication fails for deactivated user
        login_res = AuthService.authenticate_user(session, test_user["email"], test_user["password"])
        assert login_res is None

        # Verify project is soft-deleted
        p = session.get(Project, proj_id)
        assert p.deleted_at is not None
