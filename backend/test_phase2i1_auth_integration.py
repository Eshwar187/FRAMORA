"""
FRAMORA Phase 2I.1: Authentication & Password Recovery Integration Tests.
Validates registration, duplicate email handling, login, token refresh, logout,
forgot-password token issuance, reset token validation, password mutation, and reuse rejection.
"""

import os
import sys
import uuid
from pathlib import Path
from datetime import datetime, timezone, timedelta

import pytest
from fastapi import HTTPException

BACKEND_DIR = Path(__file__).resolve().parent
PROJECT_ROOT = BACKEND_DIR.parent
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

from db.init_db import init_database
from db.session import get_session
from db.models import User, RefreshToken, TokenRevocation
from auth.routes import (
    register,
    login,
    refresh_token,
    logout,
    get_current_user_profile,
    forgot_password,
    validate_reset_token,
    reset_password
)
from auth.schemas import (
    UserRegisterRequest,
    UserLoginRequest,
    RefreshTokenRequest,
    LogoutRequest,
    ForgotPasswordRequest,
    ValidateResetTokenRequest,
    ResetPasswordRequest
)
from auth.service import AuthService
from auth.security import verify_password


@pytest.fixture(scope="module", autouse=True)
def setup_test_db():
    init_database()


def test_registration_success_and_duplicate_rejection():
    """1. Test successful user registration and rejection of duplicate emails."""
    session = get_session()
    try:
        unique_email = f"creator_{uuid.uuid4().hex[:8]}@framora.ai"
        req = UserRegisterRequest(
            email=unique_email,
            password="Pass123!Secure",
            full_name="Creative Lead"
        )
        user = register(req, session=session)
        assert user.email == unique_email
        assert user.full_name == "Creative Lead"
        assert user.is_active is True
        assert user.storage_quota_bytes == 524288000  # 500 MB default

        # Duplicate email attempt must raise HTTPException with 400
        with pytest.raises(HTTPException) as exc:
            register(req, session=session)
        assert exc.value.status_code == 400
        assert "already exists" in exc.value.detail.lower()
    finally:
        session.close()


def test_login_success_and_invalid_credentials_failure():
    """2. Test valid login credentials return tokens and invalid credentials return 401."""
    session = get_session()
    try:
        email = f"animator_{uuid.uuid4().hex[:8]}@framora.ai"
        AuthService.register_user(session, email, "Pass123!Secure", "Motion Artist")

        # Correct login
        login_res = login(UserLoginRequest(email=email, password="Pass123!Secure"), session=session)
        assert "access_token" in login_res
        assert "refresh_token" in login_res
        assert login_res["token_type"] == "bearer"

        # Wrong password -> 401
        with pytest.raises(HTTPException) as exc_pw:
            login(UserLoginRequest(email=email, password="WrongPassword99!"), session=session)
        assert exc_pw.value.status_code == 401

        # Non-existent email -> 401
        with pytest.raises(HTTPException) as exc_email:
            login(UserLoginRequest(email="nonexistent@framora.ai", password="Pass123!Secure"), session=session)
        assert exc_email.value.status_code == 401
    finally:
        session.close()


def test_forgot_password_and_token_validation():
    """3. Test forgot-password issues valid reset token in dev mode, and validate-reset-token verifies it."""
    session = get_session()
    try:
        email = f"editor_{uuid.uuid4().hex[:8]}@framora.ai"
        user = AuthService.register_user(session, email, "Pass123!Secure", "Lead Editor")

        # Request reset
        forgot_res = forgot_password(ForgotPasswordRequest(email=email), session=session)
        assert "password reset instructions" in forgot_res.message.lower()
        assert forgot_res.dev_reset_token is not None, "Development mode should provide dev_reset_token"

        token = forgot_res.dev_reset_token

        # Validate token
        val_res = validate_reset_token(ValidateResetTokenRequest(token=token), session=session)
        assert val_res.valid is True
        assert val_res.email == email
        assert "valid" in val_res.message.lower()

        # Validate bogus token
        bogus_res = validate_reset_token(ValidateResetTokenRequest(token="bogus.jwt.token"), session=session)
        assert bogus_res.valid is False
    finally:
        session.close()


def test_password_reset_end_to_end_and_reuse_rejection():
    """4. Test complete reset-password flow: password changes, old password fails, token cannot be reused, refresh tokens revoked."""
    session = get_session()
    try:
        email = f"director_{uuid.uuid4().hex[:8]}@framora.ai"
        user = AuthService.register_user(session, email, "OriginalPass123!", "Film Director")

        # Login before password reset to establish refresh token
        tokens_before = AuthService.issue_tokens(user, session=session)
        refresh_before = tokens_before["refresh_token"]

        # Request reset
        forgot_res = forgot_password(ForgotPasswordRequest(email=email), session=session)
        token = forgot_res.dev_reset_token

        # Reset password to new secret
        new_pw = "NewSuperSecret2026!"
        reset_res = reset_password(ResetPasswordRequest(token=token, new_password=new_pw), session=session)
        assert "successfully reset" in reset_res.message.lower()

        # 1. Old password MUST FAIL
        with pytest.raises(HTTPException) as exc_old:
            login(UserLoginRequest(email=email, password="OriginalPass123!"), session=session)
        assert exc_old.value.status_code == 401

        # 2. New password MUST SUCCEED
        login_new = login(UserLoginRequest(email=email, password=new_pw), session=session)
        assert "access_token" in login_new

        # 3. Old refresh token from before password reset MUST BE REVOKED
        with pytest.raises(HTTPException) as exc_refresh:
            refresh_token(RefreshTokenRequest(refresh_token=refresh_before), session=session)
        assert exc_refresh.value.status_code == 401

        # 4. Attempting to REUSE the same reset token MUST BE REJECTED
        with pytest.raises(HTTPException) as exc_reuse:
            reset_password(ResetPasswordRequest(token=token, new_password="AnotherPassword123!"), session=session)
        assert exc_reuse.value.status_code == 400
    finally:
        session.close()


def test_user_profile_and_quota_metrics():
    """5. Test authenticated profile returns storage quota and usage percentages."""
    session = get_session()
    try:
        email = f"vfx_{uuid.uuid4().hex[:8]}@framora.ai"
        user = AuthService.register_user(session, email, "Pass123!Secure", "VFX Supervisor")
        user.used_storage_bytes = 1073741824 # 1 GB
        session.commit()

        profile = get_current_user_profile(current_user=user)
        assert profile.email == email
        assert profile.full_name == "VFX Supervisor"
        assert profile.storage_quota_bytes == 524288000
        assert profile.used_storage_bytes == 1073741824
        assert profile.storage_usage_percent == 204.8
    finally:
        session.close()
