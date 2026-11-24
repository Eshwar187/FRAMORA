"""
FastAPI Routes for FRAMORA Phase 2K: Owner Control Center & Platform Administration.
Prefix: /api/v2/admin
"""
import os
from typing import Optional
from fastapi import APIRouter, Depends, HTTPException, Query, Request, status
from sqlalchemy.orm import Session

from backend.db.session import get_db
from backend.db.models import User
from backend.auth.dependencies import (
    require_owner,
    require_owner_or_admin,
    get_client_ip,
)
from backend.admin.service import AdminService
from backend.admin.bootstrap import bootstrap_owner as bootstrap_platform_owner
from backend.admin.schemas import (
    PlatformOverviewResponse,
    AdminUserListResponse,
    AdminUserDetailsResponse,
    SuspendUserRequest,
    ChangeRoleRequest,
    AdminProjectListResponse,
    AdminMediaListResponse,
    CleanupOrphanedMediaRequest,
    AdminRenderListResponse,
    AIServiceConfigItem,
    UpdateAIServiceConfigRequest,
    FeatureFlagItem,
    CreateOrUpdateFeatureFlagRequest,
    MaintenanceModeStatus,
    SetMaintenanceModeRequest,
    SystemHealthResponse,
    AdminAuditLogListResponse,
    BootstrapRequest,
    BootstrapResponse,
)

router = APIRouter(prefix="/api/v2/admin", tags=["admin"])


# -----------------------------------------------------------------------------
# Bootstrap (Public endpoint with strict protection / one-time or secret-gated)
# -----------------------------------------------------------------------------

@router.post("/bootstrap", response_model=BootstrapResponse)
def bootstrap_owner(
    req: BootstrapRequest,
    db: Session = Depends(get_db)
):
    """
    Initializes or promotes the first platform owner.
    Guarded against repeated use if owner already exists, unless valid FRAMORA_BOOTSTRAP_SECRET is supplied.
    """
    configured_secret = os.getenv("FRAMORA_BOOTSTRAP_SECRET", "")
    if configured_secret and req.secret_key != configured_secret:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Invalid bootstrap secret key."
        )

    success, msg, user = bootstrap_platform_owner(db, req.email)
    if not success:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=msg
        )

    return BootstrapResponse(
        success=True,
        message=msg,
        user_id=user.id if user else None,
        user_email=user.email if user else None,
        role=user.role if user else None,
    )


# -----------------------------------------------------------------------------
# Platform Overview / Metrics
# -----------------------------------------------------------------------------

@router.get("/overview", response_model=PlatformOverviewResponse)
def get_overview(
    days: int = Query(30, ge=1, le=365),
    current_user: User = Depends(require_owner_or_admin),
    db: Session = Depends(get_db)
):
    """Fetch high-level operational metrics across users, projects, media, and renders."""
    service = AdminService(db)
    return service.get_platform_overview(days=days)


# -----------------------------------------------------------------------------
# User Management
# -----------------------------------------------------------------------------

@router.get("/users", response_model=AdminUserListResponse)
def list_users(
    search: Optional[str] = Query(None, description="Search by email or studio name"),
    role: Optional[str] = Query(None, description="Filter by role: owner, admin, user"),
    is_suspended: Optional[bool] = Query(None, description="Filter by suspension status"),
    page: int = Query(1, ge=1),
    limit: int = Query(25, ge=1, le=100),
    current_user: User = Depends(require_owner_or_admin),
    db: Session = Depends(get_db)
):
    """List and search all users with role, stats and suspension details."""
    service = AdminService(db)
    return service.list_users(search=search, role=role, is_suspended=is_suspended, page=page, limit=limit)


@router.get("/users/{user_id}", response_model=AdminUserDetailsResponse)
def get_user_details(
    user_id: str,
    current_user: User = Depends(require_owner_or_admin),
    db: Session = Depends(get_db)
):
    """Get deep inspection details for a user including storage, projects and renders."""
    service = AdminService(db)
    res = service.get_user_details(user_id)
    if not res:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="User not found.")
    return res


@router.post("/users/{user_id}/suspend")
def suspend_user(
    user_id: str,
    req: SuspendUserRequest,
    request: Request,
    current_user: User = Depends(require_owner_or_admin),
    db: Session = Depends(get_db)
):
    """
    Suspend a user account, revoking all active sessions immediately.
    Guarded against self-suspension.
    """
    client_ip = get_client_ip(request)
    service = AdminService(db)
    success, msg = service.suspend_user(
        actor=current_user,
        target_user_id=user_id,
        reason=req.reason,
        ip_address=client_ip
    )
    if not success:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=msg)
    return {"success": True, "message": msg}


@router.post("/users/{user_id}/reactivate")
def reactivate_user(
    user_id: str,
    request: Request,
    current_user: User = Depends(require_owner_or_admin),
    db: Session = Depends(get_db)
):
    """Reactivate a suspended user account."""
    client_ip = get_client_ip(request)
    service = AdminService(db)
    success, msg = service.reactivate_user(
        actor=current_user,
        target_user_id=user_id,
        ip_address=client_ip
    )
    if not success:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=msg)
    return {"success": True, "message": msg}


