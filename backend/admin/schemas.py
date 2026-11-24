"""
Pydantic schemas for FRAMORA Phase 2K: Owner Control Center & Platform Administration.
"""
from typing import Any, Dict, List, Optional
from datetime import datetime
from pydantic import BaseModel, Field


# -----------------------------------------------------------------------------
# Overview / Platform Metrics
# -----------------------------------------------------------------------------

class PlatformOverviewResponse(BaseModel):
    user_metrics: Dict[str, Any]
    project_metrics: Dict[str, Any]
    media_metrics: Dict[str, Any]
    render_metrics: Dict[str, Any]
    recent_audit_logs: List[Dict[str, Any]]
    generated_at: str


# -----------------------------------------------------------------------------
# User Management
# -----------------------------------------------------------------------------

class AdminUserItem(BaseModel):
    id: str
    email: str
    studio_name: Optional[str] = None
    role: str
    is_active: bool
    is_suspended: bool
    suspended_at: Optional[str] = None
    suspension_reason: Optional[str] = None
    project_count: int = 0
    media_count: int = 0
    render_count: int = 0
    created_at: Optional[str] = None
    last_login_at: Optional[str] = None


class AdminUserListResponse(BaseModel):
    users: List[AdminUserItem]
    total: int
    page: int
    limit: int


class AdminUserDetailsResponse(BaseModel):
    user: Dict[str, Any]
    stats: Dict[str, Any]
    recent_projects: List[Dict[str, Any]]
    recent_media: List[Dict[str, Any]]
    recent_renders: List[Dict[str, Any]]


class SuspendUserRequest(BaseModel):
    reason: str = Field(..., min_length=3, max_length=500, description="Reason for suspension")


class ChangeRoleRequest(BaseModel):
    role: str = Field(..., pattern="^(owner|admin|user)$", description="Role to assign: owner, admin, or user")
    reason: Optional[str] = Field(None, max_length=500)


# -----------------------------------------------------------------------------
# Project & Media Management
# -----------------------------------------------------------------------------

class AdminProjectItem(BaseModel):
    id: str
    title: str
    user_id: str
    user_email: Optional[str] = None
    user_studio: Optional[str] = None
    asset_count: int
    render_count: int
    created_at: Optional[str] = None
    updated_at: Optional[str] = None


class AdminProjectListResponse(BaseModel):
    projects: List[AdminProjectItem]
    total: int
    page: int
    limit: int


class AdminMediaItem(BaseModel):
    id: str
    original_filename: str
    media_type: str
    file_size_bytes: int
    duration_seconds: Optional[float] = None
    user_id: str
    user_email: Optional[str] = None
    has_proxy: bool
    project_count: int
    project_ids: List[str]
    created_at: Optional[str] = None


class AdminMediaListResponse(BaseModel):
    media: List[AdminMediaItem]
    total: int
    page: int
    limit: int


class CleanupOrphanedMediaRequest(BaseModel):
    confirm_cleanup: bool = Field(..., description="Must explicitly confirm intention to delete unreferenced media")


# -----------------------------------------------------------------------------
# Render Operations
# -----------------------------------------------------------------------------

class AdminRenderItem(BaseModel):
    id: str
    project_id: str
    project_title: Optional[str] = None
    user_id: str
    user_email: Optional[str] = None
    status: str
    progress: int
    target_format: Optional[str] = None
    resolution: Optional[str] = None
    duration_seconds: Optional[float] = None
    file_size_bytes: Optional[int] = None
    error_message: Optional[str] = None
    created_at: Optional[str] = None
    completed_at: Optional[str] = None


class AdminRenderListResponse(BaseModel):
    renders: List[AdminRenderItem]
    total: int
    page: int
    limit: int


# -----------------------------------------------------------------------------
# AI Service Governance
# -----------------------------------------------------------------------------

class AIServiceConfigItem(BaseModel):
    capability_id: str
    name: str
    is_enabled: bool
    max_processing_duration_sec: int
    rate_limit_per_min: int
    config_json: Dict[str, Any]
    updated_at: Optional[str] = None
    updated_by: Optional[str] = None


class UpdateAIServiceConfigRequest(BaseModel):
    is_enabled: Optional[bool] = None
    max_processing_duration_sec: Optional[int] = Field(None, ge=1, le=3600)
    rate_limit_per_min: Optional[int] = Field(None, ge=1, le=1000)
    config_json: Optional[Dict[str, Any]] = None


# -----------------------------------------------------------------------------
# Feature Flags
# -----------------------------------------------------------------------------

class FeatureFlagItem(BaseModel):
    key: str
    name: str
    description: Optional[str] = None
    is_enabled: bool
    rollout_percentage: int
    user_targets: List[str]
    updated_at: Optional[str] = None
    updated_by: Optional[str] = None


class CreateOrUpdateFeatureFlagRequest(BaseModel):
    name: str = Field(..., min_length=2, max_length=100)
    description: Optional[str] = None
    is_enabled: bool = False
    rollout_percentage: int = Field(0, ge=0, le=100)
    user_targets: Optional[List[str]] = Field(default_factory=list)


# -----------------------------------------------------------------------------
# Maintenance Mode & Service Switches
# -----------------------------------------------------------------------------

class MaintenanceModeStatus(BaseModel):
    is_maintenance_mode: bool
    reason: Optional[str] = None
    allowed_service_prefixes: List[str]
    disabled_services: List[str]
    active_since: Optional[str] = None
    set_by: Optional[str] = None


class SetMaintenanceModeRequest(BaseModel):
    is_maintenance_mode: bool
    reason: Optional[str] = Field(None, max_length=500)
    disabled_services: Optional[List[str]] = None


# -----------------------------------------------------------------------------
# System Health Monitoring
# -----------------------------------------------------------------------------

class ServiceHealthStatus(BaseModel):
    status: str
    latency_ms: Optional[float] = None
    message: Optional[str] = None
    details: Optional[Dict[str, Any]] = None


class SystemHealthResponse(BaseModel):
    overall_status: str
    database: ServiceHealthStatus
    redis: ServiceHealthStatus
    storage: ServiceHealthStatus
    celery_queues: ServiceHealthStatus
    timestamp: str


# -----------------------------------------------------------------------------
# Audit Logs
# -----------------------------------------------------------------------------

class AdminAuditLogItem(BaseModel):
    id: str
    actor_id: str
    actor_email: str
    action: str
    target_resource: str
    target_id: Optional[str] = None
    previous_value_json: Optional[Dict[str, Any]] = None
    new_value_json: Optional[Dict[str, Any]] = None
    reason: Optional[str] = None
    ip_address: Optional[str] = None
    status: str
    created_at: str


class AdminAuditLogListResponse(BaseModel):
    logs: List[AdminAuditLogItem]
    total: int
    page: int
    limit: int


# -----------------------------------------------------------------------------
# Bootstrap
# -----------------------------------------------------------------------------

class BootstrapRequest(BaseModel):
    email: str = Field(..., description="Email of the user to promote to platform owner")
    secret_key: Optional[str] = Field(None, description="Platform bootstrap secret key if configured")


class BootstrapResponse(BaseModel):
    success: bool
    message: str
    user_id: Optional[str] = None
    user_email: Optional[str] = None
    role: Optional[str] = None
