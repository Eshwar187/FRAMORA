"""
FRAMORA Authentication & Authorization Pydantic Schemas.
"""

from typing import Optional, Dict, Any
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
    role: str = "user"
    is_suspended: bool = False
    storage_quota_bytes: int
    used_storage_bytes: int
    storage_usage_percent: float = 0.0
    preferences_json: Optional[Dict[str, Any]] = None
    password_changed_at: Optional[datetime] = None
    created_at: datetime
    updated_at: datetime


class UpdateProfileRequest(BaseModel):
    full_name: Optional[str] = Field(None, max_length=255, description="Updated creator or studio name")
    bio: Optional[str] = Field(None, max_length=500, description="Creator bio or studio tagline")
    studio_handle: Optional[str] = Field(None, max_length=64, description="Custom studio handle")


class ChangePasswordRequest(BaseModel):
    current_password: str = Field(..., description="Existing account password for verification")
    new_password: str = Field(..., min_length=8, max_length=128, description="New secure password with minimum 8 characters")


class UserPreferences(BaseModel):
    default_aspect_ratio: str = Field("16:9", description="Default project aspect ratio: 16:9, 9:16, 1:1, etc.")
    default_fps: int = Field(30, description="Default frame rate: 24, 30, 60")
    preferred_preview_quality: str = Field("720p", description="Preview quality: 1080p, 720p, 540p, 360p")
    default_export_preset: str = Field("h264_high", description="Export preset: h264_high, h264_fast, prores")
    snap_to_grid: bool = Field(True, description="Whether timeline snapping is active by default")
    auto_save_interval_sec: int = Field(30, description="Autosave interval in seconds")


class UpdatePreferencesRequest(BaseModel):
    preferences: Dict[str, Any] = Field(..., description="Partial or full dictionary of preference overrides")


class AccountSecurityResponse(BaseModel):
    password_last_changed: Optional[datetime] = None
    active_sessions_count: int = 1
    created_at: datetime
    two_factor_recommended: bool = False
    security_standard: str = "Argon2id + Single-Use Refresh Token Family Rotation"


class AuthoritativeStorageResponse(BaseModel):
    total_quota_bytes: int
    used_asset_bytes: int
    used_render_bytes: int
    total_used_bytes: int
    available_bytes: int
    percent_used: float
    asset_count: int
    render_count: int


class DeleteAccountRequest(BaseModel):
    current_password: str = Field(..., description="Password verification to confirm studio deactivation")
    confirmation_text: str = Field(..., description="Must exactly match 'DELETE MY STUDIO ACCOUNT'")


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
