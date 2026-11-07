"""
FRAMORA Security & Dependency Injection Components.
Enforces OAuth2 Bearer authentication, project tenancy boundaries, and role authorization.
"""

from typing import Optional
from fastapi import Depends, HTTPException, status, Header, Query, WebSocket
from fastapi.security import OAuth2PasswordBearer
from sqlalchemy.orm import Session
import jwt

from db.session import get_session
from db.models import User, Project
from auth.security import decode_token
from auth.service import AuthService
from config import settings

oauth2_scheme = OAuth2PasswordBearer(tokenUrl="/api/auth/login", auto_error=False)


def get_current_user(
    token: Optional[str] = Depends(oauth2_scheme),
    session: Session = Depends(get_session)
) -> User:
    """
    Validates the OAuth2 Bearer JWT token, ensures it is not revoked,
    and returns the active User.
    """
    credentials_exception = HTTPException(
        status_code=status.HTTP_401_UNAUTHORIZED,
        detail="Could not validate credentials or token expired.",
        headers={"WWW-Authenticate": "Bearer"},
    )
    if not token:
        raise credentials_exception

    try:
        payload = decode_token(token)
        if payload.get("type") != "access":
            raise credentials_exception

        jti = payload.get("jti")
        if AuthService.is_token_revoked(session, jti):
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="Token has been revoked.",
                headers={"WWW-Authenticate": "Bearer"}
            )

        user_id = payload.get("sub")
        if not user_id:
            raise credentials_exception

        user = AuthService.get_user_by_id(session, user_id)
        if not user or not user.is_active:
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="User account is inactive or not found.",
                headers={"WWW-Authenticate": "Bearer"}
            )
        return user

    except jwt.ExpiredSignatureError:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Token has expired.",
            headers={"WWW-Authenticate": "Bearer"}
        )
    except jwt.PyJWTError:
        raise credentials_exception


def get_optional_current_user(
    token: Optional[str] = Depends(oauth2_scheme),
    session: Session = Depends(get_session)
) -> Optional[User]:
    """
    Permits unauthenticated development fallback while attaching User when provided.
    In production mode (settings.is_production), authentication is mandatory.
    """
    if not token:
        if settings.is_production:
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="Authentication required in production environment.",
                headers={"WWW-Authenticate": "Bearer"}
            )
        return None
    try:
        return get_current_user(token=token, session=session)
    except HTTPException:
        if settings.is_production:
            raise
        return None


def get_current_active_superuser(
    current_user: User = Depends(get_current_user)
) -> User:
    """Restricts endpoint access to administrators."""
    if not current_user.is_superuser:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Operation requires administrator privileges."
        )
    return current_user


def verify_project_ownership(
    project_id: str,
    current_user: Optional[User],
    session: Session
) -> Project:
    """
    Validates that the project exists and belongs to the authenticated user.
    Raises 404 if project does not exist, and 403 if belonging to another user.
    """
    project = session.get(Project, project_id)
    if not project or project.deleted_at is not None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Project '{project_id}' not found."
        )

    # If project has an assigned owner, enforce user tenancy
    if project.user_id:
        if not current_user or not hasattr(current_user, "id") or (project.user_id != current_user.id and not getattr(current_user, "is_superuser", False)):
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="You do not have permission to access or modify this project."
            )
    elif settings.is_production and (not current_user or not hasattr(current_user, "id")):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Authentication required to access project in production."
        )

    return project

    # Legacy or unassigned project: auto-bind to current user if unclaimed
    if not project.user_id:
        project.user_id = current_user.id
        session.commit()

    return project


def authenticate_websocket_user(
    session: Session,
    token: Optional[str]
) -> User:
    """
    Authenticates a WebSocket connection using a JWT token passed via query parameter.
    """
    if not token:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Missing authorization token.")
    try:
        payload = decode_token(token)
        jti = payload.get("jti")
        if AuthService.is_token_revoked(session, jti):
            raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Token revoked.")
        user_id = payload.get("sub")
        user = AuthService.get_user_by_id(session, user_id)
        if not user or not user.is_active:
            raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="User not found or inactive.")
        return user
    except Exception as e:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail=f"Invalid token: {str(e)}")
