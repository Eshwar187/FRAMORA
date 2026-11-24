"""
FRAMORA Administrative Core Service (Phase 2K).
Implements database-backed business logic for:
- Platform Overview & Statistics
- User Management & Session Invalidation
- Project & Media Inspection & Safe Orphan Cleanup
- Render Job Lifecycle & Cancellation
- AI Capability Switches & Limits
- Feature Flag Evaluation & Management
- Maintenance Mode & Operational Service Controls
- Real Environment Health Monitoring
- Immutable Admin Audit Trail
"""

import os
import shutil
import hashlib
from datetime import datetime, timezone, timedelta
from typing import Dict, Any, List, Optional, Tuple
from pathlib import Path
from sqlalchemy.orm import Session
from sqlalchemy import select, func, and_, or_, desc, update, delete

from db.models import (
    User, Project, MediaAsset, RenderJob, MediaProcessingJob,
    TokenRevocation, RefreshToken, AdminAuditLog, FeatureFlag,
    AIServiceConfig, SystemSetting
)
from auth.service import AuthService
from config import settings


DEFAULT_AI_CAPABILITIES = [
    {
        "capability_id": "media_intelligence",
        "name": "Multimodal Media Intelligence",
        "is_enabled": True,
        "max_processing_duration_sec": 600.0,
        "rate_limit_per_min": 20,
        "config_json": {"extract_keyframes": True, "detect_objects": False}
    },
    {
        "capability_id": "scene_detection",
        "name": "FFmpeg Scene & Cut Detector",
        "is_enabled": True,
        "max_processing_duration_sec": 300.0,
        "rate_limit_per_min": 30,
        "config_json": {"scene_threshold": 0.28, "min_scene_len": 1.2}
    },
    {
        "capability_id": "transcript_analysis",
        "name": "Whisper Transcript & Diarization",
        "is_enabled": True,
        "max_processing_duration_sec": 900.0,
        "rate_limit_per_min": 15,
        "config_json": {"word_timestamps": True, "diarization": True}
    },
    {
        "capability_id": "semantic_search",
        "name": "Semantic Footage & Scene Search",
        "is_enabled": True,
        "max_processing_duration_sec": 30.0,
        "rate_limit_per_min": 60,
        "config_json": {"use_pgvector": True, "fallback_fts": True}
    },
    {
        "capability_id": "ai_edit_agent",
        "name": "Natural Language AI Edit Agent",
        "is_enabled": True,
        "max_processing_duration_sec": 60.0,
        "rate_limit_per_min": 30,
        "config_json": {"max_turns": 20, "auto_preview": True}
    },
    {
        "capability_id": "shorts_generation",
        "name": "Intelligent Shorts Engine",
        "is_enabled": True,
        "max_processing_duration_sec": 180.0,
        "rate_limit_per_min": 10,
        "config_json": {"default_preset": "viral_hook_fast"}
    },
    {
        "capability_id": "broll_intelligence",
        "name": "Contextual B-Roll Suggester",
        "is_enabled": True,
        "max_processing_duration_sec": 60.0,
        "rate_limit_per_min": 30,
        "config_json": {"fatigue_threshold_sec": 7.5}
    },
    {
        "capability_id": "audio_intelligence",
        "name": "Acoustic & Loudness Intelligence",
        "is_enabled": True,
        "max_processing_duration_sec": 120.0,
        "rate_limit_per_min": 40,
        "config_json": {"measure_ebur128": True}
    },
    {
        "capability_id": "caption_generation",
        "name": "Kinetic Caption & QA Engine",
        "is_enabled": True,
        "max_processing_duration_sec": 60.0,
        "rate_limit_per_min": 50,
        "config_json": {"burn_subtitles": True}
    }
]

DEFAULT_FEATURE_FLAGS = [
    {
        "key": "enable_ai_agent_chat",
        "name": "AI Edit Copilot Chat Assistant",
        "description": "Enables the natural-language conversational edit agent modal.",
        "is_enabled": True,
        "rollout_percentage": 100
    },
    {
        "key": "enable_contextual_broll",
        "name": "Contextual B-Roll Recommendation Engine",
        "description": "Enables multi-factor dialogue matching for Track V2 cutaways.",
        "is_enabled": True,
        "rollout_percentage": 100
    },
    {
        "key": "enable_audio_finishing_suite",
        "name": "Professional Audio & Finishing Suite",
        "description": "Enables EBU R128 loudness analysis, speech enhancement and pre-flight export QA.",
        "is_enabled": True,
        "rollout_percentage": 100
    },
    {
        "key": "enable_cloud_nvenc_acceleration",
        "name": "Hardware NVENC Video Encoding",
        "description": "Permits direct GPU encoding pipeline over CPU fallback.",
        "is_enabled": True,
        "rollout_percentage": 100
    }
]


