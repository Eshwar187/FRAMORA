"""
FRAMORA Authentication & Authorization Service Layer.
Manages user accounts, credential verification, token lifecycles, and storage quotas.
"""

from datetime import datetime, timezone
from typing import Optional, Tuple, Dict, Any
from sqlalchemy.orm import Session
from sqlalchemy import select, and_

from db.models import User, TokenRevocation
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
            storage_quota_bytes=5368709120, # 5 GB default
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
    def issue_tokens(user: User) -> Dict[str, Any]:
        """Creates an access token and a refresh token for an authenticated user."""
        access = create_access_token(user.id, is_superuser=user.is_superuser)
        refresh = create_refresh_token(user.id)
        return {
            "access_token": access["token"],
            "refresh_token": refresh["token"],
            "token_type": "bearer",
            "expires_in_seconds": int((access["expires_at"] - datetime.now(timezone.utc)).total_seconds())
        }

    @staticmethod
    def is_token_revoked(session: Session, jti: str) -> bool:
        """Checks if a token's jti is present in the token revocation blocklist."""
        stmt = select(TokenRevocation).where(TokenRevocation.jti == jti)
        return session.execute(stmt).scalars().first() is not None

    @staticmethod
    def revoke_token(session: Session, token_str: str) -> bool:
        """
        Decodes a token and records its jti in TokenRevocation table
        until its natural expiration time.
        """
        try:
            payload = decode_token(token_str)
            jti = payload.get("jti")
            user_id = payload.get("sub")
            exp = payload.get("exp")
            token_type = payload.get("type", "access")

            if not jti or not user_id or not exp:
                return False

            if AuthService.is_token_revoked(session, jti):
                return True

            expires_at = datetime.fromtimestamp(exp, tz=timezone.utc)
            revocation = TokenRevocation(
                jti=jti,
                token_type=token_type,
                user_id=user_id,
                expires_at=expires_at,
                revoked_at=datetime.now(timezone.utc)
            )
            session.add(revocation)
            session.commit()
            return True
        except Exception:
            return False

    @staticmethod
    def refresh_access_token(session: Session, refresh_token_str: str) -> Dict[str, Any]:
        """
        Validates a refresh token, ensures it is not revoked,
        and returns a fresh access token.
        """
        payload = decode_token(refresh_token_str)
        if payload.get("type") != "refresh":
            raise ValueError("Token is not a valid refresh token.")

        jti = payload.get("jti")
        if AuthService.is_token_revoked(session, jti):
            raise ValueError("Refresh token has been revoked.")

        user_id = payload.get("sub")
        user = AuthService.get_user_by_id(session, user_id)
        if not user or not user.is_active:
            raise ValueError("User account is inactive or not found.")

        # Issue new access token
        access = create_access_token(user.id, is_superuser=user.is_superuser)
        return {
            "access_token": access["token"],
            "refresh_token": refresh_token_str, # Retain refresh token until expiry
            "token_type": "bearer",
            "expires_in_seconds": int((access["expires_at"] - datetime.now(timezone.utc)).total_seconds())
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