@router.post("/users/{user_id}/role")
def change_user_role(
    user_id: str,
    req: ChangeRoleRequest,
    request: Request,
    current_user: User = Depends(require_owner),
    db: Session = Depends(get_db)
):
    """
    Change user role (owner, admin, user).
    Restricted strictly to Platform Owners. Protected against removing the last owner.
    """
    client_ip = get_client_ip(request)
    service = AdminService(db)
    success, msg = service.change_user_role(
        actor=current_user,
        target_user_id=user_id,
        new_role=req.role,
        reason=req.reason,
        ip_address=client_ip
    )
    if not success:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=msg)
    return {"success": True, "message": msg}


@router.post("/users/{user_id}/revoke-sessions")
def revoke_user_sessions(
    user_id: str,
    request: Request,
    current_user: User = Depends(require_owner_or_admin),
    db: Session = Depends(get_db)
):
    """Revoke all active refresh tokens and sessions for a user."""
    client_ip = get_client_ip(request)
    service = AdminService(db)
    count = service.revoke_user_sessions(
        actor=current_user,
        target_user_id=user_id,
        reason="Administrative session revocation",
        ip_address=client_ip
    )
    return {"success": True, "revoked_tokens_count": count}


# -----------------------------------------------------------------------------
# Project & Media Management
# -----------------------------------------------------------------------------

@router.get("/projects", response_model=AdminProjectListResponse)
def list_projects(
    search: Optional[str] = Query(None, description="Search by title"),
    user_id: Optional[str] = Query(None, description="Filter by user"),
    page: int = Query(1, ge=1),
    limit: int = Query(25, ge=1, le=100),
    current_user: User = Depends(require_owner_or_admin),
    db: Session = Depends(get_db)
):
    """List all projects across the platform."""
    service = AdminService(db)
    return service.list_all_projects(search=search, user_id=user_id, page=page, limit=limit)


@router.get("/media", response_model=AdminMediaListResponse)
def list_media(
    search: Optional[str] = Query(None, description="Search by filename"),
    media_type: Optional[str] = Query(None, description="Filter by media type: video, audio, image"),
    user_id: Optional[str] = Query(None, description="Filter by user"),
    unreferenced_only: bool = Query(False, description="Filter for unreferenced media only"),
    page: int = Query(1, ge=1),
    limit: int = Query(25, ge=1, le=100),
    current_user: User = Depends(require_owner_or_admin),
    db: Session = Depends(get_db)
):
    """List all media assets with project reference counts and storage footprints."""
    service = AdminService(db)
    return service.list_all_media(
        search=search,
        media_type=media_type,
        user_id=user_id,
        unreferenced_only=unreferenced_only,
        page=page,
        limit=limit
    )


@router.post("/media/cleanup-orphaned")
def cleanup_orphaned_media(
    req: CleanupOrphanedMediaRequest,
    request: Request,
    current_user: User = Depends(require_owner),
    db: Session = Depends(get_db)
):
    """
    Clean up orphaned media assets that have 0 project references.
    Restricted strictly to Platform Owners and requires explicit confirmation.
    """
    client_ip = get_client_ip(request)
    service = AdminService(db)
    res = service.cleanup_orphaned_media(
        actor=current_user,
        confirm_cleanup=req.confirm_cleanup,
        ip_address=client_ip
    )
    return res


# -----------------------------------------------------------------------------
# Render Operations
# -----------------------------------------------------------------------------

@router.get("/renders", response_model=AdminRenderListResponse)
def list_renders(
    status_filter: Optional[str] = Query(None, alias="status", description="Filter by status: queued, rendering, completed, failed, cancelled"),
    user_id: Optional[str] = Query(None, description="Filter by user"),
    page: int = Query(1, ge=1),
    limit: int = Query(25, ge=1, le=100),
    current_user: User = Depends(require_owner_or_admin),
    db: Session = Depends(get_db)
):
    """List render jobs across all projects and users."""
    service = AdminService(db)
    return service.list_all_renders(status_filter=status_filter, user_id=user_id, page=page, limit=limit)


@router.post("/renders/{render_id}/retry")
def retry_render(
    render_id: str,
    request: Request,
    current_user: User = Depends(require_owner_or_admin),
    db: Session = Depends(get_db)
):
    """Retry a failed or stuck render job."""
    client_ip = get_client_ip(request)
    service = AdminService(db)
    success, msg = service.retry_render_job(actor=current_user, render_id=render_id, ip_address=client_ip)
    if not success:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=msg)
    return {"success": True, "message": msg}