class AdminService:
    """
    Central business logic coordinator for the FRAMORA Owner Control Center.
    Supports both instance-based (AdminService(session)) and static method access.
    """

    def __init__(self, session: Optional[Session] = None):
        self.session = session

    # =========================================================================
    # 1. Platform Overview & Metrics
    # =========================================================================

    def get_platform_overview(
        self,
        days: int = 30,
        start_date: Optional[datetime] = None,
        end_date: Optional[datetime] = None,
        session: Optional[Session] = None
    ) -> Dict[str, Any]:
        """Calculates real database-backed platform metrics and statistics."""
        s = session or self.session
        if not s:
            raise ValueError("Database session required.")
        # 1. User stats
        user_filter = [User.deleted_at.is_(None)]
        if start_date:
            user_filter.append(User.created_at >= start_date)
        if end_date:
            user_filter.append(User.created_at <= end_date)

        total_users = session.scalar(select(func.count(User.id)).where(*user_filter)) or 0
        active_users = session.scalar(
            select(func.count(User.id)).where(
                and_(
                    *user_filter,
                    User.is_active.is_(True),
                    User.is_suspended.is_(False)
                )
            )
        ) or 0
        suspended_users = session.scalar(
            select(func.count(User.id)).where(
                and_(
                    *user_filter,
                    User.is_suspended.is_(True)
                )
            )
        ) or 0

        # 2. Projects & Media
        total_projects = session.scalar(select(func.count(Project.id)).where(Project.deleted_at.is_(None))) or 0
        total_media_assets = session.scalar(select(func.count(MediaAsset.id)).where(MediaAsset.deleted_at.is_(None))) or 0

        # Total storage consumption
        total_storage_bytes = session.scalar(
            select(func.coalesce(func.sum(User.used_storage_bytes), 0)).where(User.deleted_at.is_(None))
        ) or 0

        # 3. Render Jobs Stats
        queued_renders = session.scalar(select(func.count(RenderJob.id)).where(RenderJob.status == "queued")) or 0
        running_renders = session.scalar(select(func.count(RenderJob.id)).where(RenderJob.status == "running")) or 0
        completed_renders = session.scalar(select(func.count(RenderJob.id)).where(RenderJob.status == "completed")) or 0
        failed_renders = session.scalar(select(func.count(RenderJob.id)).where(RenderJob.status == "failed")) or 0

        # 4. Recent audit activity
        recent_audits = session.execute(
            select(AdminAuditLog).order_by(AdminAuditLog.created_at.desc()).limit(10)
        ).scalars().all()

        activity_items = [
            {
                "id": a.id,
                "actor_email": a.actor_email,
                "action": a.action,
                "target_resource": a.target_resource,
                "target_id": a.target_id,
                "reason": a.reason,
                "status": a.status,
                "created_at": a.created_at.isoformat()
            }
            for a in recent_audits
        ]

        return {
            "total_users": total_users,
            "active_users": active_users,
            "suspended_users": suspended_users,
            "total_projects": total_projects,
            "total_media_assets": total_media_assets,
            "total_storage_bytes": total_storage_bytes,
            "total_storage_mb": round(total_storage_bytes / (1024 * 1024), 2),
            "queued_renders": queued_renders,
            "running_renders": running_renders,
            "completed_renders": completed_renders,
            "failed_renders": failed_renders,
            "recent_activity": activity_items,
            "queried_at": datetime.now(timezone.utc).isoformat()
        }

    # =========================================================================
    # 2. User Management
    # =========================================================================

    @staticmethod
    def list_users(
        session: Session,
        search: Optional[str] = None,
        status_filter: Optional[str] = None, # 'active', 'suspended', 'all'
        page: int = 1,
        limit: int = 25
    ) -> Dict[str, Any]:
        """Lists users with search, status filtering, and project counts."""
        query = select(User).where(User.deleted_at.is_(None))

        if search:
            s = f"%{search.strip().lower()}%"
            query = query.where(or_(func.lower(User.email).like(s), func.lower(User.full_name).like(s)))

        if status_filter == "suspended":
            query = query.where(User.is_suspended.is_(True))
        elif status_filter == "active":
            query = query.where(and_(User.is_active.is_(True), User.is_suspended.is_(False)))

        total = session.scalar(select(func.count()).select_from(query.subquery())) or 0
        offset = (page - 1) * limit

        users = session.execute(
            query.order_by(User.created_at.desc()).offset(offset).limit(limit)
        ).scalars().all()

        items = []
        for u in users:
            proj_count = session.scalar(
                select(func.count(Project.id)).where(and_(Project.user_id == u.id, Project.deleted_at.is_(None)))
            ) or 0
            items.append({
                "id": u.id,
                "email": u.email,
                "full_name": u.full_name,
                "role": getattr(u, "role", "user"),
                "is_active": u.is_active,
                "is_suspended": getattr(u, "is_suspended", False),
                "suspended_at": u.suspended_at.isoformat() if getattr(u, "suspended_at", None) else None,
                "suspension_reason": getattr(u, "suspension_reason", None),
                "storage_quota_bytes": u.storage_quota_bytes,
                "used_storage_bytes": u.used_storage_bytes,
                "project_count": proj_count,
                "created_at": u.created_at.isoformat(),
                "updated_at": u.updated_at.isoformat()
            })

        return {
            "users": items,
            "total": total,
            "page": page,
            "limit": limit,
            "pages": (total + limit - 1) // limit if limit > 0 else 1
        }

    @staticmethod
    def get_user_details(session: Session, user_id: str) -> Optional[Dict[str, Any]]:
        """Returns deep user profile, associated projects, and storage breakdown."""
        user = session.get(User, user_id)
        if not user or user.deleted_at is not None:
            return None

        projects = session.execute(
            select(Project).where(and_(Project.user_id == user.id, Project.deleted_at.is_(None))).order_by(Project.updated_at.desc())
        ).scalars().all()

        project_summaries = [
            {
                "id": p.id,
                "title": p.title,
                "version_number": p.current_version_number,
                "created_at": p.created_at.isoformat(),
                "updated_at": p.updated_at.isoformat()
            }
            for p in projects
        ]

        return {
            "id": user.id,
            "email": user.email,
            "full_name": user.full_name,
            "role": getattr(user, "role", "user"),
            "is_superuser": user.is_superuser,
            "is_active": user.is_active,
            "is_suspended": getattr(user, "is_suspended", False),
            "suspended_at": user.suspended_at.isoformat() if getattr(user, "suspended_at", None) else None,
            "suspension_reason": getattr(user, "suspension_reason", None),
            "storage_quota_bytes": user.storage_quota_bytes,
            "used_storage_bytes": user.used_storage_bytes,
            "storage_usage_percent": round((user.used_storage_bytes / max(1, user.storage_quota_bytes)) * 100.0, 1),
            "created_at": user.created_at.isoformat(),
            "updated_at": user.updated_at.isoformat(),
            "projects": project_summaries
        }

    @staticmethod
    def suspend_user(
        session: Session,
        actor_user: User,
        target_user_id: str,
        reason: str,
        ip_address: str = "127.0.0.1"
    ) -> Tuple[bool, str]:
        """
        Suspends an account and revokes all active authentication tokens.
        Safety guard: Prevent self-suspension!
        """
        if actor_user.id == target_user_id:
            return False, "Safety Violation: You cannot suspend your own active administrator account."

        target = session.get(User, target_user_id)
        if not target or target.deleted_at is not None:
            return False, "Target user not found."

        if getattr(target, "role", "user") == "owner" and getattr(actor_user, "role", "user") != "owner":
            return False, "Permission Denied: Only a platform owner can suspend another owner."

        prev_state = {"is_suspended": getattr(target, "is_suspended", False)}
        target.is_suspended = True
        target.suspended_at = datetime.now(timezone.utc)
        target.suspension_reason = reason.strip()

        # Invalidate all active refresh and access tokens
        AuthService.revoke_all_user_sessions(session, target_user_id)

        # Audit
        audit = AdminAuditLog(
            actor_id=actor_user.id,
            actor_email=actor_user.email,
            action="user.suspend",
            target_resource="user",
            target_id=target_user_id,
            previous_value_json=prev_state,
            new_value_json={"is_suspended": True, "reason": reason},
            reason=reason,
            ip_address=ip_address,
            status="success"
        )
        session.add(audit)
        session.commit()
        return True, f"Successfully suspended user '{target.email}' and revoked active sessions."

    @staticmethod
    def reactivate_user(
        session: Session,
        actor_user: User,
        target_user_id: str,
        reason: str = "Reactivated by administrator",
        ip_address: str = "127.0.0.1"
    ) -> Tuple[bool, str]:
        """Reactivates a previously suspended user account."""
        target = session.get(User, target_user_id)
        if not target or target.deleted_at is not None:
            return False, "Target user not found."

        prev_state = {"is_suspended": getattr(target, "is_suspended", False)}
        target.is_suspended = False
        target.is_active = True
        target.suspended_at = None
        target.suspension_reason = None

        audit = AdminAuditLog(
            actor_id=actor_user.id,
            actor_email=actor_user.email,
            action="user.reactivate",
            target_resource="user",
            target_id=target_user_id,
            previous_value_json=prev_state,
            new_value_json={"is_suspended": False, "is_active": True},
            reason=reason,
            ip_address=ip_address,
            status="success"
        )
        session.add(audit)
        session.commit()
        return True, f"Successfully reactivated user '{target.email}'."

    @staticmethod
    def revoke_user_sessions(
        session: Session,
        actor_user: User,
        target_user_id: str,
        reason: str = "Administrative session revocation",
        ip_address: str = "127.0.0.1"
    ) -> Tuple[bool, str]:
        """Revokes all active sessions for a user without suspending the account."""
        target = session.get(User, target_user_id)
        if not target:
            return False, "User not found."

        AuthService.revoke_all_user_sessions(session, target_user_id)

        audit = AdminAuditLog(
            actor_id=actor_user.id,
            actor_email=actor_user.email,
            action="user.revoke_sessions",
            target_resource="user",
            target_id=target_user_id,
            reason=reason,
            ip_address=ip_address,
            status="success"
        )
        session.add(audit)
        session.commit()
        return True, f"All active sessions for '{target.email}' have been revoked."

    @staticmethod
    def change_user_role(
        session: Session,
        actor_user: User,
        target_user_id: str,
        new_role: str, # 'owner', 'admin', 'user'
        reason: str,
        ip_address: str = "127.0.0.1"
    ) -> Tuple[bool, str]:
        """Updates a user's administrative role. Strictly owner-authorized."""
        if getattr(actor_user, "role", "user") != "owner" and not actor_user.is_superuser:
            return False, "Permission Denied: Only a platform owner can alter user administrative roles."

        target = session.get(User, target_user_id)
        if not target or target.deleted_at is not None:
            return False, "Target user not found."

        if new_role not in ("owner", "admin", "user"):
            return False, f"Invalid role '{new_role}'. Must be 'owner', 'admin', or 'user'."

        # Prevent demoting the last owner
        if getattr(target, "role", "user") == "owner" and new_role != "owner":
            owner_count = session.scalar(
                select(func.count(User.id)).where(and_(User.role == "owner", User.deleted_at.is_(None)))
            ) or 0
            if owner_count <= 1:
                return False, "Safety Violation: Cannot demote the sole remaining platform owner."

        prev_role = getattr(target, "role", "user")
        target.role = new_role
        target.is_superuser = bool(new_role in ("owner", "admin"))

        audit = AdminAuditLog(
            actor_id=actor_user.id,
            actor_email=actor_user.email,
            action="user.role_change",
            target_resource="user",
            target_id=target_user_id,
            previous_value_json={"role": prev_role, "is_superuser": target.is_superuser},
            new_value_json={"role": new_role, "is_superuser": target.is_superuser},
            reason=reason,
            ip_address=ip_address,
            status="success"
        )
        session.add(audit)
        session.commit()
        return True, f"Updated role for '{target.email}' to '{new_role}'."

    # =========================================================================
    # 3. Project & Media Management
    # =========================================================================

    @staticmethod
    def list_all_projects(
        session: Session,
        search: Optional[str] = None,
        page: int = 1,
        limit: int = 25
    ) -> Dict[str, Any]:
        """Lists projects across all platform users."""
        query = select(Project).where(Project.deleted_at.is_(None))

        if search:
            s = f"%{search.strip().lower()}%"
            query = query.where(func.lower(Project.title).like(s))

        total = session.scalar(select(func.count()).select_from(query.subquery())) or 0
        offset = (page - 1) * limit

        projects = session.execute(
            query.order_by(Project.updated_at.desc()).offset(offset).limit(limit)
        ).scalars().all()

        items = []
        for p in projects:
            owner = session.get(User, p.user_id) if p.user_id else None
            items.append({
                "id": p.id,
                "title": p.title,
                "user_id": p.user_id,
                "owner_email": owner.email if owner else "unassigned",
                "current_version_number": p.current_version_number,
                "created_at": p.created_at.isoformat(),
                "updated_at": p.updated_at.isoformat()
            })

        return {
            "projects": items,
            "total": total,
            "page": page,
            "limit": limit,
            "pages": (total + limit - 1) // limit if limit > 0 else 1
        }

    @staticmethod
    def list_all_media(
        session: Session,
        search: Optional[str] = None,
        orphaned_only: bool = False,
        page: int = 1,
        limit: int = 25
    ) -> Dict[str, Any]:
        """Lists media assets with ownership and project reference status."""
        query = select(MediaAsset).where(MediaAsset.deleted_at.is_(None))

        if search:
            s = f"%{search.strip().lower()}%"
            query = query.where(func.lower(MediaAsset.original_filename).like(s))

        total = session.scalar(select(func.count()).select_from(query.subquery())) or 0
        offset = (page - 1) * limit

        assets = session.execute(
            query.order_by(MediaAsset.created_at.desc()).offset(offset).limit(limit)
        ).scalars().all()

        items = []
        for a in assets:
            owner = session.get(User, a.user_id) if a.user_id else None
            project = session.get(Project, a.project_id) if a.project_id else None
            is_orphaned = bool(project is None or project.deleted_at is not None)

            if orphaned_only and not is_orphaned:
                continue

            items.append({
                "id": a.id,
                "original_filename": a.original_filename,
                "file_size_bytes": a.file_size_bytes,
                "file_size_mb": round(a.file_size_bytes / (1024 * 1024), 2),
                "duration_seconds": a.duration_seconds,
                "mime_type": a.mime_type,
                "project_id": a.project_id,
                "project_title": project.title if project else None,
                "user_id": a.user_id,
                "owner_email": owner.email if owner else "unassigned",
                "is_orphaned": is_orphaned,
                "created_at": a.created_at.isoformat()
            })

        return {
            "media": items,
            "total": total,
            "page": page,
            "limit": limit,
            "pages": (total + limit - 1) // limit if limit > 0 else 1
        }

    @staticmethod
    def cleanup_orphaned_media(
        session: Session,
        actor_user: User,
        confirm_cleanup: bool = False,
        ip_address: str = "127.0.0.1"
    ) -> Tuple[bool, str, int]:
        """
        Safely identifies and removes truly orphaned media assets not referenced by any project.
        Enforces explicit confirm_cleanup requirement.
        """
        if not confirm_cleanup:
            return False, "Cleanup not confirmed. Pass confirm_cleanup=True to execute safe orphan removal.", 0

        # Find orphaned assets
        assets = session.execute(
            select(MediaAsset).where(MediaAsset.deleted_at.is_(None))
        ).scalars().all()

        deleted_count = 0
        freed_bytes = 0

        uploads_dir = Path(__file__).resolve().parent.parent / "uploads"

        for a in assets:
            proj = session.get(Project, a.project_id) if a.project_id else None
            if proj is None or proj.deleted_at is not None:
                # Genuinely orphaned
                a.deleted_at = datetime.now(timezone.utc)
                deleted_count += 1
                freed_bytes += a.file_size_bytes

                # Decrement user storage
                if a.user_id:
                    u = session.get(User, a.user_id)
                    if u:
                        u.used_storage_bytes = max(0, u.used_storage_bytes - a.file_size_bytes)

                # Delete disk file safely
                cand = uploads_dir / a.original_filename
                if cand.exists():
                    try:
                        cand.unlink()
                    except Exception:
                        pass

        if deleted_count > 0:
            audit = AdminAuditLog(
                actor_id=actor_user.id,
                actor_email=actor_user.email,
                action="media.cleanup_orphaned",
                target_resource="media",
                reason=f"Safe orphan cleanup removed {deleted_count} unused assets.",
                new_value_json={"deleted_count": deleted_count, "freed_bytes": freed_bytes},
                ip_address=ip_address,
                status="success"
            )
            session.add(audit)
            session.commit()

        return True, f"Cleaned up {deleted_count} orphaned assets, freeing {freed_bytes / (1024 * 1024):.1f} MB.", deleted_count

    # =========================================================================
    # 4. Render and Background Job Operations
    # =========================================================================

    @staticmethod
    def list_all_renders(
        session: Session,
        status_filter: Optional[str] = None,
        page: int = 1,
        limit: int = 25
    ) -> Dict[str, Any]:
        """Lists render operations across all platform users."""
        query = select(RenderJob)

        if status_filter and status_filter != "all":
            query = query.where(RenderJob.status == status_filter)

        total = session.scalar(select(func.count()).select_from(query.subquery())) or 0
        offset = (page - 1) * limit

        jobs = session.execute(
            query.order_by(RenderJob.created_at.desc()).offset(offset).limit(limit)
        ).scalars().all()

        items = []
        for j in jobs:
            owner = session.get(User, j.user_id) if j.user_id else None
            proj = session.get(Project, j.project_id) if j.project_id else None

            dur = None
            if j.started_at and j.completed_at:
                dur = round((j.completed_at - j.started_at).total_seconds(), 1)

            items.append({
                "id": j.id,
                "project_id": j.project_id,
                "project_title": proj.title if proj else None,
                "user_id": j.user_id,
                "owner_email": owner.email if owner else "unassigned",
                "status": j.status,
                "progress_percent": j.progress_percent,
                "current_stage": j.current_stage,
                "retry_count": j.retry_count,
                "duration_seconds": dur,
                "actual_size_bytes": j.actual_size_bytes,
                "output_uri": j.output_uri,
                "error_message": j.error_message,
                "created_at": j.created_at.isoformat(),
                "started_at": j.started_at.isoformat() if j.started_at else None,
                "completed_at": j.completed_at.isoformat() if j.completed_at else None
            })

        return {
            "renders": items,
            "total": total,
            "page": page,
            "limit": limit,
            "pages": (total + limit - 1) // limit if limit > 0 else 1
        }

    @staticmethod
    def retry_render_job(
        session: Session,
        actor_user: User,
        job_id: str,
        ip_address: str = "127.0.0.1"
    ) -> Tuple[bool, str]:
        """Re-queues an eligible failed or cancelled render job safely."""
        job = session.get(RenderJob, job_id)
        if not job:
            return False, "Render job not found."

        if job.status not in ("failed", "cancelled"):
            return False, f"Job in status '{job.status}' is not eligible for retry."

        job.status = "queued"
        job.progress_percent = 5
        job.current_stage = "queued"
        job.retry_count += 1
        job.error_message = None

        audit = AdminAuditLog(
            actor_id=actor_user.id,
            actor_email=actor_user.email,
            action="render.retry",
            target_resource="render_job",
            target_id=job_id,
            reason="Administrator manual retry of failed job",
            ip_address=ip_address,
            status="success"
        )
        session.add(audit)
        session.commit()
        return True, f"Render job '{job_id}' successfully re-queued for execution."

    @staticmethod
    def cancel_render_job(
        session: Session,
        actor_user: User,
        job_id: str,
        reason: str = "Cancelled by administrator",
        ip_address: str = "127.0.0.1"
    ) -> Tuple[bool, str]:
        """Cancels a running or queued render job safely."""
        job = session.get(RenderJob, job_id)
        if not job:
            return False, "Render job not found."

        if job.status in ("completed", "cancelled"):
            return False, f"Cannot cancel job in terminal status '{job.status}'."

        job.status = "cancelled"
        job.current_stage = "cancelled"
        job.error_message = f"Cancelled by administrator: {reason}"
        job.completed_at = datetime.now(timezone.utc)

        audit = AdminAuditLog(
            actor_id=actor_user.id,
            actor_email=actor_user.email,
            action="render.cancel",
            target_resource="render_job",
            target_id=job_id,
            reason=reason,
            ip_address=ip_address,
            status="success"
        )
        session.add(audit)
        session.commit()
        return True, f"Render job '{job_id}' marked cancelled."

    # =========================================================================
    # 5. AI Service Management & Capability Switches
    # =========================================================================

    @staticmethod
    def get_ai_service_configs(session: Session) -> List[Dict[str, Any]]:
        """Returns all registered AI service capabilities, auto-seeding defaults if needed."""
        configs = session.execute(select(AIServiceConfig)).scalars().all()
        if not configs:
            # Seed defaults
            for cap in DEFAULT_AI_CAPABILITIES:
                cfg = AIServiceConfig(
                    capability_id=cap["capability_id"],
                    name=cap["name"],
                    is_enabled=cap["is_enabled"],
                    max_processing_duration_sec=cap["max_processing_duration_sec"],
                    rate_limit_per_min=cap["rate_limit_per_min"],
                    config_json=cap["config_json"]
                )
                session.add(cfg)
            session.commit()
            configs = session.execute(select(AIServiceConfig)).scalars().all()

        return [
            {
                "id": c.id,
                "capability_id": c.capability_id,
                "name": c.name,
                "is_enabled": c.is_enabled,
                "max_processing_duration_sec": c.max_processing_duration_sec,
                "rate_limit_per_min": c.rate_limit_per_min,
                "config_json": c.config_json,
                "updated_at": c.updated_at.isoformat(),
                "updated_by": c.updated_by
            }
            for c in configs
        ]

    @staticmethod
    def update_ai_service_config(
        session: Session,
        actor_user: User,
        capability_id: str,
        is_enabled: Optional[bool] = None,
        max_duration: Optional[float] = None,
        rate_limit: Optional[int] = None,
        config_json: Optional[dict] = None,
        ip_address: str = "127.0.0.1"
    ) -> Tuple[bool, str]:
        """Updates AI capability configuration and records audit entry."""
        cfg = session.execute(
            select(AIServiceConfig).where(AIServiceConfig.capability_id == capability_id)
        ).scalar_one_or_none()

        if not cfg:
            return False, f"AI capability '{capability_id}' not found."

        prev = {
            "is_enabled": cfg.is_enabled,
            "max_processing_duration_sec": cfg.max_processing_duration_sec,
            "rate_limit_per_min": cfg.rate_limit_per_min
        }

        if is_enabled is not None:
            cfg.is_enabled = is_enabled
        if max_duration is not None:
            cfg.max_processing_duration_sec = max(10.0, max_duration)
        if rate_limit is not None:
            cfg.rate_limit_per_min = max(1, rate_limit)
        if config_json is not None:
            cfg.config_json = config_json

        cfg.updated_at = datetime.now(timezone.utc)
        cfg.updated_by = actor_user.email

        audit = AdminAuditLog(
            actor_id=actor_user.id,
            actor_email=actor_user.email,
            action="ai_service.update",
            target_resource="ai_service",
            target_id=capability_id,
            previous_value_json=prev,
            new_value_json={"is_enabled": cfg.is_enabled, "max_duration": cfg.max_processing_duration_sec},
            reason=f"Updated capability {capability_id} settings",
            ip_address=ip_address,
            status="success"
        )
        session.add(audit)
        session.commit()
        return True, f"AI capability '{capability_id}' updated successfully."

    @staticmethod
    def is_ai_capability_enabled(session: Session, capability_id: str) -> bool:
        """Enforces runtime AI feature switches in actual execution paths."""
        cfg = session.execute(
            select(AIServiceConfig).where(AIServiceConfig.capability_id == capability_id)
        ).scalar_one_or_none()
        if cfg is None:
            return True # Enabled by default if not explicitly recorded
        return bool(cfg.is_enabled)

    # =========================================================================
    # 6. Feature Flags
    # =========================================================================

    @staticmethod
    def get_feature_flags(session: Session) -> List[Dict[str, Any]]:
        """Returns all feature flags, auto-seeding defaults if empty."""
        flags = session.execute(select(FeatureFlag)).scalars().all()
        if not flags:
            for f in DEFAULT_FEATURE_FLAGS:
                flag = FeatureFlag(
                    key=f["key"],
                    name=f["name"],
                    description=f["description"],
                    is_enabled=f["is_enabled"],
                    rollout_percentage=f["rollout_percentage"],
                    user_targets_json=[]
                )
                session.add(flag)
            session.commit()
            flags = session.execute(select(FeatureFlag)).scalars().all()

        return [
            {
                "id": f.id,
                "key": f.key,
                "name": f.name,
                "description": f.description,
                "is_enabled": f.is_enabled,
                "rollout_percentage": f.rollout_percentage,
                "user_targets": f.user_targets_json,
                "updated_at": f.updated_at.isoformat(),
                "updated_by": f.updated_by
            }
            for f in flags
        ]

    @staticmethod
    def create_or_update_feature_flag(
        session: Session,
        actor_user: User,
        key: str,
        name: Optional[str] = None,
        description: Optional[str] = None,
        is_enabled: Optional[bool] = None,
        rollout_percentage: Optional[int] = None,
        user_targets: Optional[list] = None,
        ip_address: str = "127.0.0.1"
    ) -> Tuple[bool, str]:
        """Creates or updates a feature flag with audit tracking."""
        flag = session.execute(
            select(FeatureFlag).where(FeatureFlag.key == key)
        ).scalar_one_or_none()

        if not flag:
            flag = FeatureFlag(
                key=key,
                name=name or key,
                description=description,
                is_enabled=is_enabled if is_enabled is not None else True,
                rollout_percentage=rollout_percentage if rollout_percentage is not None else 100,
                user_targets_json=user_targets or [],
                updated_by=actor_user.email
            )
            session.add(flag)
            action = "feature_flag.create"
            prev = None
        else:
            prev = {"is_enabled": flag.is_enabled, "rollout": flag.rollout_percentage}
            if name is not None:
                flag.name = name
            if description is not None:
                flag.description = description
            if is_enabled is not None:
                flag.is_enabled = is_enabled
            if rollout_percentage is not None:
                flag.rollout_percentage = min(100, max(0, rollout_percentage))
            if user_targets is not None:
                flag.user_targets_json = user_targets
            flag.updated_at = datetime.now(timezone.utc)
            flag.updated_by = actor_user.email
            action = "feature_flag.update"

        audit = AdminAuditLog(
            actor_id=actor_user.id,
            actor_email=actor_user.email,
            action=action,
            target_resource="feature_flag",
            target_id=key,
            previous_value_json=prev,
            new_value_json={"is_enabled": flag.is_enabled, "rollout": flag.rollout_percentage},
            reason="Feature flag state modified",
            ip_address=ip_address,
            status="success"
        )
        session.add(audit)
        session.commit()
        return True, f"Feature flag '{key}' saved successfully."

    @staticmethod
    def evaluate_feature_flag(
        session: Session,
        key: str,
        user_id: Optional[str] = None,
        user_email: Optional[str] = None
    ) -> bool:
        """
        Evaluates whether a feature flag is active for a given caller:
        1. If flag does not exist or is disabled -> False
        2. If user_id or user_email is in explicit user_targets -> True
        3. If rollout percentage is 100% -> True
        4. If rollout percentage < 100% -> deterministic hashing of user identifier
        """
        flag = session.execute(
            select(FeatureFlag).where(FeatureFlag.key == key)
        ).scalar_one_or_none()

        if not flag or not flag.is_enabled:
            return False

        targets = flag.user_targets_json or []
        if (user_id and user_id in targets) or (user_email and user_email.lower() in [t.lower() for t in targets]):
            return True

        if flag.rollout_percentage >= 100:
            return True
        if flag.rollout_percentage <= 0:
            return False

        # Deterministic percentage bucket
        seed = user_id or user_email or "anonymous"
        h = int(hashlib.md5(f"{key}:{seed}".encode()).hexdigest(), 16)
        bucket = h % 100
        return bucket < flag.rollout_percentage

    # =========================================================================
    # 7. Maintenance Mode & Service Controls
    # =========================================================================

    @staticmethod
    def get_maintenance_status(session: Session) -> Dict[str, Any]:
        """Returns current maintenance mode and individual service controls."""
        setting = session.get(SystemSetting, "maintenance_mode")
        if not setting:
            return {
                "is_active": False,
                "message": "FRAMORA platform is operating normally.",
                "service_controls": {
                    "ai_processing": True,
                    "media_ingestion": True,
                    "rendering": True,
                    "export_processing": True
                },
                "activated_at": None,
                "activated_by": None
            }

        val = setting.value_json or {}
        return {
            "is_active": bool(val.get("is_active", False)),
            "message": val.get("message", "FRAMORA platform is temporarily undergoing scheduled maintenance."),
            "service_controls": val.get("service_controls", {
                "ai_processing": True,
                "media_ingestion": True,
                "rendering": True,
                "export_processing": True
            }),
            "activated_at": val.get("activated_at"),
            "activated_by": setting.updated_by
        }

    @staticmethod
    def set_maintenance_mode(
        session: Session,
        actor_user: User,
        is_active: bool,
        message: Optional[str] = None,
        service_controls: Optional[dict] = None,
        ip_address: str = "127.0.0.1"
    ) -> Tuple[bool, str]:
        """Configures platform-wide maintenance mode or toggles individual services."""
        setting = session.get(SystemSetting, "maintenance_mode")
        prev = setting.value_json if setting else None

        current_val = setting.value_json if setting else {}
        new_val = {
            "is_active": is_active,
            "message": message or current_val.get("message", "FRAMORA platform is undergoing maintenance. Ordinary access is temporarily paused."),
            "service_controls": service_controls or current_val.get("service_controls", {
                "ai_processing": True,
                "media_ingestion": True,
                "rendering": True,
                "export_processing": True
            }),
            "activated_at": datetime.now(timezone.utc).isoformat() if is_active else None
        }

        if not setting:
            setting = SystemSetting(key="maintenance_mode", value_json=new_val, updated_by=actor_user.email)
            session.add(setting)
        else:
            setting.value_json = new_val
            setting.updated_at = datetime.now(timezone.utc)
            setting.updated_by = actor_user.email

        audit = AdminAuditLog(
            actor_id=actor_user.id,
            actor_email=actor_user.email,
            action="maintenance.toggle",
            target_resource="system",
            target_id="maintenance_mode",
            previous_value_json=prev,
            new_value_json=new_val,
            reason=f"Maintenance mode set to {is_active}",
            ip_address=ip_address,
            status="success"
        )
        session.add(audit)
        session.commit()
        return True, f"Maintenance mode set to {'ACTIVE' if is_active else 'INACTIVE'}."

    @staticmethod
    def is_service_allowed(session: Session, service_name: str) -> bool:
        """Checks if a specific subsystem is operational."""
        status = AdminService.get_maintenance_status(session)
        if status["is_active"]:
            return False
        controls = status.get("service_controls", {})
        return bool(controls.get(service_name, True))

    # =========================================================================
    # 8. System Health Monitoring
    # =========================================================================

    @staticmethod
    def check_system_health(session: Session) -> Dict[str, Any]:
        """
        Runs live, non-fabricated checks across database, Redis, workers, storage, and queues.
        Returns authentic states: 'healthy', 'degraded', 'unavailable', 'unknown'.
        """
        now_iso = datetime.now(timezone.utc).isoformat()

        # 1. Database check
        db_status = "healthy"
        db_latency_ms = 0.0
        try:
            t0 = datetime.now(timezone.utc)
            session.execute(select(func.count(User.id)))
            db_latency_ms = round((datetime.now(timezone.utc) - t0).total_seconds() * 1000, 2)
        except Exception:
            db_status = "unavailable"

        # 2. Redis & Celery check
        from worker.celery_app import is_redis_available, REDIS_URL
        redis_live = is_redis_available(REDIS_URL, timeout=0.5)
        redis_status = "healthy" if redis_live else ("unknown" if not settings.is_production else "unavailable")

        # 3. Storage volume writeability
        storage_status = "healthy"
        upload_dir = Path(__file__).resolve().parent.parent / "uploads"
        free_gb = 0.0
        try:
            total_b, used_b, free_b = shutil.disk_usage(upload_dir)
            free_gb = round(free_b / (1024 ** 3), 1)
            canary = upload_dir / f".canary_{os.getpid()}"
            canary.write_text("ok")
            canary.unlink()
        except Exception:
            storage_status = "degraded"

        # 4. Queue depths & failed jobs
        active_renders = session.scalar(
            select(func.count(RenderJob.id)).where(RenderJob.status.in_(["queued", "running"]))
        ) or 0
        failed_renders_24h = session.scalar(
            select(func.count(RenderJob.id)).where(
                and_(
                    RenderJob.status == "failed",
                    RenderJob.created_at >= datetime.now(timezone.utc) - timedelta(hours=24)
                )
            )
        ) or 0

        # Overall calculation
        overall = "healthy"
        if db_status != "healthy":
            overall = "unavailable"
        elif redis_status == "unavailable" or storage_status != "healthy" or failed_renders_24h > 10:
            overall = "degraded"

        return {
            "overall_status": overall,
            "checked_at": now_iso,
            "components": {
                "database": {
                    "status": db_status,
                    "latency_ms": db_latency_ms,
                    "engine": "PostgreSQL" if "postgresql" in settings.DATABASE_URL else "SQLite"
                },
                "redis": {
                    "status": redis_status,
                    "url_host": REDIS_URL.split("@")[-1] if "@" in REDIS_URL else REDIS_URL
                },
                "storage": {
                    "status": storage_status,
                    "free_space_gb": free_gb,
                    "writeable": storage_status == "healthy"
                },
                "queues": {
                    "active_renders": active_renders,
                    "failed_renders_24h": failed_renders_24h,
                    "status": "healthy" if failed_renders_24h < 5 else "degraded"
                }
            }
        }

    # =========================================================================
    # 9. Admin Audit Logs
    # =========================================================================

    @staticmethod
    def query_audit_logs(
        session: Session,
        action: Optional[str] = None,
        actor_email: Optional[str] = None,
        target_resource: Optional[str] = None,
        start_date: Optional[datetime] = None,
        end_date: Optional[datetime] = None,
        page: int = 1,
        limit: int = 50
    ) -> Dict[str, Any]:
        """Queries immutable administrative audit records."""
        query = select(AdminAuditLog)

        if action:
            query = query.where(AdminAuditLog.action == action)
        if actor_email:
            query = query.where(func.lower(AdminAuditLog.actor_email) == actor_email.lower())
        if target_resource:
            query = query.where(AdminAuditLog.target_resource == target_resource)
        if start_date:
            query = query.where(AdminAuditLog.created_at >= start_date)
        if end_date:
            query = query.where(AdminAuditLog.created_at <= end_date)

        total = session.scalar(select(func.count()).select_from(query.subquery())) or 0
        offset = (page - 1) * limit

        logs = session.execute(
            query.order_by(AdminAuditLog.created_at.desc()).offset(offset).limit(limit)
        ).scalars().all()

        items = [
            {
                "id": l.id,
                "actor_id": l.actor_id,
                "actor_email": l.actor_email,
                "action": l.action,
                "target_resource": l.target_resource,
                "target_id": l.target_id,
                "previous_value": l.previous_value_json,
                "new_value": l.new_value_json,
                "reason": l.reason,
                "ip_address": l.ip_address,
                "status": l.status,
                "created_at": l.created_at.isoformat()
            }
            for l in logs
        ]

        return {
            "logs": items,
            "total": total,
            "page": page,
            "limit": limit,
            "pages": (total + limit - 1) // limit if limit > 0 else 1
        }


admin_service = AdminService()
