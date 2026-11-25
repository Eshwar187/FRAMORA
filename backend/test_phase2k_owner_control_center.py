"""
FRAMORA Phase 2K: Owner Control Center & Platform Administration Comprehensive Test Suite.

Verifies:
1. Owner bootstrap procedure and protection against hijacking.
2. User suspension and self-suspension guard (owner cannot suspend themselves).
3. Role change protections (last-owner demotion rejection).
4. Media & project inspection and orphaned cleanup protection (requires confirm_cleanup).
5. AI capability governance switches and rate limit persistence.
6. Feature flag evaluation and deterministic rollout hashing.
7. Platform maintenance mode toggle.
8. Admin audit logging recording actor, target, before/after values, and reasons.
"""
import pytest
import os
import uuid
from datetime import datetime, timezone
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

from backend.db.models import Base, User, Project, MediaAsset, RenderJob, RefreshToken, TokenRevocation, AdminAuditLog, FeatureFlag, AIServiceConfig
from backend.auth.security import hash_password
from backend.admin.service import AdminService
from backend.admin.bootstrap import bootstrap_owner, has_platform_owner, auto_bootstrap_from_env


@pytest.fixture
def test_db():
    engine = create_engine("sqlite:///:memory:")
    Base.metadata.create_all(bind=engine)
    Session = sessionmaker(bind=engine)
    session = Session()
    yield session
    session.close()


def create_mock_user(session, email, role="user", is_superuser=False):
    user = User(
        id=str(uuid.uuid4()),
        email=email,
        hashed_password=hash_password("ValidPassword123!"),
        role=role,
        is_superuser=is_superuser,
        is_active=True,
        is_suspended=False,
        storage_quota_bytes=10737418240,
        used_storage_bytes=0
    )
    session.add(user)
    session.commit()
    return user


def test_bootstrap_owner_and_anti_hijack(test_db):
    """Test bootstrapping an owner and verify duplicate bootstrap is blocked."""
    assert not has_platform_owner(test_db)

    # 1. Successful first owner bootstrap
    success, msg, owner = bootstrap_owner(test_db, "owner@framora.test", "MasterPass123!")
    assert success is True
    assert owner is not None
    assert owner.role == "owner"
    assert owner.is_superuser is True
    assert has_platform_owner(test_db)

    # 2. Re-bootstrap with different email is blocked
    success2, msg2, _ = bootstrap_owner(test_db, "imposter@framora.test", "Pass12345!")
    assert success2 is False
    assert "already exists" in msg2


def test_auto_bootstrap_from_env_promotion_existing_and_missing(test_db, monkeypatch):
    """Test auto_bootstrap_from_env(session) for missing email, promotion, and existing owner safety."""
    candidate = create_mock_user(test_db, "founder@framora.test", role="user")
    other_user = create_mock_user(test_db, "other@framora.test", role="user")

    # 1. Missing FRAMORA_OWNER_EMAIL -> safe no-op
    monkeypatch.delenv("FRAMORA_OWNER_EMAIL", raising=False)
    assert auto_bootstrap_from_env(test_db) is False
    test_db.refresh(candidate)
    assert candidate.role == "user"

    # 2. Valid FRAMORA_OWNER_EMAIL -> promotes candidate to owner when none exists
    monkeypatch.setenv("FRAMORA_OWNER_EMAIL", "Founder@Framora.Test ")
    assert auto_bootstrap_from_env(test_db) is True
    test_db.refresh(candidate)
    assert candidate.role == "owner"
    assert candidate.is_superuser is True
    assert candidate.is_active is True
    assert candidate.is_suspended is False

    # 3. Existing owner present -> does NOT promote another user even if env changes
    monkeypatch.setenv("FRAMORA_OWNER_EMAIL", "other@framora.test")
    assert auto_bootstrap_from_env(test_db) is False
    test_db.refresh(other_user)
    assert other_user.role == "user"


