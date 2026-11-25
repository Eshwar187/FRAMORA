"""
FRAMORA Owner Bootstrap & Initialization System (Phase 2K).
Safely establishes the initial platform owner without hardcoded credentials
and prevents repeated or unauthorized administrative escalation.
"""

import os
import sys
import argparse
from pathlib import Path
from typing import Optional, Tuple
from sqlalchemy.orm import Session
from sqlalchemy import select, and_

backend_dir = Path(__file__).resolve().parent.parent
if str(backend_dir) not in sys.path:
    sys.path.insert(0, str(backend_dir))

try:
    from db.session import get_session, transactional_session
    from db.models import User, AdminAuditLog
    from auth.security import hash_password
    from auth.service import AuthService
except ImportError:
    from backend.db.session import get_session, transactional_session
    from backend.db.models import User, AdminAuditLog
    from backend.auth.security import hash_password
    from backend.auth.service import AuthService


def has_platform_owner(session: Session) -> bool:
    """Checks if an owner user already exists in the database."""
    owner = session.execute(
        select(User).where(
            and_(
                User.role == "owner",
                User.deleted_at.is_(None)
            )
        )
    ).scalars().first()
    return owner is not None


def bootstrap_owner(
    session: Session,
    email: str,
    password: Optional[str] = None,
    full_name: str = "Platform Owner",
    ip_address: str = "127.0.0.1"
) -> Tuple[bool, str, Optional[User]]:
    """
    Safely establishes the first platform owner.
    - If user already exists: elevates role to 'owner' and is_superuser=True.
    - If user does not exist: creates the owner account if password is provided.
    - If an owner already exists and email does not match, rejects promotion to prevent hijacking.
    Records audit log for complete accountability.
    """
    clean_email = email.strip().lower()

    # Check existing owners
    existing_owner = session.execute(
        select(User).where(
            and_(
                User.role == "owner",
                User.deleted_at.is_(None)
            )
        )
    ).scalars().first()

    if existing_owner and existing_owner.email != clean_email:
        return False, f"Platform owner already exists ({existing_owner.email}). Further bootstrap is locked.", None

    target_user = AuthService.get_user_by_email(session, clean_email)

    if target_user:
        prev_role = getattr(target_user, "role", "user")
        target_user.role = "owner"
        target_user.is_superuser = True
        target_user.is_active = True
        target_user.is_suspended = False

        audit = AdminAuditLog(
            actor_id=target_user.id,
            actor_email=clean_email,
            action="owner.bootstrap",
            target_resource="user",
            target_id=target_user.id,
            previous_value_json={"role": prev_role, "is_superuser": target_user.is_superuser},
            new_value_json={"role": "owner", "is_superuser": True},
            reason="Initial owner promotion via bootstrap procedure",
            ip_address=ip_address,
            status="success"
        )
        session.add(audit)
        session.commit()
        return True, f"Successfully promoted existing user '{clean_email}' to Platform Owner.", target_user

    # If user does not exist, require password
    if not password:
        return False, f"User '{clean_email}' does not exist. Password must be supplied to create a new owner account.", None

    if len(password) < 8:
        return False, "Owner password must contain at least 8 characters.", None

    new_owner = User(
        email=clean_email,
        hashed_password=hash_password(password),
        full_name=full_name,
        role="owner",
        is_superuser=True,
        is_active=True,
        is_suspended=False,
        storage_quota_bytes=53687091200 # 50 GB default for owner
    )
    session.add(new_owner)
    session.flush()

    audit = AdminAuditLog(
        actor_id=new_owner.id,
        actor_email=clean_email,
        action="owner.bootstrap_create",
        target_resource="user",
        target_id=new_owner.id,
        new_value_json={"role": "owner", "is_superuser": True, "email": clean_email},
        reason="Owner account created via bootstrap procedure",
        ip_address=ip_address,
        status="success"
    )
    session.add(audit)
    session.commit()

    return True, f"Created new Platform Owner account '{clean_email}'.", new_owner


def auto_bootstrap_from_env(session: Optional[Session] = None) -> bool:
    """
    Called on backend startup. If FRAMORA_OWNER_EMAIL environment variable is present,
    promotes that user to owner if no owner currently exists.
    Accepts an optional caller-managed SQLAlchemy Session (opening and closing its own
    only when session is None).
    """
    owner_email = os.getenv("FRAMORA_OWNER_EMAIL")
    if not owner_email or not owner_email.strip():
        return False

    owner_email = owner_email.strip().lower()
    owns_session = session is None
    active_session = session if session is not None else get_session()
    try:
        if has_platform_owner(active_session):
            return False

        user = AuthService.get_user_by_email(active_session, owner_email)
        if not user:
            return False

        user.role = "owner"
        user.is_superuser = True
        user.is_active = True
        user.is_suspended = False
        audit = AdminAuditLog(
            actor_id=user.id,
            actor_email=owner_email,
            action="owner.env_bootstrap",
            target_resource="user",
            target_id=user.id,
            new_value_json={"role": "owner", "is_superuser": True},
            reason="Startup auto-bootstrap via FRAMORA_OWNER_EMAIL environment variable",
            ip_address="127.0.0.1",
            status="success"
        )
        active_session.add(audit)
        active_session.commit()
        return True
    except Exception:
        active_session.rollback()
        return False
    finally:
        if owns_session:
            active_session.close()


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="FRAMORA Platform Owner Bootstrap Utility")
    parser.add_argument("--email", required=True, help="Email address of the platform owner")
    parser.add_argument("--password", required=False, help="Password if creating a new user account")
    parser.add_argument("--name", default="Platform Owner", help="Full name or display label")

    args = parser.parse_args()
    sess = get_session()
    try:
        ok, message, owner_user = bootstrap_owner(
            session=sess,
            email=args.email,
            password=args.password,
            full_name=args.name,
            ip_address="cli_local"
        )
        print(f"[{'SUCCESS' if ok else 'FAILED'}] {message}")
        if not ok:
            sys.exit(1)
    finally:
        sess.close()
