"""
FRAMORA Cryptographic Security & JWT Token Utilities.
Implements Argon2 password hashing and RFC-compliant PyJWT token management.
"""

import os
import uuid
from datetime import datetime, timedelta, timezone
from typing import Dict, Any, Optional
import jwt
from passlib.context import CryptContext

# Password hashing with Argon2
pwd_context = CryptContext(schemes=["argon2"], deprecated="auto")

# JWT configuration
def get_jwt_secret_key() -> str:
    try:
        from config import settings
        return settings.JWT_SECRET_KEY
    except Exception:
        return os.getenv(
            "JWT_SECRET_KEY",
            "framora-production-super-secret-cryptographic-signing-key-minimum-32-bytes"
        )

JWT_ALGORITHM = os.getenv("JWT_ALGORITHM", "HS256")
ACCESS_TOKEN_EXPIRE_MINUTES = int(os.getenv("ACCESS_TOKEN_EXPIRE_MINUTES", "30"))
REFRESH_TOKEN_EXPIRE_DAYS = int(os.getenv("REFRESH_TOKEN_EXPIRE_DAYS", "7"))


def hash_password(password: str) -> str:
    """Hashes a plaintext password using Argon2."""
    return pwd_context.hash(password)


def verify_password(plain_password: str, hashed_password: str) -> bool:
    """Verifies a plaintext password against an Argon2 hash."""
    return pwd_context.verify(plain_password, hashed_password)


def create_token(
    subject: str,
    token_type: str,
    expires_delta: timedelta,
    additional_claims: Optional[Dict[str, Any]] = None
) -> Dict[str, Any]:
    """Generates a signed JWT with unique jti, subject, and expiration."""
    now = datetime.now(timezone.utc)
    expires_at = now + expires_delta
    jti = str(uuid.uuid4())

    payload = {
        "sub": subject,
        "type": token_type,
        "jti": jti,
        "iat": int(now.timestamp()),
        "exp": int(expires_at.timestamp()),
    }
    if additional_claims:
        payload.update(additional_claims)

    encoded = jwt.encode(payload, get_jwt_secret_key(), algorithm=JWT_ALGORITHM)
    return {
        "token": encoded,
        "jti": jti,
        "expires_at": expires_at,
        "token_type": token_type
    }


def create_access_token(user_id: str, is_superuser: bool = False) -> Dict[str, Any]:
    """Generates a short-lived access token (default 30m)."""
    delta = timedelta(minutes=ACCESS_TOKEN_EXPIRE_MINUTES)
    return create_token(
        subject=user_id,
        token_type="access",
        expires_delta=delta,
        additional_claims={"is_superuser": is_superuser}
    )


def create_refresh_token(user_id: str, family_id: Optional[str] = None) -> Dict[str, Any]:
    """Generates a long-lived refresh token (default 7 days) tied to a token family."""
    delta = timedelta(days=REFRESH_TOKEN_EXPIRE_DAYS)
    family = family_id or str(uuid.uuid4())
    res = create_token(
        subject=user_id,
        token_type="refresh",
        expires_delta=delta,
        additional_claims={"family_id": family}
    )
    res["family_id"] = family
    return res


def decode_token(token: str) -> Dict[str, Any]:
    """
    Decodes and validates a JWT token.
    Raises jwt.PyJWTError on invalid signature, expired timestamp, or malformed payload.
    """
    return jwt.decode(
        token,
        get_jwt_secret_key(),
        algorithms=[JWT_ALGORITHM],
        options={"require": ["exp", "iat", "sub", "jti", "type"]}
    )