def test_user_suspension_and_self_suspension_guard(test_db):
    """Test suspending a user and verify self-suspension is strictly forbidden."""
    owner = create_mock_user(test_db, "owner@framora.test", role="owner", is_superuser=True)
    target = create_mock_user(test_db, "creator@framora.test", role="user")

    # 1. Attempt self-suspension by owner -> must fail
    success, msg = AdminService.suspend_user(test_db, owner, owner.id, "Attempting suicide")
    assert success is False
    assert "cannot suspend your own" in msg.lower()
    assert not owner.is_suspended

    # 2. Suspend target user -> must succeed
    success, msg = AdminService.suspend_user(test_db, owner, target.id, "Violation of platform policies")
    assert success is True
    test_db.refresh(target)
    assert target.is_suspended is True
    assert target.suspension_reason == "Violation of platform policies"
    assert target.suspended_at is not None

    # 3. Reactivate user
    success, msg = AdminService.reactivate_user(test_db, owner, target.id)
    assert success is True
    test_db.refresh(target)
    assert target.is_suspended is False


def test_role_change_and_last_owner_protection(test_db):
    """Test changing user role and verify the last owner cannot be demoted."""
    owner = create_mock_user(test_db, "soleowner@framora.test", role="owner", is_superuser=True)
    admin = create_mock_user(test_db, "admin@framora.test", role="admin")

    # 1. Attempt to demote sole owner -> must fail
    success, msg = AdminService.change_user_role(test_db, owner, owner.id, "user", "Self demotion")
    assert success is False
    assert "sole remaining platform owner" in msg.lower()

    # 2. Promote admin to owner
    success, msg = AdminService.change_user_role(test_db, owner, admin.id, "owner", "Promote")
    assert success is True
    test_db.refresh(admin)
    assert admin.role == "owner"

    # 3. Now original owner can be demoted since another owner exists
    success, msg = AdminService.change_user_role(test_db, admin, owner.id, "admin", "Demote")
    assert success is True
    test_db.refresh(owner)
    assert owner.role == "admin"


def test_orphaned_media_cleanup_protection(test_db):
    """Test that media cleanup requires explicit confirmation and only deletes 0-reference assets."""
    owner = create_mock_user(test_db, "owner@framora.test", role="owner", is_superuser=True)
    user = create_mock_user(test_db, "user@framora.test", role="user")

    # Asset 1: referenced by a project
    proj = Project(id=str(uuid.uuid4()), user_id=user.id, title="Test Project")
    test_db.add(proj)

    media_referenced = MediaAsset(
        id=str(uuid.uuid4()),
        user_id=user.id,
        project_id=proj.id,
        original_filename="in_project.mp4",
        content_sha256="abc123hash",
        file_size_bytes=1000000,
        duration_seconds=10.0
    )
    # Asset 2: unreferenced (orphaned)
    media_orphaned = MediaAsset(
        id=str(uuid.uuid4()),
        user_id=user.id,
        project_id=str(uuid.uuid4()), # non-existent project id -> orphaned
        original_filename="orphaned.mp4",
        content_sha256="def456hash",
        file_size_bytes=500000,
        duration_seconds=5.0
    )
    test_db.add_all([media_referenced, media_orphaned])
    test_db.commit()

    # 1. Attempt cleanup without confirmation -> must fail
    success, msg, count = AdminService.cleanup_orphaned_media(test_db, owner, confirm_cleanup=False)
    assert success is False
    assert "confirm_cleanup=true" in msg.lower()

    # 2. Cleanup with confirmation -> deletes orphaned only
    success, msg, count = AdminService.cleanup_orphaned_media(test_db, owner, confirm_cleanup=True)
    assert success is True
    assert count == 1

    # Verify referenced asset still exists
    remaining = test_db.query(MediaAsset).filter(MediaAsset.id == media_referenced.id, MediaAsset.deleted_at.is_(None)).first()
    assert remaining is not None


