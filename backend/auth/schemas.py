"""
FRAMORA Authentication & Authorization Pydantic Schemas.
"""

from typing import Optional
from datetime import datetime
from pydantic import BaseModel, EmailStr, Field, ConfigDict


class UserRegisterRequest(BaseModel):
    email: EmailStr = Field(..., description="Valid user email address")
    password: str = Field(..., min_length=8, max_length=128, description="Password with minimum 8 characters")
    full_name: Optional[str] = Field(None, max_length=255, description="Full name or display name")


class UserLoginRequest(BaseModel):
    email: EmailStr = Field(..., description="User email address")
    password: str = Field(..., description="User password")


class TokenResponse(BaseModel):
    access_token: str
    refresh_token: str
    token_type: str = "bearer"
    expires_in_seconds: int = 1800 # 30 minutes


class RefreshTokenRequest(BaseModel):
    refresh_token: str = Field(..., description="Valid refresh token")


class LogoutRequest(BaseModel):
    refresh_token: Optional[str] = Field(None, description="Optional refresh token to revoke alongside access token")


class UserResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    email: str
    full_name: Optional[str] = None
    is_active: bool
    is_superuser: bool
    storage_quota_bytes: int
    used_storage_bytes: int
    storage_usage_percent: float = 0.0
    created_at: datetime
    updated_at: datetime


class MessageResponse(BaseModel):
    message: str
    status: str = "success"


class ForgotPasswordRequest(BaseModel):
    email: EmailStr = Field(..., description="Email address associated with the account")


class ForgotPasswordResponse(BaseModel):
    message: str
    status: str = "success"
    dev_reset_token: Optional[str] = Field(None, description="Reset token provided only in non-production environments for local development and testing")


class ValidateResetTokenRequest(BaseModel):
    token: str = Field(..., description="Password reset token to validate")


class ValidateResetTokenResponse(BaseModel):
    valid: bool
    email: Optional[str] = None
    message: str


class ResetPasswordRequest(BaseModel):
    token: str = Field(..., description="Valid password reset token")
    new_password: str = Field(..., min_length=8, max_length=128, description="New password with minimum 8 characters")
