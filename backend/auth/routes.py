"""
FRAMORA Authentication & User Account REST API Routes.
Provides registration, login, token refresh, logout revocation, and profile endpoints.
"""

from fastapi import APIRouter, Depends, HTTPException, status, Header
from sqlalchemy.orm import Session
from typing import Optional
import jwt

from config import settings
from db.session import get_session
from db.models import User
from auth.schemas import (
    UserRegisterRequest,
    UserLoginRequest,
    TokenResponse,
    RefreshTokenRequest,
    LogoutRequest,
    UserResponse,
    MessageResponse,
    ForgotPasswordRequest,
    ForgotPasswordResponse,
    ValidateResetTokenRequest,
    ValidateResetTokenResponse,
    ResetPasswordRequest
)
from auth.service import AuthService
from auth.dependencies import get_current_user

auth_router = APIRouter(prefix="/api/auth", tags=["Authentication & Identity"])


@auth_router.post(
    "/register",
    response_model=UserResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Register a new user account"
)
def register(
    req: UserRegisterRequest,
    session: Session = Depends(get_session)
):
    """Creates a new user profile with securely hashed credentials."""
    try:
        user = AuthService.register_user(
            session=session,
            email=req.email,
            password=req.password,
            full_name=req.full_name
        )
        return user
    except ValueError as e:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(e))


@auth_router.post(
    "/login",
    response_model=TokenResponse,
    summary="Authenticate and receive JWT tokens"
)
def login(
    req: UserLoginRequest,
    session: Session = Depends(get_session)
):
    """Authenticates email and password, issuing access and refresh tokens."""
    user = AuthService.authenticate_user(session, req.email, req.password)
    if not user:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Incorrect email or password.",
            headers={"WWW-Authenticate": "Bearer"}
        )

    tokens = AuthService.issue_tokens(user, session=session)
    return tokens


@auth_router.post(
    "/refresh",
    response_model=TokenResponse,
    summary="Obtain a new access token using a valid refresh token"
)
def refresh_token(
    req: RefreshTokenRequest,
    session: Session = Depends(get_session)
):
    """Validates refresh token and issues a new access token."""
    try:
        tokens = AuthService.refresh_access_token(session, req.refresh_token)
        return tokens
    except (ValueError, jwt.PyJWTError) as e:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail=str(e))


@auth_router.post(
    "/logout",
    response_model=MessageResponse,
    summary="Logout and revoke active tokens"
)
def logout(
    req: Optional[LogoutRequest] = None,
    authorization: Optional[str] = Header(None),
    current_user: User = Depends(get_current_user),
    session: Session = Depends(get_session)
):
    """Invalidates the caller's access token and optional refresh token."""
    if authorization and authorization.startswith("Bearer "):
        access_token_str = authorization.split(" ")[1]
        AuthService.revoke_token(session, access_token_str)

    if req and req.refresh_token:
        AuthService.revoke_token(session, req.refresh_token)

    return MessageResponse(message="Successfully logged out and revoked active tokens.")


@auth_router.get(
    "/me",
    response_model=UserResponse,
    summary="Get current user profile and quota metrics"
)
def get_current_user_profile(
    current_user: User = Depends(get_current_user)
):
    """Returns the authenticated user profile including storage quota and usage."""
    # Compute storage usage percentage safely
    pct = 0.0
    if current_user.storage_quota_bytes > 0:
        pct = round((current_user.used_storage_bytes / current_user.storage_quota_bytes) * 100.0, 2)

    resp = UserResponse(
        id=current_user.id,
        email=current_user.email,
        full_name=current_user.full_name,
        is_active=current_user.is_active,
        is_superuser=current_user.is_superuser,
        storage_quota_bytes=current_user.storage_quota_bytes,
        used_storage_bytes=current_user.used_storage_bytes,
        storage_usage_percent=pct,
        created_at=current_user.created_at,
        updated_at=current_user.updated_at
    )
    return resp


@auth_router.post(
    "/forgot-password",
    response_model=ForgotPasswordResponse,
    summary="Request a password reset link"
)
def forgot_password(
    req: ForgotPasswordRequest,
    session: Session = Depends(get_session)
):
    """
    Initiates password recovery for an account.
    Returns a generic message to prevent email enumeration.
    In development environments, returns dev_reset_token for ease of local testing.
    """
    user = AuthService.get_user_by_email(session, req.email)
    dev_token = None
    if user and user.is_active:
        token = AuthService.create_password_reset_token(user)
        # Development mode delivery: return token in response only when not in production
        if not settings.is_production:
            dev_token = token

    return ForgotPasswordResponse(
        message="If an account with that email exists, password reset instructions have been dispatched.",
        dev_reset_token=dev_token
    )


@auth_router.post(
    "/validate-reset-token",
    response_model=ValidateResetTokenResponse,
    summary="Verify if a password reset token is valid"
)
def validate_reset_token(
    req: ValidateResetTokenRequest,
    session: Session = Depends(get_session)
):
    """Validates the signature, expiration, and revocation status of a reset token."""
    is_valid, user, msg = AuthService.validate_password_reset_token(session, req.token)
    return ValidateResetTokenResponse(
        valid=is_valid,
        email=user.email if user else None,
        message=msg
    )


@auth_router.post(
    "/reset-password",
    response_model=MessageResponse,
    summary="Set a new password using a reset token"
)
def reset_password(
    req: ResetPasswordRequest,
    session: Session = Depends(get_session)
):
    """Updates account password, revokes the reset token, and invalidates active refresh tokens."""
    try:
        AuthService.reset_password_with_token(session, req.token, req.new_password)
        return MessageResponse(
            message="Your password has been successfully reset. You may now sign in with your new credentials."
        )
    except ValueError as e:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(e))
