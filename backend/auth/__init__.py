"""
FRAMORA Authentication Package.
"""

from auth.routes import auth_router
from auth.dependencies import (
    get_current_user,
    get_optional_current_user,
    get_current_active_superuser,
    verify_project_ownership,
    authenticate_websocket_user
)
from auth.service import AuthService
from auth.security import (
    hash_password,
    verify_password,
    create_access_token,
    create_refresh_token,
    decode_token
)

__all__ = [
    "auth_router",
    "get_current_user",
    "get_optional_current_user",
    "get_current_active_superuser",
    "verify_project_ownership",
    "authenticate_websocket_user",
    "AuthService",
    "hash_password",
    "verify_password",
    "create_access_token",
    "create_refresh_token",
    "decode_token"
]