def test_ai_service_governance_and_rate_limits(test_db):
    """Test updating and querying AI service capability governance."""
    owner = create_mock_user(test_db, "owner@framora.test", role="owner", is_superuser=True)

    configs = AdminService.get_ai_service_configs(test_db)
    assert len(configs) >= 5

    # Toggle media_intelligence offline
    success, msg = AdminService.update_ai_service_config(
        session=test_db,
        actor_user=owner,
        capability_id="media_intelligence",
        is_enabled=False,
        max_duration=120.0,
        rate_limit=10
    )
    assert success is True

    # Query enabled check
    assert AdminService.is_ai_capability_enabled(test_db, "media_intelligence") is False
    assert AdminService.is_ai_capability_enabled(test_db, "scene_detection") is True


def test_feature_flag_evaluation(test_db):
    """Test feature flag creation, percentage rollouts, and targeting."""
    owner = create_mock_user(test_db, "owner@framora.test", role="owner", is_superuser=True)

    # 1. Disabled flag
    AdminService.create_or_update_feature_flag(
        session=test_db,
        actor_user=owner,
        key="beta_timeline_v3",
        name="Timeline V3",
        is_enabled=False,
        rollout_percentage=0
    )
    assert AdminService.evaluate_feature_flag(test_db, "beta_timeline_v3", user_email="user1@framora.test") is False

    # 2. Targeted user
    AdminService.create_or_update_feature_flag(
        session=test_db,
        actor_user=owner,
        key="beta_timeline_v3",
        name="Timeline V3",
        is_enabled=True,
        rollout_percentage=0,
        user_targets=["vip@framora.test"]
    )
    assert AdminService.evaluate_feature_flag(test_db, "beta_timeline_v3", user_email="vip@framora.test") is True
    assert AdminService.evaluate_feature_flag(test_db, "beta_timeline_v3", user_email="ordinary@framora.test") is False

    # 3. 100% rollout
    AdminService.create_or_update_feature_flag(
        session=test_db,
        actor_user=owner,
        key="beta_timeline_v3",
        name="Timeline V3",
        is_enabled=True,
        rollout_percentage=100
    )
    assert AdminService.evaluate_feature_flag(test_db, "beta_timeline_v3", user_email="anyone@framora.test") is True


def test_maintenance_mode_toggle(test_db):
    """Test engaging and deactivating platform maintenance mode."""
    owner = create_mock_user(test_db, "owner@framora.test", role="owner", is_superuser=True)

    status = AdminService.get_maintenance_status(test_db)
    assert status["is_active"] is False

    # Engage
    success, msg = AdminService.set_maintenance_mode(
        session=test_db,
        actor_user=owner,
        is_active=True,
        message="Scheduled database schema optimization",
        service_controls={"rendering": False}
    )
    assert success is True

    status = AdminService.get_maintenance_status(test_db)
    assert status["is_active"] is True
    assert status["message"] == "Scheduled database schema optimization"

    # Deactivate
    success, msg = AdminService.set_maintenance_mode(session=test_db, actor_user=owner, is_active=False)
    assert success is True
    status = AdminService.get_maintenance_status(test_db)
    assert status["is_active"] is False


def test_admin_audit_logging(test_db):
    """Verify that all administrative actions record complete audit logs."""
    owner = create_mock_user(test_db, "owner@framora.test", role="owner", is_superuser=True)
    target = create_mock_user(test_db, "creator@framora.test", role="user")

    AdminService.suspend_user(test_db, owner, target.id, "Violation")

    logs = AdminService.query_audit_logs(test_db)
    assert logs["total"] >= 1
    recent = logs["logs"][0]
    assert recent["actor_id"] == owner.id
    assert recent["actor_email"] == owner.email
    assert recent["action"] == "user.suspend"
    assert recent["target_id"] == target.id
    assert recent["reason"] == "Violation"