@router.post("/renders/{render_id}/cancel")
def cancel_render(
    render_id: str,
    request: Request,
    current_user: User = Depends(require_owner_or_admin),
    db: Session = Depends(get_db)
):
    """Cancel a queued or running render job."""
    client_ip = get_client_ip(request)
    service = AdminService(db)
    success, msg = service.cancel_render_job(actor=current_user, render_id=render_id, ip_address=client_ip)
    if not success:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=msg)
    return {"success": True, "message": msg}


# -----------------------------------------------------------------------------
# AI Service Governance
# -----------------------------------------------------------------------------

@router.get("/ai-services", response_model=list[AIServiceConfigItem])
def get_ai_services(
    current_user: User = Depends(require_owner_or_admin),
    db: Session = Depends(get_db)
):
    """List all AI capability governance configurations."""
    service = AdminService(db)
    return service.get_ai_service_configs()


@router.put("/ai-services/{capability_id}", response_model=AIServiceConfigItem)
def update_ai_service(
    capability_id: str,
    req: UpdateAIServiceConfigRequest,
    request: Request,
    current_user: User = Depends(require_owner_or_admin),
    db: Session = Depends(get_db)
):
    """Update enablement, processing limits, or rate limits for an AI capability."""
    client_ip = get_client_ip(request)
    service = AdminService(db)
    updated = service.update_ai_service_config(
        actor=current_user,
        capability_id=capability_id,
        is_enabled=req.is_enabled,
        max_duration_sec=req.max_processing_duration_sec,
        rate_limit_per_min=req.rate_limit_per_min,
        config_json=req.config_json,
        ip_address=client_ip
    )
    if not updated:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="AI capability configuration not found.")
    return updated


# -----------------------------------------------------------------------------
# Feature Flags
# -----------------------------------------------------------------------------

@router.get("/feature-flags", response_model=list[FeatureFlagItem])
def get_feature_flags(
    current_user: User = Depends(require_owner_or_admin),
    db: Session = Depends(get_db)
):
    """List all feature flags and rollout rules."""
    service = AdminService(db)
    return service.get_feature_flags()


@router.post("/feature-flags/{key}", response_model=FeatureFlagItem)
def create_or_update_feature_flag(
    key: str,
    req: CreateOrUpdateFeatureFlagRequest,
    request: Request,
    current_user: User = Depends(require_owner_or_admin),
    db: Session = Depends(get_db)
):
    """Create or update a feature flag configuration."""
    client_ip = get_client_ip(request)
    service = AdminService(db)
    flag = service.create_or_update_feature_flag(
        actor=current_user,
        key=key,
        name=req.name,
        description=req.description,
        is_enabled=req.is_enabled,
        rollout_percentage=req.rollout_percentage,
        user_targets=req.user_targets or [],
        ip_address=client_ip
    )
    return flag


# -----------------------------------------------------------------------------
# Maintenance Mode & Emergency Controls
# -----------------------------------------------------------------------------

@router.get("/maintenance", response_model=MaintenanceModeStatus)
def get_maintenance_status(
    current_user: User = Depends(require_owner_or_admin),
    db: Session = Depends(get_db)
):
    """Get current platform maintenance status and active service switches."""
    service = AdminService(db)
    return service.get_maintenance_status()


@router.post("/maintenance", response_model=MaintenanceModeStatus)
def set_maintenance_mode(
    req: SetMaintenanceModeRequest,
    request: Request,
    current_user: User = Depends(require_owner),
    db: Session = Depends(get_db)
):
    """
    Toggle platform maintenance mode or selectively disable services.
    Restricted strictly to Platform Owners.
    """
    client_ip = get_client_ip(request)
    service = AdminService(db)
    return service.set_maintenance_mode(
        actor=current_user,
        is_maintenance=req.is_maintenance_mode,
        reason=req.reason,
        disabled_services=req.disabled_services,
        ip_address=client_ip
    )


# -----------------------------------------------------------------------------
# System Health Monitoring
# -----------------------------------------------------------------------------

@router.get("/health", response_model=SystemHealthResponse)
def check_system_health(
    current_user: User = Depends(require_owner_or_admin),
    db: Session = Depends(get_db)
):
    """
    Perform a genuine, live health inspection across DB, Redis, Storage and Celery.
    Returns zero fabricated status.
    """
    service = AdminService(db)
    return service.check_system_health()


# -----------------------------------------------------------------------------
# Audit Logs
# -----------------------------------------------------------------------------

@router.get("/audit-logs", response_model=AdminAuditLogListResponse)
def list_audit_logs(
    actor_id: Optional[str] = Query(None, description="Filter by actor ID"),
    action: Optional[str] = Query(None, description="Filter by action name"),
    target_resource: Optional[str] = Query(None, description="Filter by resource type"),
    page: int = Query(1, ge=1),
    limit: int = Query(50, ge=1, le=200),
    current_user: User = Depends(require_owner_or_admin),
    db: Session = Depends(get_db)
):
    """Query administrative audit logs with filtering and pagination."""
    service = AdminService(db)
    return service.query_audit_logs(
        actor_id=actor_id,
        action=action,
        target_resource=target_resource,
        page=page,
        limit=limit
    )
