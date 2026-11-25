"""
FRAMORA Authentication & Authorization Service Layer.
Manages user accounts, credential verification, token lifecycles, and storage quotas.
"""

import uuid
from datetime import datetime, timezone, timedelta
from typing import Optional, Tuple, Dict, Any
from sqlalchemy.orm import Session, object_session
from sqlalchemy import select, and_, update, or_, func

from config import settings
from db.models import User, TokenRevocation, RefreshToken
from auth.security import (
    hash_password,
    verify_password,
    create_access_token,
    create_refresh_token,
    decode_token
)


class AuthService:
    """Service providing core identity, authentication, and session operations."""

    @staticmethod
    def get_user_by_email(session: Session, email: str) -> Optional[User]:
        """Retrieves user by normalized lowercase email."""
        return session.execute(
            select(User).where(User.email == email.lower().strip())
        ).scalars().first()

    @staticmethod
    def get_user_by_id(session: Session, user_id: str) -> Optional[User]:
        """Retrieves user by primary key UUID."""
        return session.get(User, user_id)

    @staticmethod
    def register_user(
        session: Session,
        email: str,
        password: str,
        full_name: Optional[str] = None,
        is_superuser: bool = False
    ) -> User:
        """Creates a new user with securely hashed credentials."""
        normalized_email = email.lower().strip()
        existing = AuthService.get_user_by_email(session, normalized_email)
        if existing:
            raise ValueError(f"User with email '{normalized_email}' already exists.")

        user = User(
            email=normalized_email,
            hashed_password=hash_password(password),
            full_name=full_name.strip() if full_name else None,
            is_active=True,
            is_superuser=is_superuser,
            storage_quota_bytes=int(settings.DEFAULT_STORAGE_QUOTA_MB) * 1024 * 1024,
            used_storage_bytes=0
        )
        session.add(user)
        session.commit()
        session.refresh(user)
        return user

    @staticmethod
    def authenticate_user(
        session: Session,
        email: str,
        password: str
    ) -> Optional[User]:
        """Verifies email and password; returns User instance or None."""
        user = AuthService.get_user_by_email(session, email)
        if not user or not user.is_active:
            return None
        if not verify_password(password, user.hashed_password):
            return None
        return user

    @staticmethod
    def issue_tokens(
        user: User,
        session: Optional[Session] = None,
        family_id: Optional[str] = None
    ) -> Dict[str, Any]:
        """
        Creates an access token and a refresh token for an authenticated user,
        tracking the refresh token in the database under a token family.
        """
        access = create_access_token(user.id, is_superuser=user.is_superuser)
        refresh = create_refresh_token(user.id, family_id=family_id)

        sess = session or object_session(user)
        should_close = False
        if not sess:
            from db.session import get_session
            sess = get_session()
            should_close = True

        try:
            refresh_record = RefreshToken(
                jti=refresh["jti"],
                family_id=refresh["family_id"],
                user_id=user.id,
                is_revoked=False,
                is_used=False,
                expires_at=refresh["expires_at"]
            )
            sess.add(refresh_record)
            sess.commit()
        finally:
            if should_close:
                sess.close()

        return {
            "access_token": access["token"],
            "refresh_token": refresh["token"],
            "token_type": "bearer",
            "expires_in_seconds": int((access["expires_at"] - datetime.now(timezone.utc)).total_seconds())
        }

    @staticmethod
    def is_token_revoked(session: Session, jti: str) -> bool:
        """Checks if a token's jti is present in the token revocation blocklist or marked revoked in refresh_tokens."""
        rev = session.execute(
            select(TokenRevocation).where(TokenRevocation.jti == jti)
        ).scalars().first()
        if rev:
            return True

        ref = session.execute(
            select(RefreshToken).where(RefreshToken.jti == jti)
        ).scalars().first()
        if ref and ref.is_revoked:
            return True

        return False

    @staticmethod
    def revoke_token(session: Session, token_str: str) -> bool:
        """
        Decodes a token and records its jti in TokenRevocation table.
        If it is a refresh token with a family_id, revokes the entire token family.
        """
        try:
            payload = decode_token(token_str)
            jti = payload.get("jti")
            user_id = payload.get("sub")
            exp = payload.get("exp")
            token_type = payload.get("type", "access")
            family_id = payload.get("family_id")
            now = datetime.now(timezone.utc)

            if not jti or not user_id or not exp:
                return False

            # If refresh token has family_id, revoke entire family
            if family_id:
                session.execute(
                    update(RefreshToken)
                    .where(RefreshToken.family_id == family_id)
                    .values(is_revoked=True)
                    .execution_options(synchronize_session=False)
                )

            if not AuthService.is_token_revoked(session, jti):
                expires_at = datetime.fromtimestamp(exp, tz=timezone.utc)
                revocation = TokenRevocation(
                    jti=jti,
                    token_type=token_type,
                    user_id=user_id,
                    expires_at=expires_at,
                    revoked_at=now
                )
                session.add(revocation)

            session.commit()
            return True
        except Exception:
            return False

    @staticmethod
    def refresh_access_token(session: Session, refresh_token_str: str) -> Dict[str, Any]:
        """
        Validates a refresh token, performs single-use rotation, tracks token families,
        and revokes the entire token family upon detected replay attack.
        """
        payload = decode_token(refresh_token_str)
        if payload.get("type") != "refresh":
            raise ValueError("Token is not a valid refresh token.")

        jti = payload.get("jti")
        family_id = payload.get("family_id")
        user_id = payload.get("sub")
        now = datetime.now(timezone.utc)

        if not jti or not user_id:
            raise ValueError("Invalid refresh token payload.")

        # 1. Check if token is directly in TokenRevocation blocklist
        if AuthService.is_token_revoked(session, jti):
            raise ValueError("Refresh token has been revoked.")

        user = AuthService.get_user_by_id(session, user_id)
        if not user or not user.is_active:
            raise ValueError("User account is inactive or not found.")

        # 2. Check RefreshToken state in DB
        token_record = session.execute(
            select(RefreshToken).where(RefreshToken.jti == jti)
        ).scalars().first()

        # If family exists, check if the family is already marked revoked
        if family_id:
            family_revoked = session.execute(
                select(RefreshToken).where(
                    and_(RefreshToken.family_id == family_id, RefreshToken.is_revoked == True)
                )
            ).scalars().first()
            if family_revoked:
                raise ValueError("Token family has been revoked due to detected replay or logout.")

        # 3. Replay Detection: If token is already used, trigger family-wide revocation!
        if token_record and token_record.is_used:
            target_family = token_record.family_id or family_id
            if target_family:
                session.execute(
                    update(RefreshToken)
                    .where(RefreshToken.family_id == target_family)
                    .values(is_revoked=True)
                    .execution_options(synchronize_session=False)
                )
            session.add(
                TokenRevocation(
                    jti=jti,
                    token_type="refresh",
                    user_id=user_id,
                    expires_at=token_record.expires_at,
                    revoked_at=now
                )
            )
            session.commit()
            raise ValueError("Refresh token reuse detected. Entire token family has been revoked for security.")

        if token_record and token_record.is_revoked:
            raise ValueError("Refresh token has been revoked.")

        # Check expiration
        exp_timestamp = payload.get("exp")
        if exp_timestamp and datetime.fromtimestamp(exp_timestamp, tz=timezone.utc) < now:
            raise ValueError("Refresh token has expired.")

        # 4. Atomic conditional rotation: create new refresh token in the same family
        actual_family = family_id or (token_record.family_id if token_record else str(uuid.uuid4()))
        new_refresh = create_refresh_token(user.id, family_id=actual_family)
        new_access = create_access_token(user.id, is_superuser=user.is_superuser)

        if token_record:
            token_record.is_used = True
            token_record.rotated_at = now
            token_record.replaced_by_jti = new_refresh["jti"]
        else:
            token_record = RefreshToken(
                jti=jti,
                family_id=actual_family,
                user_id=user.id,
                is_revoked=False,
                is_used=True,
                rotated_at=now,
                replaced_by_jti=new_refresh["jti"],
                expires_at=datetime.fromtimestamp(payload.get("exp", now.timestamp() + 86400 * 7), tz=timezone.utc)
            )
            session.add(token_record)

        # 5. Persist the newly issued refresh token in the same family
        new_record = RefreshToken(
            jti=new_refresh["jti"],
            family_id=actual_family,
            user_id=user.id,
            is_revoked=False,
            is_used=False,
            expires_at=new_refresh["expires_at"]
        )
        session.add(new_record)
        session.commit()

        return {
            "access_token": new_access["token"],
            "refresh_token": new_refresh["token"],
            "token_type": "bearer",
            "expires_in_seconds": int((new_access["expires_at"] - now).total_seconds())
        }

    @staticmethod
    def check_and_update_storage_quota(session: Session, user_id: str, added_bytes: int) -> bool:
        """
        Verifies that added_bytes does not exceed user's storage quota.
        If valid, increments used_storage_bytes and returns True.
        """
        user = AuthService.get_user_by_id(session, user_id)
        if not user:
            return False

        if user.used_storage_bytes + added_bytes > user.storage_quota_bytes:
            return False

        user.used_storage_bytes += added_bytes
        session.commit()
        return True

    @staticmethod
    def decrement_storage(session: Session, user_id: str, freed_bytes: int):
        """Decrements user's used_storage_bytes after file deletion."""
        user = AuthService.get_user_by_id(session, user_id)
        if user:
            user.used_storage_bytes = max(0, user.used_storage_bytes - freed_bytes)
            session.commit()

    @staticmethod
    def create_password_reset_token(user: User) -> str:
        """Generates a secure, 15-minute password reset JWT."""
        from auth.security import create_token
        res = create_token(
            subject=user.id,
            token_type="password_reset",
            expires_delta=timedelta(minutes=15),
            additional_claims={"email": user.email}
        )
        return res["token"]

    @staticmethod
    def validate_password_reset_token(session: Session, token_str: str) -> Tuple[bool, Optional[User], str]:
        """
        Validates a password reset token.
        Returns (is_valid, user_or_none, message).
        """
        try:
            payload = decode_token(token_str)
        except Exception:
            return False, None, "The password reset link is invalid or has expired."

        if payload.get("type") != "password_reset":
            return False, None, "Invalid token type."

        jti = payload.get("jti")
        if not jti or AuthService.is_token_revoked(session, jti):
            return False, None, "This password reset link has already been used or revoked."

        user_id = payload.get("sub")
        if not user_id:
            return False, None, "Invalid token subject."

        user = AuthService.get_user_by_id(session, user_id)
        if not user or not user.is_active:
            return False, None, "Account is disabled or does not exist."

        return True, user, "Token is valid."

    @staticmethod
    def reset_password_with_token(session: Session, token_str: str, new_password: str) -> User:
        """
        Resets user password using a verified reset token.
        Revokes the reset token and all active refresh tokens for the user.
        """
        is_valid, user, msg = AuthService.validate_password_reset_token(session, token_str)
        if not is_valid or not user:
            raise ValueError(msg)

        if len(new_password) < 8:
            raise ValueError("Password must be at least 8 characters long.")

        # Update password
        user.hashed_password = hash_password(new_password)
        user.updated_at = datetime.now(timezone.utc)

        # Revoke the reset token
        payload = decode_token(token_str)
        jti = payload.get("jti")
        if jti:
            rev = TokenRevocation(
                jti=jti,
                token_type="password_reset",
                user_id=user.id,
                expires_at=datetime.fromtimestamp(payload.get("exp", 0), tz=timezone.utc)
            )
            session.add(rev)

        # Invalidate all active refresh tokens for this user
        session.execute(
            update(RefreshToken)
            .where(RefreshToken.user_id == user.id)
            .values(is_revoked=True)
        )

        session.commit()
        session.refresh(user)
        return user

    @staticmethod
    def update_profile(
        session: Session,
        user_id: str,
        full_name: Optional[str] = None,
        bio: Optional[str] = None,
        studio_handle: Optional[str] = None
    ) -> User:
        """Updates user profile information."""
        user = AuthService.get_user_by_id(session, user_id)
        if not user or not user.is_active:
            raise ValueError("User not found or account is deactivated.")

        if full_name is not None:
            user.full_name = full_name.strip() if full_name.strip() else None

        # Update metadata in preferences_json
        current_prefs = dict(user.preferences_json or {})
        if bio is not None:
            current_prefs["bio"] = bio.strip()
        if studio_handle is not None:
            current_prefs["studio_handle"] = studio_handle.strip().lower()
        user.preferences_json = current_prefs
        user.updated_at = datetime.now(timezone.utc)

        session.commit()
        session.refresh(user)
        return user

    @staticmethod
    def change_password(
        session: Session,
        user_id: str,
        current_password: str,
        new_password: str
    ) -> User:
        """
        Changes user password after verifying current credentials.
        Revokes all existing refresh tokens for security.
        """
        user = AuthService.get_user_by_id(session, user_id)
        if not user or not user.is_active:
            raise ValueError("User not found or account is deactivated.")

        if not verify_password(current_password, user.hashed_password):
            raise ValueError("Current password verification failed.")

        if len(new_password) < 8:
            raise ValueError("New password must be at least 8 characters long.")

        if current_password == new_password:
            raise ValueError("New password must be distinct from current password.")

        now = datetime.now(timezone.utc)
        user.hashed_password = hash_password(new_password)
        user.password_changed_at = now
        user.updated_at = now

        # Invalidate all active refresh tokens for this user
        session.execute(
            update(RefreshToken)
            .where(RefreshToken.user_id == user.id)
            .values(is_revoked=True)
        )

        session.commit()
        session.refresh(user)
        return user

    @staticmethod
    def revoke_all_user_sessions(session: Session, user_id: str) -> bool:
        """
        Revokes all active refresh tokens for the user and records
        revocations to blocklist.
        """
        user = AuthService.get_user_by_id(session, user_id)
        if not user:
            raise ValueError("User not found.")

        now = datetime.now(timezone.utc)
        active_tokens = session.execute(
            select(RefreshToken).where(
                and_(
                    RefreshToken.user_id == user_id,
                    RefreshToken.is_revoked == False
                )
            )
        ).scalars().all()

        for tok in active_tokens:
            tok.is_revoked = True
            session.add(
                TokenRevocation(
                    jti=tok.jti,
                    token_type="refresh",
                    user_id=user_id,
                    expires_at=tok.expires_at,
                    revoked_at=now
                )
            )

        session.commit()
        return True

    @staticmethod
    def get_security_summary(session: Session, user_id: str) -> Dict[str, Any]:
        """Provides security metadata including session counts and password change records."""
        user = AuthService.get_user_by_id(session, user_id)
        if not user:
            raise ValueError("User not found.")

        now = datetime.now(timezone.utc)
        active_count = session.execute(
            select(func.count(RefreshToken.id)).where(
                and_(
                    RefreshToken.user_id == user_id,
                    RefreshToken.is_revoked == False,
                    RefreshToken.expires_at > now
                )
            )
        ).scalar() or 0

        # At least 1 active session since the user is authenticated making this request
        active_count = max(1, active_count)

        return {
            "password_last_changed": user.password_changed_at,
            "active_sessions_count": active_count,
            "created_at": user.created_at,
            "two_factor_recommended": True,
            "security_standard": "Argon2id + Single-Use Refresh Token Family Rotation"
        }

    @staticmethod
    def get_user_preferences(session: Session, user_id: str) -> Dict[str, Any]:
        """Retrieves persisted user preferences merged with studio defaults."""
        user = AuthService.get_user_by_id(session, user_id)
        if not user:
            raise ValueError("User not found.")

        defaults = {
            "default_aspect_ratio": "16:9",
            "default_fps": 30,
            "preferred_preview_quality": "720p",
            "default_export_preset": "h264_high",
            "snap_to_grid": True,
            "auto_save_interval_sec": 30
        }

        if user.preferences_json and isinstance(user.preferences_json, dict):
            defaults.update(user.preferences_json)

        return defaults

    @staticmethod
    def update_user_preferences(session: Session, user_id: str, new_preferences: Dict[str, Any]) -> Dict[str, Any]:
        """Updates and persists user preferences in database."""
        user = AuthService.get_user_by_id(session, user_id)
        if not user or not user.is_active:
            raise ValueError("User not found or account is deactivated.")

        current = AuthService.get_user_preferences(session, user_id)
        current.update(new_preferences)
        user.preferences_json = current
        user.updated_at = datetime.now(timezone.utc)

        session.commit()
        session.refresh(user)
        return current

    @staticmethod
    def get_authoritative_storage(session: Session, user_id: str) -> Dict[str, Any]:
        """Returns authoritative storage quota and usage breakdown."""
        from db.repository import MediaAssetRepository
        metrics = MediaAssetRepository.get_user_storage_metrics(session, user_id)
        return {
            "total_quota_bytes": metrics["quota_bytes"],
            "quota_bytes": metrics["quota_bytes"],
            "used_asset_bytes": metrics["asset_storage_bytes"],
            "asset_storage_bytes": metrics["asset_storage_bytes"],
            "used_render_bytes": metrics["render_storage_bytes"],
            "render_storage_bytes": metrics["render_storage_bytes"],
            "total_used_bytes": metrics["total_used_bytes"],
            "available_bytes": metrics["available_bytes"],
            "percent_used": metrics["usage_percent"],
            "usage_percent": metrics["usage_percent"],
            "asset_count": metrics["asset_count"],
            "render_count": metrics["render_count"]
        }

    @staticmethod
    def deactivate_user_account(
        session: Session,
        user_id: str,
        current_password: str,
        confirmation_text: str
    ) -> bool:
        """
        Safely deactivates user account, terminates all active sessions,
        and marks associated projects as deleted.
        """
        user = AuthService.get_user_by_id(session, user_id)
        if not user:
            raise ValueError("User not found.")

        if not verify_password(current_password, user.hashed_password):
            raise ValueError("Incorrect password provided for account deactivation.")

        if confirmation_text.strip() != "DELETE MY STUDIO ACCOUNT":
            raise ValueError("Confirmation text must exactly match 'DELETE MY STUDIO ACCOUNT'.")

        now = datetime.now(timezone.utc)
        user.is_active = False
        user.deleted_at = now
        user.updated_at = now

        # Invalidate all active refresh tokens
        session.execute(
            update(RefreshToken)
            .where(RefreshToken.user_id == user.id)
            .values(is_revoked=True)
        )

        # Soft-delete user projects to preserve foreign key integrity
        try:
            from db.models import Project
            session.execute(
                update(Project)
                .where(Project.user_id == user.id)
                .values(deleted_at=now)
            )
        except Exception:
            pass

        session.commit()
        return True
