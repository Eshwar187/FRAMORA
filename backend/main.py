import os
import time
import uuid
import asyncio
import logging
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List, Optional
from sqlalchemy import select, and_, desc, or_, asc, func
from sqlalchemy.orm import Session

logger = logging.getLogger("framora")
from fastapi import FastAPI, File, UploadFile, Form, HTTPException, BackgroundTasks, status, WebSocket, WebSocketDisconnect, Request, Depends, Header, Query
from fastapi.middleware.cors import CORSMiddleware
import re
from fastapi.responses import Response, StreamingResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

try:
    from capabilities import get_system_capabilities, SystemCapabilities
except ImportError:
    from .capabilities import get_system_capabilities, SystemCapabilities

try:
    from db.init_db import init_database
    from db.session import get_session, transactional_session
    from db.models import User, Project, ProjectVersion, MediaAsset, MediaRepresentation, MediaProcessingJob, RenderJob, utc_now
    from db.repository import (
        TimelineRepository,
        RenderJobRepository,
        MediaAssetRepository,
        MediaProcessingJobRepository
    )
    from db.schemas import (
        ProjectCreateRequest,
        ProjectUpdateRequest,
        ProjectResponse,
        SequenceSnapshot,
        OperationBatchRequest,
        OperationBatchResponse,
        RenderJobResponse,
        ProjectVersionSummary,
        TimelineSaveRequest,
        VersionRestoreResponse,
        MediaAssetCreateRequest,
        MediaAssetResponse,
        UserMediaAssetResponse,
        StorageMetricsResponse,
        ExportJobSummaryResponse,
        MediaRepresentationCreateRequest,
        TranscriptWordSchema,
        TranscriptWordsBatchRequest,
        TranscriptSearchResult,
        MediaJobResponse,
        MediaJobSubmitResponse,
        WorkerHealthResponse
    )
except ImportError:
    from .db.init_db import init_database
    from .db.session import get_session, transactional_session
    from .db.models import User, Project, ProjectVersion, MediaAsset, MediaRepresentation, MediaProcessingJob, RenderJob, utc_now
    from .db.repository import (
        TimelineRepository,
        RenderJobRepository,
        MediaAssetRepository,
        MediaProcessingJobRepository
    )
    from .db.schemas import (
        ProjectCreateRequest,
        ProjectUpdateRequest,
        ProjectResponse,
        SequenceSnapshot,
        OperationBatchRequest,
        OperationBatchResponse,
        RenderJobResponse,
        ProjectVersionSummary,
        TimelineSaveRequest,
        VersionRestoreResponse,
        MediaAssetCreateRequest,
        MediaAssetResponse,
        UserMediaAssetResponse,
        StorageMetricsResponse,
        ExportJobSummaryResponse,
        MediaRepresentationCreateRequest,
        TranscriptWordSchema,
        TranscriptWordsBatchRequest,
        TranscriptSearchResult,
        MediaJobResponse,
        MediaJobSubmitResponse,
        WorkerHealthResponse
    )

from ass_generator import generate_ass_content, write_ass_file
from subtitle_service import (
    validate_caption_segments_payload,
    generate_srt_from_segments,
    generate_vtt_from_segments,
    generate_ass_from_segments,
    validate_subtitle_content,
    validate_rendered_video_ffprobe,
)
from workflows.caption_engine import caption_engine
from highlight_detector import generate_candidate_clips_from_segments
from transcription import transcribe_video, load_colab_pipeline_transcript, TranscriptionUnavailableError
from render_engine import execute_ffmpeg_render, cancel_active_ffmpeg_process, validate_export_profile

try:
    from worker.celery_app import celery_app, get_worker_health
    from worker.media_tasks import process_media_asset_pipeline
    from ws_manager import ws_manager, notify_job_progress_sync
    from storage_provider import StorageManager
    from ingest_pipeline import (
        build_ingest_media_url,
        compute_file_sha256,
        create_persistent_ingest_job,
        extract_ingest_audio,
        get_persisted_audio_storage_key,
        get_persisted_storage_key,
        hydrate_ingest_job_from_db,
        probe_media_metadata,
        resolve_ingest_audio_path,
        resolve_ingest_source_path,
        sync_ingest_job_to_db,
        upsert_media_representation,
    )
except ImportError:
    from .worker.celery_app import celery_app, get_worker_health
    from .worker.media_tasks import process_media_asset_pipeline
    from .ws_manager import ws_manager, notify_job_progress_sync
    from .storage_provider import StorageManager
    from .ingest_pipeline import (
        build_ingest_media_url,
        compute_file_sha256,
        create_persistent_ingest_job,
        extract_ingest_audio,
        get_persisted_audio_storage_key,
        get_persisted_storage_key,
        hydrate_ingest_job_from_db,
        probe_media_metadata,
        resolve_ingest_audio_path,
        resolve_ingest_source_path,
        sync_ingest_job_to_db,
        upsert_media_representation,
    )

try:
    from ai import ai_router
    from ai.eval_routes import router as ai_eval_router
except ImportError:
    from .ai import ai_router
    from .ai.eval_routes import router as ai_eval_router

try:
    from intelligence import intelligence_router
except ImportError:
    from .intelligence import intelligence_router

try:
    from workflows import workflows_router
except ImportError:
    from .workflows import workflows_router

try:
    from admin import admin_router
    from admin.bootstrap import auto_bootstrap_from_env
    from admin.service import AdminService
except ImportError:
    from .admin import admin_router
    from .admin.bootstrap import auto_bootstrap_from_env
    from .admin.service import AdminService

try:
    from auth import (
        auth_router,
        get_current_user,
        get_optional_current_user,
        verify_project_ownership,
        authenticate_websocket_user,
        AuthService
    )
    from storage_security import (
        sanitize_filename,
        safe_resolve_path,
        validate_file_metadata,
        validate_container_magic_bytes,
        cleanup_orphaned_files
    )
    from config import settings
    from logging_config import setup_logging
    from ws_manager import ws_manager, notify_job_progress_sync, redis_pubsub_listener_task
    from worker.celery_app import is_redis_available
except ImportError:
    from .auth import (
        auth_router,
        get_current_user,
        get_optional_current_user,
        verify_project_ownership,
        authenticate_websocket_user,
        AuthService
    )
    from .storage_security import (
        sanitize_filename,
        safe_resolve_path,
        validate_file_metadata,
        validate_container_magic_bytes,
        cleanup_orphaned_files
    )
    from .config import settings
    from .logging_config import setup_logging
    from .ws_manager import ws_manager, notify_job_progress_sync, redis_pubsub_listener_task
    from .worker.celery_app import is_redis_available

import sqlalchemy as sa

# ---------------------------------------------------------------------------
# Configuration & Upload Limits
# ---------------------------------------------------------------------------
MAX_UPLOAD_SIZE_MB = int(os.getenv("MAX_UPLOAD_SIZE_MB", "50"))
MAX_UPLOAD_SIZE_BYTES = MAX_UPLOAD_SIZE_MB * 1024 * 1024
ALLOWED_EXTENSIONS = {".mp4", ".mov", ".webm", ".mkv", ".avi"}
ALLOWED_MIME_PREFIXES = {"video/", "application/octet-stream"}

UPLOAD_DIR = os.path.join(os.path.dirname(__file__), "uploads")
os.makedirs(UPLOAD_DIR, exist_ok=True)
RENDER_OUTPUT_DIR = os.path.join(os.path.dirname(__file__), "renders")
os.makedirs(RENDER_OUTPUT_DIR, exist_ok=True)
STORAGE_DIR = os.path.join(os.path.dirname(__file__), "storage")
os.makedirs(STORAGE_DIR, exist_ok=True)

app = FastAPI(
    title="FRAMORA Video Ingestion Engine API",
    version="1.0.0",
    description="High-velocity multimodal video ingestion, Whisper transcription, and viral hook extraction service."
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.ALLOWED_ORIGINS,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Mount Phase 2H Authentication & Identity Router
app.include_router(auth_router)

# Mount Phase 2D AI Edit Planner Router
app.include_router(ai_router)
app.include_router(ai_eval_router)

# Mount Phase 2E Media Intelligence Router
app.include_router(intelligence_router)

# Mount Phase 2F Intelligent Editing Workflows Router
app.include_router(workflows_router)

# Mount Phase 2K Owner Control Center & Platform Administration Router
app.include_router(admin_router)

# -----------------------------------------------------------------------------
# Maintenance Mode Middleware
# -----------------------------------------------------------------------------
@app.middleware("http")
async def maintenance_mode_middleware(request: Request, call_next):
    path = request.url.path
    # Exempt admin routes, static/docs, and basic health endpoints
    exempt_prefixes = [
        "/api/v2/admin",
        "/api/health",
        "/api/ready",
        "/api/auth/login",
        "/api/auth/refresh",
        "/docs",
        "/openapi.json",
        "/redoc"
    ]
    if any(path.startswith(prefix) for prefix in exempt_prefixes):
        return await call_next(request)

    # Check maintenance mode from db
    try:
        session = get_session()
        try:
            admin_svc = AdminService(session)
            m_status = admin_svc.get_maintenance_status()
            if m_status.get("is_maintenance_mode", False):
                from fastapi.responses import JSONResponse
                return JSONResponse(
                    status_code=503,
                    content={
                        "detail": m_status.get("reason") or "Platform is currently undergoing scheduled maintenance. Please try again shortly.",
                        "maintenance": True,
                        "active_since": m_status.get("active_since")
                    }
                )
        finally:
            session.close()
    except Exception:
        # Fallback to proceed if check fails to avoid total outage
        pass

    return await call_next(request)

def recover_interrupted_jobs() -> Dict[str, int]:
    """Marks in-flight DB jobs left running/queued across a server restart as failed/recoverable."""
    recovered = {"media_jobs": 0, "render_jobs": 0}
    try:
        worker_count = get_worker_health().get("active_workers", 0)
    except Exception:
        worker_count = 0
    if worker_count > 0:
        return recovered
    try:
        with transactional_session() as s:
            stale_media = s.query(MediaProcessingJob).filter(
                MediaProcessingJob.status.in_(["running", "queued", "processing"])
            ).all()
            for j in stale_media:
                j.status = "failed"
                j.error_message = "Interrupted by server restart; ready for retry."
                logs = list(j.logs_json or [])
                logs.append({
                    "timestamp": get_iso_time(),
                    "stage": j.current_stage or "failed",
                    "message": "Interrupted by server restart; ready for retry.",
                    "level": "warn",
                })
                j.logs_json = logs
                recovered["media_jobs"] += 1
            stale_renders = s.query(RenderJob).filter(
                RenderJob.status.in_(["running", "queued", "rendering"])
            ).all()
            for r in stale_renders:
                r.status = "failed"
                r.error_message = "Interrupted by server restart; ready for retry."
                recovered["render_jobs"] += 1
    except Exception as exc:
        logger.warning(f"Startup job recovery skipped: {exc}")
    return recovered


def _dispatch_v2_media_job(
    background_tasks: BackgroundTasks,
    job_id: str,
    project_id: str,
    asset_id: str,
    file_path: str,
) -> Optional[str]:
    """Dispatches to Celery when active workers exist; otherwise runs safely in-process via BackgroundTasks."""
    try:
        health = get_worker_health()
        if health.get("active_workers", 0) > 0:
            task = process_media_asset_pipeline.delay(job_id, project_id, asset_id, file_path)
            return task.id
    except Exception as exc:
        logger.warning(f"Celery inspect/dispatch fallback to in-process BackgroundTasks: {exc}")

    background_tasks.add_task(process_media_asset_pipeline.apply, args=[job_id, project_id, asset_id, file_path])
    return f"inproc-{job_id[:8]}"


@app.on_event("startup")
def startup_db_init():
    """Initializes the relational database layer, logging, security validation, and job recovery."""
    try:
        setup_logging()
    except Exception:
        pass
    try:
        settings.validate_production_configuration()
    except Exception as e:
        if settings.is_production:
            raise
        print(f"[Config] Security validation notice: {e}")
    try:
        init_database()
        session = get_session()
        try:
            auto_bootstrap_from_env(session)
        finally:
            session.close()
        recover_interrupted_jobs()
    except Exception as e:
        print(f"[Warning] Database initialization error: {e}")

@app.get("/", tags=["Health"])
def root_status():
    """Root platform status endpoint resolving the previous 404."""
    return {
        "service": "FRAMORA AI Video Creation & Editing Platform",
        "status": "online",
        "version": "2.0.0",
        "docs_url": "/docs",
        "openapi_url": "/openapi.json"
    }

@app.get("/api/health", tags=["Health"])
def health_liveness():
    """Liveness probe reporting service status, version, and environment."""
    return {
        "status": "healthy",
        "service": "FRAMORA Video Ingestion & Editing Platform",
        "version": "2.0.0",
        "environment": settings.APP_ENV
    }

@app.get("/api/ready", tags=["Health"])
def readiness_probe():
    """Readiness probe validating DB, Redis, and storage volume writeability."""
    session = get_session()
    db_ok = False
    try:
        session.execute(sa.text("SELECT 1"))
        db_ok = True
    except Exception:
        db_ok = False
    finally:
        session.close()

    redis_ok = is_redis_available(settings.REDIS_URL, timeout=1.0)

    storage_ok = False
    try:
        test_path = Path(UPLOAD_DIR) / f".canary_{uuid.uuid4().hex[:6]}"
        test_path.write_text("canary")
        test_path.unlink()
        storage_ok = True
    except Exception:
        storage_ok = False

    is_ready = db_ok and storage_ok and (redis_ok or not settings.is_production)
    result = {
        "status": "ready" if is_ready else "unready",
        "database": "connected" if db_ok else "error",
        "redis": "connected" if redis_ok else "unavailable",
        "storage": "writable" if storage_ok else "error",
        "environment": settings.APP_ENV
    }
    if not is_ready:
        raise HTTPException(status_code=status.HTTP_503_SERVICE_UNAVAILABLE, detail=result)
    return result

@app.get("/api/worker/health", response_model=WorkerHealthResponse, tags=["Worker Health"])
def worker_health():
    """Returns Celery and Redis worker connection health, concurrency, and task queue status."""
    return WorkerHealthResponse(**get_worker_health())

@app.websocket("/ws/projects/{project_id}")
async def websocket_project_progress(websocket: WebSocket, project_id: str, token: Optional[str] = None):
    """
    Project-scoped WebSocket endpoint streaming real-time progress events.
    Supports first-message JSON auth ({"type": "auth", "token": "<jwt>"}) so tokens
    are never placed in URLs/logs, while also validating project ownership.
    """
    import json

    accepted = False
    auth_token = token
    if not auth_token:
        await websocket.accept()
        accepted = True
        try:
            raw_auth = await asyncio.wait_for(websocket.receive_text(), timeout=5.0)
            payload = json.loads(raw_auth)
            if isinstance(payload, dict) and payload.get("type") == "auth":
                auth_token = str(payload.get("token") or "").strip() or None
        except Exception:
            await websocket.close(code=4001, reason="Authentication token required")
            return

    if not auth_token:
        if not accepted:
            await websocket.accept()
        await websocket.close(code=4001, reason="Authentication token required")
        return

    session = get_session()
    current_user = None
    try:
        current_user = authenticate_websocket_user(session, auth_token)
        verify_project_ownership(project_id, current_user, session)
    except HTTPException as e:
        if not accepted:
            await websocket.accept()
        await websocket.close(code=4001, reason=str(e.detail))
        return
    except Exception:
        if not accepted:
            await websocket.accept()
        await websocket.close(code=4001, reason="Unauthorized")
        return
    finally:
        session.close()

    if accepted:
        ws_manager.register_connection(project_id, websocket)
    else:
        await ws_manager.connect(project_id, websocket)
    try:
        # Reconnect state recovery: send current active job state immediately
        session = get_session()
        active_job_data = None
        try:
            active_jobs = MediaProcessingJobRepository.list_jobs(session, project_id, limit=1)
            if active_jobs and active_jobs[0].status in ("queued", "running"):
                j = active_jobs[0]
                active_job_data = {
                    "job_id": j.id,
                    "stage": j.current_stage,
                    "progress_percent": j.progress_percent,
                    "status": j.status
                }
        finally:
            session.close()

        await websocket.send_json({
            "type": "connection_established",
            "project_id": project_id,
            "status": "connected",
            "authenticated": current_user is not None,
            "user_id": current_user.id if current_user else None,
            "active_job": active_job_data
        })
        while True:
            msg = await websocket.receive_text()
            if msg == "ping":
                await websocket.send_text("pong")
    except WebSocketDisconnect:
        await ws_manager.disconnect(project_id, websocket)
    except Exception:
        await ws_manager.disconnect(project_id, websocket)

# ---------------------------------------------------------------------------
# Typed Data Models
# ---------------------------------------------------------------------------
class WordToken(BaseModel):
    word: str
    start: float
    end: float
    emphasis: bool = False

class CaptionSegmentModel(BaseModel):
    id: str
    start: float
    end: float
    text: str
    speaker: str = "Speaker 1"
    words: List[WordToken] = Field(default_factory=list)

class HighlightModel(BaseModel):
    id: str
    title: str
    start: float
    end: float
    viralScore: float
    hookText: str
    retentionReason: str

class CandidateClipModel(BaseModel):
    id: str
    title: str
    start: float
    end: float
    originalStart: float
    originalEnd: float
    duration: float
    viralScore: Optional[float] = None
    rankingMethod: str = "acoustic_velocity_heuristic"
    rankingRationale: str
    transcriptExcerpt: str
    originalTranscript: str
    hookText: str
    thumbnailUrl: Optional[str] = None
    isSelected: bool = True
    isAdjusted: bool = False
    overlapWithIds: List[str] = Field(default_factory=list)

class CandidatesResponse(BaseModel):
    job_id: str
    source_duration: float
    candidates: List[CandidateClipModel]
    total_found: int
    overlap_count: int

class CaptionStyleModel(BaseModel):
    fontFamily: str = "'Barlow Condensed', sans-serif"
    fontSize: int = 38
    fontWeight: int = 800
    letterSpacing: str = "0.02em"
    textTransform: str = "uppercase"
    color: str = "#FFFFFF"
    highlightColor: str = "#D4FF00"
    positionY: int = 78
    textAlign: str = "center"
    maxWordsPerGroup: int = 3
    animationPreset: str = "word-highlight"
    strokeWidth: int = 2
    strokeColor: str = "#000000"
    textShadow: bool = True
    shadowBlur: int = 12
    shadowDistance: int = 2
    shadowColor: str = "#000000"
    shadowOpacity: float = 0.85
    safeAreaGuides: bool = False

class RenderExportRequest(BaseModel):
    clip_id: str
    source_job_id: Optional[str] = None
    project_id: Optional[str] = None
    user_id: Optional[str] = None
    clip_title: Optional[str] = "FRAMORA_SHORT_MASTER"
    aspect_ratio: str = "9:16"  # '9:16' | '16:9' | 'source'
    resolution: str = "1080x1920"
    fps: int = 60
    bitrate: str = "auto"
    format: str = "mp4"
    burn_captions: bool = True
    preserve_original_audio: bool = True
    start_time: Optional[float] = 0.0
    end_time: Optional[float] = 18.5
    duration: Optional[float] = 18.5
    captionStyle: Optional[CaptionStyleModel] = None
    captionSegments: Optional[List[Dict[str, Any]]] = None
    timeline: Optional[List[Dict[str, Any]]] = None
    clips: Optional[List[Dict[str, Any]]] = None

class RenderJobStatusResponse(BaseModel):
    job_id: str
    clip_id: str
    project_id: Optional[str] = None
    user_id: Optional[str] = None
    title: str
    status: str  # 'queued' | 'processing' | 'completed' | 'failed' | 'cancelled'
    progress: int
    current_stage: str
    aspect_ratio: str
    resolution: str
    fps: int
    format: str
    burn_captions: bool
    caption_preset: Optional[str] = None
    duration: float
    estimated_size_bytes: int
    actual_size_bytes: Optional[int] = None
    actual_size_formatted: Optional[str] = None
    thumbnail_url: Optional[str] = None
    download_url: Optional[str] = None
    error_message: Optional[str] = None
    created_at: float
    completed_at: Optional[float] = None
    logs: List[LogEntry] = Field(default_factory=list)

class RenderBatchZipRequest(BaseModel):
    job_ids: List[str]

class VideoClipResult(BaseModel):
    id: str
    name: str
    url: str
    duration: float
    width: int
    height: int
    fps: int
    fileSize: str
    isSample: bool = False
    waveform: List[int] = Field(default_factory=list)
    waveformState: str = "ready"
    captions: List[CaptionSegmentModel] = Field(default_factory=list)
    highlights: List[HighlightModel] = Field(default_factory=list)

class LogEntry(BaseModel):
    timestamp: str
    stage: str
    message: str
    level: str = "info"

class JobStatusResponse(BaseModel):
    job_id: str
    file_name: str
    file_size_bytes: int
    status: str  # 'processing' | 'ready' | 'failed' | 'cancelled'
    current_stage: str  # 'uploading' | 'extracting_audio' | 'transcribing' | 'detecting_highlights' | 'preparing_previews' | 'ready'
    stage_index: int
    total_stages: int = 6
    progress_percent: int
    error: Optional[str] = None
    created_at: float
    elapsed_seconds: float
    logs: List[LogEntry] = Field(default_factory=list)
    result: Optional[VideoClipResult] = None

# In-memory Job State Cache
jobs_db: Dict[str, dict] = {}
renders_db: Dict[str, dict] = {}

def get_iso_time() -> str:
    return time.strftime("%H:%M:%S")

# ---------------------------------------------------------------------------
# Background Processing Worker
# ---------------------------------------------------------------------------
_INGEST_PIPELINE_SEMAPHORE: Optional[asyncio.Semaphore] = None
_ACTIVE_INGEST_JOBS: set = set()


def _get_ingest_semaphore() -> asyncio.Semaphore:
    global _INGEST_PIPELINE_SEMAPHORE
    if _INGEST_PIPELINE_SEMAPHORE is None:
        _INGEST_PIPELINE_SEMAPHORE = asyncio.Semaphore(1)
    return _INGEST_PIPELINE_SEMAPHORE


async def run_video_pipeline(job_id: str, file_path: Optional[str], file_name: str, file_size: int):
    if job_id in _ACTIVE_INGEST_JOBS:
        logger.warning(f"Duplicate ingest execution blocked for job {job_id}")
        return

    job = jobs_db.get(job_id)
    if not job:
        session = get_session()
        try:
            db_job = session.get(MediaProcessingJob, job_id)
            if db_job:
                job = hydrate_ingest_job_from_db(db_job)
                jobs_db[job_id] = job
        finally:
            session.close()
    if not job:
        return

    _ACTIVE_INGEST_JOBS.add(job_id)
    source_path: Optional[str] = None
    is_temp_source = False
    extracted_audio_path: Optional[str] = None
    is_temp_audio = False
    meta: Dict[str, Any] = dict(job.get("extracted_metadata") or {})
    waveform: List[int] = list(job.get("waveform") or ([25] * 40))

    try:
        async with _get_ingest_semaphore():
            completed_stages = set(job.get("completed_stages") or [])
            artifacts = dict(job.get("artifacts") or {})
            user_id = str(job.get("user_id") or "anonymous")

            # Stage 2: Extracting Audio & Media Analysis (real FFprobe + FFmpeg)
            if "extracting_audio" in completed_stages and isinstance(job.get("extracted_metadata"), dict):
                meta = job["extracted_metadata"]
                waveform = job.get("waveform") or [25] * 40
                job["logs"].append({
                    "timestamp": get_iso_time(),
                    "stage": "extracting_audio",
                    "message": "Reusing verified media metadata and persisted audio extraction artifacts.",
                    "level": "info",
                })
                # Resume directly from persisted extracted audio without re-downloading source video
                if meta.get("has_audio", True) and not (extracted_audio_path and os.path.exists(extracted_audio_path)):
                    restored_audio = await asyncio.to_thread(resolve_ingest_audio_path, job_id, job, UPLOAD_DIR)
                    if restored_audio:
                        extracted_audio_path, is_temp_audio = restored_audio
            else:
                source_path, is_temp_source = await asyncio.to_thread(
                    resolve_ingest_source_path, job_id, job, UPLOAD_DIR
                )
                job["current_stage"] = "extracting_audio"
                job["stage_index"] = 2
                job["progress_percent"] = 25
                job["logs"].append({
                    "timestamp": get_iso_time(),
                    "stage": "extracting_audio",
                    "message": f"Probing streams and extracting audio from '{file_name}' ({file_size // 1024} KB)...",
                    "level": "info"
                })
                sync_ingest_job_to_db(job_id, job)

                meta = await asyncio.to_thread(probe_media_metadata, source_path)
                audio_info = await asyncio.to_thread(
                    extract_ingest_audio, source_path, UPLOAD_DIR, job_id, meta["has_audio"]
                )
                extracted_audio_path = audio_info.get("audio_path")
                is_temp_audio = bool(extracted_audio_path)
                waveform = audio_info.get("waveform") or [0] * 40

                if extracted_audio_path and os.path.exists(extracted_audio_path):
                    audio_ext = audio_info.get("audio_format") or "mp3"
                    audio_key = f"derived/{user_id}/{job_id}/audio.{audio_ext}"
                    audio_mime = "audio/mpeg" if audio_ext == "mp3" else "audio/wav"
                    await asyncio.to_thread(
                        StorageManager.get_provider().put_object,
                        audio_key,
                        extracted_audio_path,
                        audio_mime,
                    )
                    audio_sha = await asyncio.to_thread(compute_file_sha256, extracted_audio_path)
                    upsert_media_representation(
                        asset_id=job_id,
                        representation_type=f"audio_{audio_ext}",
                        storage_uri=audio_key,
                        file_size_bytes=audio_info.get("audio_size_bytes", 0),
                        checksum_sha256=audio_sha,
                        codec=audio_ext,
                    )
                    job["audio_storage_key"] = audio_key
                    artifacts["audio"] = audio_key

                job["extracted_metadata"] = meta
                job["waveform"] = waveform
                completed_stages.add("extracting_audio")
                job["completed_stages"] = sorted(completed_stages)
                job["artifacts"] = artifacts
                job["logs"].append({
                    "timestamp": get_iso_time(),
                    "stage": "extracting_audio",
                    "message": (
                        f"Metadata verified: {meta['width']}x{meta['height']} @ {meta['fps']}fps "
                        f"({meta['video_codec']}, {meta['duration']}s, audio={'yes' if meta['has_audio'] else 'none'})."
                    ),
                    "level": "success" if meta["has_audio"] else "warn",
                })
                sync_ingest_job_to_db(job_id, job)

            if job.get("status") == "cancelled":
                sync_ingest_job_to_db(job_id, job)
                return

            # Stage 3: Transcribing with Whisper & Word Alignment
            if (
                "transcribing" in completed_stages
                and isinstance(job.get("transcript"), dict)
                and (job["transcript"].get("text") or job["transcript"].get("segments"))
            ):
                tx_result = job["transcript"]
                job["logs"].append({
                    "timestamp": get_iso_time(),
                    "stage": "transcribing",
                    "message": "Reusing persisted transcription segments and word timestamps.",
                    "level": "info",
                })
            else:
                job["current_stage"] = "transcribing"
                job["stage_index"] = 3
                job["progress_percent"] = 50
                job["logs"].append({
                    "timestamp": get_iso_time(),
                    "stage": "transcribing",
                    "message": "Invoking configured transcription provider with word-level alignment...",
                    "level": "info"
                })
                sync_ingest_job_to_db(job_id, job)

                if not meta.get("has_audio", True):
                    raise RuntimeError("Source video contains no audio stream; transcription cannot proceed.")

                tx_input_path = extracted_audio_path if (extracted_audio_path and os.path.exists(extracted_audio_path)) else None
                if not tx_input_path:
                    if not source_path:
                        source_path, is_temp_source = await asyncio.to_thread(
                            resolve_ingest_source_path, job_id, job, UPLOAD_DIR
                        )
                    tx_input_path = source_path

                tx_result = await asyncio.to_thread(transcribe_video, tx_input_path)
                if not tx_result or (not tx_result.get("text") and not tx_result.get("segments")):
                    raise RuntimeError("Transcription returned empty results.")

                job["transcript"] = {
                    "text": tx_result.get("text", ""),
                    "segments": tx_result.get("segments", []),
                    "all_words": tx_result.get("all_words", []),
                    "duration": tx_result.get("duration") or meta.get("duration", 0.0),
                    "engine": tx_result.get("engine", "unknown"),
                }
                completed_stages.add("transcribing")
                job["completed_stages"] = sorted(completed_stages)
                job["logs"].append({
                    "timestamp": get_iso_time(),
                    "stage": "transcribing",
                    "message": f"Transcription completed via {tx_result['engine']}: {len(tx_result['segments'])} segments, {len(tx_result['all_words'])} word tokens.",
                    "level": "success"
                })
                sync_ingest_job_to_db(job_id, job)

            if job.get("status") == "cancelled":
                sync_ingest_job_to_db(job_id, job)
                return

            # Stage 4: Detecting Highlights & Ranking Candidates
            source_duration = float(meta.get("duration") or tx_result.get("duration") or 0.0)
            if "detecting_highlights" in completed_stages and isinstance(job.get("candidates"), list):
                candidates = [
                    c if isinstance(c, CandidateClipModel) else CandidateClipModel(**c)
                    for c in job["candidates"]
                ]
            else:
                job["current_stage"] = "detecting_highlights"
                job["stage_index"] = 4
                job["progress_percent"] = 75
                job["logs"].append({
                    "timestamp": get_iso_time(),
                    "stage": "detecting_highlights",
                    "message": "Analyzing speech velocity and hook density across sliding sentence windows...",
                    "level": "info"
                })
                sync_ingest_job_to_db(job_id, job)

                candidate_dicts = generate_candidate_clips_from_segments(
                    tx_result["segments"],
                    source_duration=source_duration
                )
                candidates = [CandidateClipModel(**c) for c in candidate_dicts]
                job["candidates"] = candidates
                job["all_words"] = tx_result.get("all_words", [])
                completed_stages.add("detecting_highlights")
                job["completed_stages"] = sorted(completed_stages)
                job["logs"].append({
                    "timestamp": get_iso_time(),
                    "stage": "detecting_highlights",
                    "message": f"Ranked {len(candidates)} candidate clips from persisted transcript.",
                    "level": "info"
                })
                sync_ingest_job_to_db(job_id, job)

            if job.get("status") == "cancelled":
                sync_ingest_job_to_db(job_id, job)
                return

            # Stage 5: Preparing Previews & Subtitle Cache
            if "preparing_previews" in completed_stages and job.get("ass_storage_key"):
                job["logs"].append({
                    "timestamp": get_iso_time(),
                    "stage": "preparing_previews",
                    "message": "Reusing persisted subtitle preview artifact.",
                    "level": "info",
                })
            else:
                job["current_stage"] = "preparing_previews"
                job["stage_index"] = 5
                job["progress_percent"] = 90
                job["logs"].append({
                    "timestamp": get_iso_time(),
                    "stage": "preparing_previews",
                    "message": "Generating animated ASS subtitle cache and verifying preview artifacts...",
                    "level": "info"
                })
                sync_ingest_job_to_db(job_id, job)

                os.makedirs(RENDER_OUTPUT_DIR, exist_ok=True)
                ass_cache_path = os.path.join(RENDER_OUTPUT_DIR, f"preview_{job_id}.ass")
                await asyncio.to_thread(
                    write_ass_file,
                    ass_cache_path,
                    tx_result.get("all_words", []),
                    {"fontFamily": "Arial", "fontSize": 68, "highlightColor": "#D4FF00", "color": "#FFFFFF"}
                )
                if not os.path.exists(ass_cache_path) or os.path.getsize(ass_cache_path) == 0:
                    raise RuntimeError("Failed to generate ASS subtitle preview artifact.")

                ass_key = f"derived/{user_id}/{job_id}/preview.ass"
                await asyncio.to_thread(
                    StorageManager.get_provider().put_object,
                    ass_key,
                    ass_cache_path,
                    "text/plain",
                )
                ass_sha = await asyncio.to_thread(compute_file_sha256, ass_cache_path)
                upsert_media_representation(
                    asset_id=job_id,
                    representation_type="preview_ass",
                    storage_uri=ass_key,
                    file_size_bytes=os.path.getsize(ass_cache_path),
                    checksum_sha256=ass_sha,
                    codec="ass",
                )
                job["ass_storage_key"] = ass_key
                artifacts["preview_ass"] = ass_key
                completed_stages.add("preparing_previews")
                job["completed_stages"] = sorted(completed_stages)
                job["artifacts"] = artifacts
                sync_ingest_job_to_db(job_id, job)

            # Stage 6: Ready
            captions: List[CaptionSegmentModel] = []
            for s in tx_result.get("segments", []):
                words_tokens = [WordToken(**w) for w in s.get("words", [])]
                captions.append(CaptionSegmentModel(
                    id=s["id"],
                    start=s["start"],
                    end=s["end"],
                    text=s["text"],
                    speaker=s.get("speaker", "Speaker 1"),
                    words=words_tokens
                ))

            highlights: List[HighlightModel] = []
            for idx, cand in enumerate(candidates[:3]):
                highlights.append(HighlightModel(
                    id=f"hl-{idx+1}",
                    title=cand.title,
                    start=cand.start,
                    end=cand.end,
                    viralScore=cand.viralScore or 85.0,
                    hookText=cand.hookText,
                    retentionReason=cand.rankingRationale
                ))

            size_mb = file_size / (1024 * 1024)
            size_formatted = f"{size_mb:.1f} MB" if size_mb >= 1 else f"{file_size // 1024} KB"

            job["result"] = VideoClipResult(
                id=f"clip-{job_id[:8]}",
                name=file_name,
                url=build_ingest_media_url(job_id),
                duration=round(source_duration, 2),
                width=int(meta.get("width") or 1920),
                height=int(meta.get("height") or 1080),
                fps=int(round(meta.get("fps") or 30)),
                fileSize=size_formatted,
                isSample=False,
                waveform=tx_result.get("waveform") or waveform,
                waveformState="ready",
                captions=captions,
                highlights=highlights
            )

            job["status"] = "ready"
            job["current_stage"] = "ready"
            job["stage_index"] = 6
            job["progress_percent"] = 100
            completed_stages.add("ready")
            job["completed_stages"] = sorted(completed_stages)
            job["logs"].append({
                "timestamp": get_iso_time(),
                "stage": "ready",
                "message": "All pipeline artifacts synthesized and persisted. Video ready for studio editing.",
                "level": "success"
            })
            sync_ingest_job_to_db(job_id, job)

    except TranscriptionUnavailableError:
        size_mb = file_size / (1024 * 1024)
        size_formatted = f"{size_mb:.1f} MB" if size_mb >= 1 else f"{file_size // 1024} KB"
        job["status"] = "awaiting_transcription"
        job["current_stage"] = "awaiting_transcription"
        job["stage_index"] = 3
        job["progress_percent"] = 50
        job["error"] = None
        job["result"] = VideoClipResult(
            id=f"clip-{job_id[:8]}",
            name=file_name,
            url=build_ingest_media_url(job_id),
            duration=round(float(meta.get("duration") or 0.0), 2),
            width=int(meta.get("width") or 1920),
            height=int(meta.get("height") or 1080),
            fps=int(round(meta.get("fps") or 30)),
            fileSize=size_formatted,
            isSample=False,
            waveform=waveform,
            waveformState="ready",
            captions=[],
            highlights=[],
        )
        job["logs"].append({
            "timestamp": get_iso_time(),
            "stage": "awaiting_transcription",
            "message": "Media processed successfully. Transcription is awaiting FRAMORA's AI speech model.",
            "level": "info"
        })
        sync_ingest_job_to_db(job_id, job)
    except Exception as exc:
        job["status"] = "failed"
        job["error"] = str(exc)
        job["logs"].append({
            "timestamp": get_iso_time(),
            "stage": job.get("current_stage", "failed"),
            "message": f"Processing error: {str(exc)}",
            "level": "error"
        })
        sync_ingest_job_to_db(job_id, job)
    finally:
        _ACTIVE_INGEST_JOBS.discard(job_id)
        if is_temp_source and source_path and os.path.exists(source_path):
            try:
                os.remove(source_path)
            except OSError:
                pass
        if (is_temp_audio or True) and extracted_audio_path and os.path.exists(extracted_audio_path):
            try:
                os.remove(extracted_audio_path)
            except OSError:
                pass

# ---------------------------------------------------------------------------
# API Endpoints
# ---------------------------------------------------------------------------
@app.get("/api/health")
def health():
    return {
        "status": "healthy",
        "service": "FRAMORA Ingest Engine",
        "version": "1.0.0",
        "max_upload_size_mb": MAX_UPLOAD_SIZE_MB
    }

@app.post("/api/ingest/upload", status_code=status.HTTP_202_ACCEPTED)
async def upload_video(
    background_tasks: BackgroundTasks,
    file: UploadFile = File(...),
    project_id: Optional[str] = Form(None),
    current_user: User = Depends(get_current_user),
):
    # 1. Validate file extension
    ext = os.path.splitext(file.filename)[1].lower() if file.filename else ""
    if ext not in ALLOWED_EXTENSIONS:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Unsupported format '{ext}'. Supported formats: {', '.join(sorted(ALLOWED_EXTENSIONS))}"
        )

    # 2. Check content-type if provided
    content_type = file.content_type or ""
    if content_type and not any(content_type.startswith(p) for p in ALLOWED_MIME_PREFIXES):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Invalid MIME type '{content_type}'. Must be a video stream."
        )

    job_id = str(uuid.uuid4())
    safe_name = os.path.basename(file.filename or f"video_{job_id[:8]}.mp4")
    dest_path = os.path.join(UPLOAD_DIR, f"{job_id}_{safe_name}")

    # 3. Stream chunks to disk with size check
    total_bytes = 0
    chunk_size = 1024 * 1024  # 1MB buffer

    try:
        with open(dest_path, "wb") as buffer:
            while True:
                if hasattr(file, "file") and hasattr(file.file, "read"):
                    chunk = file.file.read(chunk_size)
                else:
                    chunk = await file.read(chunk_size)
                if not chunk:
                    break
                total_bytes += len(chunk)
                if total_bytes > MAX_UPLOAD_SIZE_BYTES:
                    buffer.close()
                    if os.path.exists(dest_path):
                        os.remove(dest_path)
                    raise HTTPException(
                        status_code=status.HTTP_413_REQUEST_ENTITY_TOO_LARGE,
                        detail=f"File exceeds maximum allowed size of {MAX_UPLOAD_SIZE_MB}MB."
                    )
                buffer.write(chunk)
    except HTTPException:
        raise
    except Exception as exc:
        if os.path.exists(dest_path):
            os.remove(dest_path)
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Failed to save upload: {str(exc)}"
        )

    if total_bytes == 0:
        if os.path.exists(dest_path):
            os.remove(dest_path)
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Uploaded file is empty (0 bytes)."
        )

    # 4. Enforce 500 MB user storage quota & persist original media to Supabase/Cloud Storage
    storage_key = StorageManager.build_original_key(str(current_user.id), job_id, safe_name)
    with transactional_session() as s:
        AuthService.check_and_update_storage_quota(s, current_user.id, total_bytes)

    try:
        StorageManager.get_provider().put_object(
            key=storage_key,
            data=dest_path,
            content_type=content_type or "video/mp4",
        )
    except Exception as exc:
        if os.path.exists(dest_path):
            os.remove(dest_path)
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Failed to persist upload to private storage: {exc}",
        )

    # 5. Persist Job, Asset & Original Representation in PostgreSQL (and warm in-memory cache)
    initial_logs = [
        {
            "timestamp": get_iso_time(),
            "stage": "uploading",
            "message": f"Source video uploaded ({total_bytes // 1024} KB) to private storage.",
            "level": "info"
        }
    ]
    file_sha256 = compute_file_sha256(dest_path)
    resolved_project_id = create_persistent_ingest_job(
        job_id=job_id,
        user_id=str(current_user.id),
        file_name=safe_name,
        file_size_bytes=total_bytes,
        file_sha256=file_sha256,
        storage_key=storage_key,
        logs=initial_logs,
        project_id=project_id,
    )

    jobs_db[job_id] = {
        "job_id": job_id,
        "project_id": resolved_project_id,
        "user_id": str(current_user.id),
        "asset_id": job_id,
        "storage_key": storage_key,
        "file_name": safe_name,
        "file_path": dest_path,
        "file_size_bytes": total_bytes,
        "status": "processing",
        "current_stage": "uploading",
        "stage_index": 1,
        "progress_percent": 16,
        "error": None,
        "retry_count": 0,
        "max_retries": 3,
        "created_at": time.time(),
        "logs": initial_logs,
        "completed_stages": ["uploading"],
        "artifacts": {"original": storage_key},
        "result": None
    }

    # 6. Dispatch background processing pipeline
    background_tasks.add_task(run_video_pipeline, job_id, dest_path, safe_name, total_bytes)

    return {
        "job_id": job_id,
        "project_id": resolved_project_id,
        "file_name": safe_name,
        "storage_key": storage_key,
        "status": "processing",
        "message": "Upload received. Ingestion pipeline dispatched."
    }

def _assert_ingest_job_owner(job_id: str, current_user: User) -> dict:
    job = jobs_db.get(job_id)
    if job:
        owner = job.get("user_id")
        if owner and owner != str(current_user.id) and not getattr(current_user, "is_superuser", False):
            raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Access denied for this ingest job.")
        return job

    session = get_session()
    try:
        db_job = session.get(MediaProcessingJob, job_id)
        if not db_job:
            raise HTTPException(status_code=404, detail="Ingest job not found.")
        if db_job.user_id and db_job.user_id != str(current_user.id) and not getattr(current_user, "is_superuser", False):
            raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Access denied for this ingest job.")
        return hydrate_ingest_job_from_db(db_job)
    finally:
        session.close()


@app.get("/api/ingest/jobs/{job_id}", response_model=JobStatusResponse)
def get_job_status(job_id: str, current_user: User = Depends(get_current_user)):
    job = _assert_ingest_job_owner(job_id, current_user)

    elapsed = time.time() - job["created_at"]
    return JobStatusResponse(
        job_id=job["job_id"],
        file_name=job["file_name"],
        file_size_bytes=job["file_size_bytes"],
        status=job["status"],
        current_stage=job["current_stage"],
        stage_index=job["stage_index"],
        total_stages=6,
        progress_percent=job["progress_percent"],
        error=job["error"],
        created_at=job["created_at"],
        elapsed_seconds=round(elapsed, 1),
        logs=[LogEntry(**l) for l in job["logs"]],
        result=job["result"]
    )

@app.post("/api/ingest/jobs/{job_id}/cancel")
def cancel_job(job_id: str, current_user: User = Depends(get_current_user)):
    job = _assert_ingest_job_owner(job_id, current_user)

    job["status"] = "cancelled"
    job["logs"].append({
        "timestamp": get_iso_time(),
        "stage": job["current_stage"],
        "message": "Ingestion job aborted by user.",
        "level": "warn"
    })
    jobs_db[job_id] = job
    sync_ingest_job_to_db(job_id, job)

    # Cleanup temp upload if present
    if job.get("file_path") and os.path.exists(job["file_path"]):
        try:
            os.remove(job["file_path"])
        except OSError:
            pass

    return {"job_id": job_id, "status": "cancelled", "message": "Job cancelled successfully."}


@app.post("/api/ingest/jobs/{job_id}/retry", status_code=status.HTTP_202_ACCEPTED)
async def retry_ingest_job(job_id: str, background_tasks: BackgroundTasks, current_user: User = Depends(get_current_user)):
    """Retries or resumes a failed, cancelled, or awaiting_transcription ingestion job."""
    job = _assert_ingest_job_owner(job_id, current_user)
    if job_id in _ACTIVE_INGEST_JOBS or job.get("status") not in ("failed", "cancelled", "awaiting_transcription"):
        raise HTTPException(status_code=409, detail=f"Job is in '{job.get('status')}' state and cannot be retried.")

    file_path = job.get("file_path")
    has_local = bool(file_path and os.path.exists(file_path))
    storage_key = job.get("storage_key") or get_persisted_storage_key(job_id)
    audio_storage_key = job.get("audio_storage_key") or get_persisted_audio_storage_key(job_id)
    if not has_local and not storage_key and not audio_storage_key:
        raise HTTPException(status_code=410, detail="Original uploaded media file is no longer available in storage; please re-upload.")

    if storage_key and not job.get("storage_key"):
        job["storage_key"] = storage_key
    if audio_storage_key and not job.get("audio_storage_key"):
        job["audio_storage_key"] = audio_storage_key

    job["status"] = "processing"
    job["error"] = None
    job["retry_count"] = int(job.get("retry_count") or 0) + 1
    job["current_stage"] = "uploading"
    job["stage_index"] = 1
    job["progress_percent"] = 16
    job["logs"].append({
        "timestamp": get_iso_time(),
        "stage": "uploading",
        "message": f"Retrying ingestion pipeline (attempt #{job['retry_count']}) from preserved source media...",
        "level": "info"
    })
    jobs_db[job_id] = job
    sync_ingest_job_to_db(job_id, job)

    background_tasks.add_task(
        run_video_pipeline,
        job_id,
        file_path if has_local else None,
        job["file_name"],
        job.get("file_size_bytes", 0)
    )
    return {"job_id": job_id, "status": "processing", "message": "Ingestion job retry dispatched."}

def stream_video_with_range(file_path: str, range_header: Optional[str] = None, file_name: Optional[str] = None):
    """Streams a video or media file supporting HTTP 206 Partial Content for byte-range seeking in browsers and downloads."""
    if not os.path.exists(file_path):
        raise HTTPException(status_code=404, detail="Media file not found.")

    file_size = os.path.getsize(file_path)
    content_type = "video/mp4"
    lower_path = file_path.lower()
    if lower_path.endswith(".webm"):
        content_type = "video/webm"
    elif lower_path.endswith(".mov"):
        content_type = "video/quicktime"
    elif lower_path.endswith(".png"):
        content_type = "image/png"
    elif lower_path.endswith(".jpg") or lower_path.endswith(".jpeg"):
        content_type = "image/jpeg"
    elif lower_path.endswith(".wav"):
        content_type = "audio/wav"
    elif lower_path.endswith(".mp3"):
        content_type = "audio/mpeg"
    elif lower_path.endswith(".json"):
        content_type = "application/json"
    elif lower_path.endswith(".zip"):
        content_type = "application/zip"

    if not range_header:
        def iter_full():
            with open(file_path, "rb") as f:
                while True:
                    chunk = f.read(1024 * 1024)
                    if not chunk:
                        break
                    yield chunk

        headers = {
            "Content-Length": str(file_size),
            "Accept-Ranges": "bytes",
            "Content-Type": content_type,
            "Cache-Control": "no-cache",
        }
        return StreamingResponse(iter_full(), status_code=200, headers=headers)

    try:
        byte_range = range_header.strip().lower().replace("bytes=", "")
        parts = byte_range.split("-")
        start = int(parts[0]) if parts[0] else 0
        end = int(parts[1]) if len(parts) > 1 and parts[1] else file_size - 1
        end = min(end, file_size - 1)
        if start > end or start >= file_size:
            raise ValueError()
    except Exception:
        raise HTTPException(
            status_code=416,
            detail="Requested range not satisfiable",
            headers={"Content-Range": f"bytes */{file_size}"}
        )

    content_length = end - start + 1

    def iter_range():
        with open(file_path, "rb") as f:
            f.seek(start)
            remaining = content_length
            while remaining > 0:
                read_size = min(1024 * 1024, remaining)
                data = f.read(read_size)
                if not data:
                    break
                remaining -= len(data)
                yield data

    headers = {
        "Content-Range": f"bytes {start}-{end}/{file_size}",
        "Accept-Ranges": "bytes",
        "Content-Length": str(content_length),
        "Content-Type": content_type,
        "Cache-Control": "no-cache",
    }
    return StreamingResponse(iter_range(), status_code=206, headers=headers)

@app.get("/api/ingest/media/{job_id}")
def get_media_stream(
    job_id: str,
    request: Request,
    kind: Optional[str] = Query(None),
    current_user: User = Depends(get_current_user)
):
    job_mem = jobs_db.get(job_id)
    if job_mem and job_mem.get("user_id") and job_mem.get("user_id") != str(current_user.id) and not getattr(current_user, "is_superuser", False):
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Access denied: You do not own this media.")

    session = get_session()
    try:
        db_job = session.get(MediaProcessingJob, job_id)
        if db_job and db_job.user_id and db_job.user_id != str(current_user.id) and not getattr(current_user, "is_superuser", False):
            raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Access denied: You do not own this media.")
        asset = session.get(MediaAsset, job_id)
        if asset and asset.user_id and asset.user_id != str(current_user.id) and not getattr(current_user, "is_superuser", False):
            raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Access denied: You do not own this media.")
    finally:
        session.close()

    range_header = request.headers.get("range")
    file_path = None
    file_name = "video.mp4"

    if kind == "audio":
        audio_key = (jobs_db.get(job_id, {}).get("audio_storage_key")) or get_persisted_audio_storage_key(job_id)
        if not audio_key:
            raise HTTPException(status_code=404, detail="Extracted audio artifact not found.")
        provider = StorageManager.get_provider()
        if hasattr(provider, "_resolve_path"):
            resolved = str(provider._resolve_path(audio_key))
            if os.path.exists(resolved):
                return stream_video_with_range(resolved, range_header, os.path.basename(audio_key))
            raise HTTPException(status_code=404, detail="Extracted audio file not found.")
        from fastapi.responses import RedirectResponse
        signed_url = provider.get_signed_url(audio_key, expires_in_seconds=900)
        return RedirectResponse(url=signed_url, status_code=307)

    # 1. Check in-memory jobs cache
    job = jobs_db.get(job_id)
    if job and job.get("file_path") and os.path.exists(job["file_path"]):
        file_path = job["file_path"]
        file_name = job.get("file_name", "video.mp4")

    # 2. Check UPLOAD_DIR on disk
    if not file_path and os.path.exists(UPLOAD_DIR):
        for fname in os.listdir(UPLOAD_DIR):
            if fname.startswith(f"{job_id}_") or fname.startswith(f"{job_id}."):
                p = os.path.join(UPLOAD_DIR, fname)
                if os.path.isfile(p):
                    file_path = p
                    file_name = fname.replace(f"{job_id}_", "")
                    break

    # 3. Check storage/uploads and storage/proxies
    if not file_path:
        for sub in ["uploads", "proxies"]:
            dir_path = os.path.join(STORAGE_DIR, sub)
            if os.path.exists(dir_path):
                for fname in os.listdir(dir_path):
                    if job_id in fname:
                        p = os.path.join(dir_path, fname)
                        if os.path.isfile(p):
                            file_path = p
                            file_name = fname
                            break

    # 4. Resolve via persisted cloud/local storage_key (survives server restarts)
    storage_key = (job.get("storage_key") if job else None) or get_persisted_storage_key(job_id)
    if storage_key:
        provider = StorageManager.get_provider()
        if hasattr(provider, "_resolve_path"):
            resolved = str(provider._resolve_path(storage_key))
            if os.path.exists(resolved):
                return stream_video_with_range(resolved, range_header, os.path.basename(storage_key))
        else:
            from fastapi.responses import RedirectResponse
            signed_url = provider.get_signed_url(storage_key, expires_in_seconds=900)
            return RedirectResponse(url=signed_url, status_code=307)

    # 5. Fallback to sample master if job_id refers to sample clip
    if not file_path and ("sample" in job_id.lower() or "karpathy" in job_id.lower()):
        root_dir = os.path.dirname(os.path.dirname(__file__))
        sample_path = os.path.join(root_dir, "static", "sample_master.mp4")
        if os.path.exists(sample_path):
            file_path = sample_path
            file_name = "sample_master.mp4"

    if not file_path or not os.path.exists(file_path):
        raise HTTPException(status_code=404, detail="Media file not found.")

    return stream_video_with_range(file_path, range_header, file_name)


# ---------------------------------------------------------------------------
# Phase 2H.2: Secure Private Media Access Routes
# ---------------------------------------------------------------------------

def extract_media_user(
    authorization: Optional[str] = None,
    token_query: Optional[str] = None,
    session: Optional[Session] = None
) -> Optional[User]:
    """
    Authenticates a media stream or download request using either the
    standard Authorization: Bearer header OR a ?token= query parameter (for HTML5 <video> / <img> tags).
    """
    token = None
    if authorization and authorization.startswith("Bearer "):
        token = authorization.split(" ")[1].strip()
    elif token_query:
        token = token_query.strip()

    if not token:
        return None

    try:
        from auth.security import decode_token
        payload = decode_token(token)
        if payload.get("type") != "access":
            return None

        jti = payload.get("jti")
        if session and AuthService.is_token_revoked(session, jti):
            return None

        user_id = payload.get("sub")
        if not user_id:
            return None

        if session:
            user = AuthService.get_user_by_id(session, user_id)
            if not user or not user.is_active:
                return None
            return user
        return None
    except Exception:
        return None


def verify_storage_file_ownership(session: Session, filename: str, user: User) -> bool:
    """
    Verifies that the requested storage file belongs to a media asset, representation,
    scene thumbnail, or processing job owned by the authenticated user.
    """
    if user.is_superuser:
        return True

    from sqlalchemy import select, or_
    from db.models import MediaRepresentation, MediaAsset, Project, MediaProcessingJob

    clean_name = os.path.basename(filename)

    # 1. Search in MediaRepresentation
    try:
        rep = session.execute(
            select(MediaRepresentation)
            .join(MediaAsset, MediaRepresentation.asset_id == MediaAsset.id)
            .where(MediaRepresentation.storage_uri.like(f"%{clean_name}%"))
        ).scalars().first()
        if rep:
            asset = session.get(MediaAsset, rep.asset_id)
            if asset:
                if asset.user_id:
                    return asset.user_id == user.id
                project = session.get(Project, asset.project_id)
                if project and project.user_id:
                    return project.user_id == user.id
            return True
    except Exception:
        pass

    # 2. Search in MediaAsset
    try:
        asset = session.execute(
            select(MediaAsset).where(
                or_(
                    MediaAsset.original_filename == clean_name,
                    MediaAsset.id.like(f"%{clean_name[:8]}%") if len(clean_name) >= 8 else False
                )
            )
        ).scalars().first()
        if asset:
            if asset.user_id:
                return asset.user_id == user.id
            project = session.get(Project, asset.project_id)
            if project and project.user_id:
                return project.user_id == user.id
            return True
    except Exception:
        pass

    # 3. Search in MediaProcessingJob
    try:
        job = session.execute(
            select(MediaProcessingJob).where(
                MediaProcessingJob.file_path.like(f"%{clean_name}%")
            )
        ).scalars().first()
        if job:
            if job.user_id:
                return job.user_id == user.id
            project = session.get(Project, job.project_id)
            if project and project.user_id:
                return project.user_id == user.id
            return True
    except Exception:
        pass

    # 4. Search in SceneSegment
    try:
        from intelligence.scene_detector import SceneSegment
        seg = session.execute(
            select(SceneSegment).where(SceneSegment.thumbnail_path.like(f"%{clean_name}%"))
        ).scalars().first()
        if seg:
            asset = session.get(MediaAsset, seg.asset_id)
            if asset:
                if asset.user_id:
                    return asset.user_id == user.id
                project = session.get(Project, asset.project_id)
                if project and project.user_id:
                    return project.user_id == user.id
            return True
    except Exception:
        pass

    # 5. Check prefix UUIDs (e.g., "{asset_id}_{filename}" or "{job_id}_{filename}")
    if "_" in clean_name:
        prefix = clean_name.split("_")[0]
        if len(prefix) == 36:
            p_asset = session.get(MediaAsset, prefix)
            if p_asset:
                if p_asset.user_id:
                    return p_asset.user_id == user.id
                project = session.get(Project, p_asset.project_id)
                if project and project.user_id:
                    return project.user_id == user.id
            p_job = session.get(MediaProcessingJob, prefix)
            if p_job:
                if p_job.user_id:
                    return p_job.user_id == user.id
                project = session.get(Project, p_job.project_id)
                if project and project.user_id:
                    return project.user_id == user.id
            project = session.get(Project, prefix)
            if project and project.user_id:
                return project.user_id == user.id

    return False


def verify_render_file_ownership(session: Session, filename: str, user: User) -> bool:
    """
    Verifies that the requested render output belongs to a RenderJob
    owned by the authenticated user or in a project owned by the user.
    """
    if user.is_superuser:
        return True

    from sqlalchemy import select
    from db.models import RenderJob, Project

    clean_name = os.path.basename(filename)

    # 1. Search in RenderJob output_uri
    try:
        render_job = session.execute(
            select(RenderJob).where(RenderJob.output_uri.like(f"%{clean_name}%"))
        ).scalars().first()
        if render_job:
            if render_job.user_id:
                return render_job.user_id == user.id
            project = session.get(Project, render_job.project_id)
            if project and project.user_id:
                return project.user_id == user.id
            return True
    except Exception:
        pass

    # 2. Check export naming convention: export_{project_id[:8]}_{version_id[:8]}_...
    if clean_name.startswith("export_"):
        parts = clean_name.split("_")
        if len(parts) >= 2:
            proj_prefix = parts[1]
            try:
                project = session.execute(
                    select(Project).where(Project.id.like(f"{proj_prefix}%"))
                ).scalars().first()
                if project and project.user_id:
                    return project.user_id == user.id
            except Exception:
                pass

    return False


@app.get("/storage/{file_path:path}", tags=["Secure Media Storage"])
def get_secure_storage_file(
    file_path: str,
    request: Request,
    token: Optional[str] = Query(None),
    authorization: Optional[str] = Header(None),
    session: Session = Depends(get_session)
):
    """
    Serves private project media assets with authentication, ownership verification,
    path traversal prevention, and HTTP 206 Partial Content byte-range streaming.
    """
    # 1. Authenticate caller (Header or Query token for video players)
    current_user = extract_media_user(authorization=authorization, token_query=token, session=session)
    if not current_user:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Authentication required to access private project media.",
            headers={"WWW-Authenticate": "Bearer"}
        )

    # 2. Prevent path traversal
    base_dir = Path(STORAGE_DIR).resolve()
    try:
        clean_rel = file_path.lstrip("/\\")
        target_path = (base_dir / clean_rel).resolve()
        target_path.relative_to(base_dir)
    except Exception:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Path traversal detected.")

    if not target_path.is_file():
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Storage asset not found.")

    # 3. Verify resource ownership
    if not verify_storage_file_ownership(session=session, filename=target_path.name, user=current_user):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Access denied: You do not have permission to access this media asset."
        )

    # 4. Stream with byte-range support
    range_header = request.headers.get("range")
    return stream_video_with_range(str(target_path), range_header=range_header, file_name=target_path.name)


@app.get("/renders/{file_path:path}", tags=["Secure Renders"])
def get_secure_render_file(
    file_path: str,
    request: Request,
    token: Optional[str] = Query(None),
    authorization: Optional[str] = Header(None),
    session: Session = Depends(get_session)
):
    """
    Serves private rendered video exports with authentication, ownership verification,
    path traversal prevention, and HTTP 206 Partial Content byte-range streaming.
    """
    # 1. Authenticate caller
    current_user = extract_media_user(authorization=authorization, token_query=token, session=session)
    if not current_user:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Authentication required to access private render exports.",
            headers={"WWW-Authenticate": "Bearer"}
        )

    # 2. Prevent path traversal
    base_dir = Path(RENDER_OUTPUT_DIR).resolve()
    target_path = None
    try:
        clean_rel = file_path.lstrip("/\\")
        cand_path = (base_dir / clean_rel).resolve()
        cand_path.relative_to(base_dir)
        if cand_path.is_file():
            target_path = cand_path
    except Exception:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Path traversal detected.")

    # Fallback to storage/renders if not in renders/
    if not target_path:
        storage_renders = (Path(STORAGE_DIR).resolve() / "renders" / clean_rel).resolve()
        try:
            storage_renders.relative_to(Path(STORAGE_DIR).resolve())
            if storage_renders.is_file():
                target_path = storage_renders
        except Exception:
            pass

    if not target_path or not target_path.is_file():
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Render export not found.")

    # 3. Verify resource ownership
    if not verify_render_file_ownership(session=session, filename=target_path.name, user=current_user):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Access denied: You do not have permission to access this render export."
        )

    # 4. Stream with byte-range support
    range_header = request.headers.get("range")
    return stream_video_with_range(str(target_path), range_header=range_header, file_name=target_path.name)

@app.get("/api/highlights/candidates/{job_id}", response_model=CandidatesResponse)
def get_candidates_for_job(job_id: str):
    job = jobs_db.get(job_id)
    if job and job.get("candidates"):
        candidates = job["candidates"]
        duration = job["result"].duration if job.get("result") else 20.0
        return CandidatesResponse(
            job_id=job_id,
            source_duration=duration,
            candidates=candidates,
            total_found=len(candidates),
            overlap_count=count_overlaps(candidates)
        )

    # If job has no candidates yet or job_id not found, compute from Colab pipeline transcript
    colab_data = load_colab_pipeline_transcript()
    segments = colab_data.get("segments", [])
    duration = segments[-1]["end"] if segments else 20.0
    cand_dicts = generate_candidate_clips_from_segments(segments, duration)
    candidates = [CandidateClipModel(**c) for c in cand_dicts]

    return CandidatesResponse(
        job_id=job_id,
        source_duration=duration,
        candidates=candidates,
        total_found=len(candidates),
        overlap_count=count_overlaps(candidates)
    )

@app.get("/api/highlights/candidates", response_model=CandidatesResponse)
def get_default_candidates():
    # Return genuine candidate clips derived from the Colab video-processing pipeline
    colab_data = load_colab_pipeline_transcript()
    segments = colab_data.get("segments", [])
    duration = segments[-1]["end"] if segments else 20.0
    cand_dicts = generate_candidate_clips_from_segments(segments, duration)
    candidates = [CandidateClipModel(**c) for c in cand_dicts]

    return CandidatesResponse(
        job_id="colab-pipeline-session",
        source_duration=duration,
        candidates=candidates,
        total_found=len(candidates),
        overlap_count=count_overlaps(candidates)
    )

def count_overlaps(candidates: List[CandidateClipModel]) -> int:
    overlap_set = set()
    for i, a in enumerate(candidates):
        for j, b in enumerate(candidates):
            if i != j:
                overlap = max(0.0, min(a.end, b.end) - max(a.start, b.start))
                if overlap >= 2.0:
                    overlap_set.add(a.id)
                    overlap_set.add(b.id)
    return len(overlap_set)

def generate_sample_candidates(source_duration: float) -> List[CandidateClipModel]:
    raw_clips = [
        {
            "id": "cand-1",
            "title": "The Computational Crystals Hook",
            "start": 8.5,
            "end": 18.5,
            "score": 98.4,
            "method": "acoustic_velocity_heuristic",
            "rationale": "Speech energy peak (+14dB) coupled with novel conceptual metaphor 'computational crystals' in opening 3 seconds.",
            "hook": "We are growing computational crystals.",
            "transcript": "We are growing computational crystals. Through billions of parameter gradient updates."
        },
        {
            "id": "cand-2",
            "title": "The Fall of Classical Code",
            "start": 0.2,
            "end": 8.2,
            "score": 94.1,
            "method": "acoustic_velocity_heuristic",
            "rationale": "High-velocity contrarian statement (220 WPM) establishing immediate cognitive dissonance.",
            "hook": "We are not programming them classically.",
            "transcript": "The fascinating thing about large models is that we are NOT programming them classically."
        },
        {
            "id": "cand-3",
            "title": "Gradient Updates Over Centuries",
            "start": 12.0,
            "end": 19.5,
            "score": 89.2,
            "method": "acoustic_velocity_heuristic",
            "rationale": "Phonetic cadence acceleration at climax of the technical premise.",
            "hook": "Through billions of parameter gradient updates.",
            "transcript": "computational crystals. Through billions of parameter gradient updates."
        },
        {
            "id": "cand-4",
            "title": "Programming Paradigm Shift (Extended)",
            "start": 2.0,
            "end": 14.0,
            "score": 86.5,
            "method": "acoustic_velocity_heuristic",
            "rationale": "Broader contextual arc comparing hand-written logic against neural weight discovery.",
            "hook": "Large models are not programmed classically.",
            "transcript": "large models is that we are NOT programming them classically. We are growing computational crystals."
        },
        {
            "id": "cand-5",
            "title": "Computational Crystal Synthesis (Raw Snippet)",
            "start": 8.9,
            "end": 13.6,
            "score": 78.0,
            "method": "acoustic_velocity_heuristic",
            "rationale": "Ultra-dense 4.7-second soundbite ideal for rapid retention loops.",
            "hook": "Growing computational crystals.",
            "transcript": "We are growing computational crystals."
        },
        {
            "id": "cand-6",
            "title": "The Scale of Billions of Updates",
            "start": 14.0,
            "end": 18.5,
            "score": 72.0,
            "method": "acoustic_velocity_heuristic",
            "rationale": "Direct punchy concluding remark on neural scale.",
            "hook": "Billions of parameter gradient updates.",
            "transcript": "Through billions of parameter gradient updates."
        }
    ]

    candidates = []
    for c in raw_clips:
        s = max(0.0, min(source_duration, c["start"]))
        e = max(s + 1.0, min(source_duration, c["end"]))
        dur = round(e - s, 2)
        candidates.append(CandidateClipModel(
            id=c["id"],
            title=c["title"],
            start=s,
            end=e,
            originalStart=s,
            originalEnd=e,
            duration=dur,
            viralScore=c["score"],
            rankingMethod=c["method"],
            rankingRationale=c["rationale"],
            transcriptExcerpt=c["transcript"],
            originalTranscript=c["transcript"],
            hookText=c["hook"],
            thumbnailUrl=None,
            isSelected=True,
            isAdjusted=False,
            overlapWithIds=[]
        ))

    # Detect overlaps (>= 2.0s)
    for i, a in enumerate(candidates):
        for j, b in enumerate(candidates):
            if i != j:
                overlap = max(0.0, min(a.end, b.end) - max(a.start, b.start))
                if overlap >= 2.0:
                    a.overlapWithIds.append(b.id)

    return candidates

import shutil
import tempfile
import threading
import zipfile

_ACTIVE_RENDER_LOCK = threading.Lock()


def _sync_render_job_to_db(render_id: str, **fields) -> None:
    """Persists render job state updates to PostgreSQL RenderJob safely."""
    try:
        with transactional_session() as s:
            db_job = s.get(RenderJob, render_id)
            if not db_job:
                return
            for k, v in fields.items():
                if hasattr(db_job, k):
                    setattr(db_job, k, v)
    except Exception as exc:
        logger.warning(f"RenderJob DB sync skipped for {render_id}: {exc}")


def _render_dict_from_db(db_job: RenderJob) -> dict:
    """Reconstructs a RenderJobStatusResponse-compatible dictionary from PostgreSQL."""
    cfg = db_job.render_config or {}
    size_bytes = db_job.actual_size_bytes
    size_fmt = None
    if size_bytes is not None:
        size_mb = size_bytes / (1024 * 1024)
        size_fmt = f"{size_mb:.1f} MB" if size_mb >= 1.0 else f"{size_bytes // 1024} KB"
    return {
        "job_id": db_job.id,
        "clip_id": cfg.get("clip_id", ""),
        "project_id": db_job.project_id,
        "user_id": db_job.user_id,
        "title": cfg.get("clip_title", "FRAMORA_EXPORT"),
        "status": db_job.status,
        "progress": db_job.progress_percent,
        "current_stage": db_job.current_stage,
        "aspect_ratio": cfg.get("aspect_ratio", "9:16"),
        "resolution": cfg.get("resolution", "1080x1920"),
        "fps": cfg.get("fps", 30),
        "format": cfg.get("format", "mp4"),
        "burn_captions": cfg.get("burn_captions", False),
        "caption_preset": "word-highlight",
        "duration": cfg.get("duration", 0.0),
        "estimated_size_bytes": 0,
        "actual_size_bytes": size_bytes,
        "actual_size_formatted": size_fmt,
        "thumbnail_url": None,
        "download_url": f"/api/render/download/{db_job.id}" if db_job.status == "completed" else None,
        "storage_key": db_job.output_uri,
        "error_message": db_job.error_message,
        "retry_count": db_job.retry_count,
        "created_at": db_job.created_at.timestamp() if db_job.created_at else time.time(),
        "completed_at": db_job.completed_at.timestamp() if db_job.completed_at else None,
        "file_path": None,
        "render_config": cfg,
        "logs": [],
    }


# Background Render Worker
async def run_render_pipeline(render_id: str, req_data: dict):
    render = renders_db.get(render_id)
    if not render:
        session = get_session()
        try:
            db_job = session.get(RenderJob, render_id)
            if db_job:
                render = _render_dict_from_db(db_job)
                renders_db[render_id] = render
                if not req_data:
                    req_data = db_job.render_config or {}
        finally:
            session.close()
    if not render:
        return

    acquired = _ACTIVE_RENDER_LOCK.acquire(blocking=False)
    if not acquired:
        err_msg = "Another heavy render is currently running on this server instance; please retry shortly."
        render["status"] = "failed"
        render["current_stage"] = "failed"
        render["error_message"] = err_msg
        _sync_render_job_to_db(render_id, status="failed", current_stage="failed", error_message=err_msg)
        return

    temp_source_file = None
    ass_path = None
    out_path = None
    try:
        render["status"] = "processing"
        render["progress"] = 10
        render["current_stage"] = "analyzing_stream"
        render["logs"].append({
            "timestamp": get_iso_time(),
            "stage": "analyzing_stream",
            "message": f"Analyzing source stream geometry and audio channels for '{render['title']}'...",
            "level": "info"
        })
        _sync_render_job_to_db(render_id, status="running", progress_percent=10, current_stage="analyzing_stream", started_at=utc_now())

        # Locate source video strictly for this owner/source_job_id (no cross-user fallback)
        owner_id = str(render.get("user_id") or "")
        source_job_id = req_data.get("source_job_id")
        source_path = None
        all_words = []

        if source_job_id and source_job_id in jobs_db:
            j = jobs_db[source_job_id]
            if not j.get("user_id") or str(j.get("user_id")) == owner_id:
                if j.get("file_path") and os.path.exists(j["file_path"]):
                    source_path = j["file_path"]
                all_words = j.get("all_words") or []

        if not source_path:
            src_key = req_data.get("source_storage_key")
            if not src_key and source_job_id and source_job_id in jobs_db:
                src_key = jobs_db[source_job_id].get("storage_key")
            if src_key:
                provider = StorageManager.get_provider()
                if provider.object_exists(src_key):
                    fd, temp_source_file = tempfile.mkstemp(prefix=f"framora_src_{render_id}_", suffix=".mp4")
                    os.close(fd)
                    with open(temp_source_file, "wb") as tf:
                        tf.write(provider.get_object(src_key))
                    source_path = temp_source_file

        start_time = float(req_data.get("start_time", 0.0))
        end_time = float(req_data.get("end_time", start_time + render.get("duration", 18.5)))
        if end_time <= start_time:
            end_time = start_time + 18.5

        if render.get("status") == "cancelled":
            return

        # Stage 2: Framing crop
        render["progress"] = 35
        render["current_stage"] = "framing_crop"
        render["logs"].append({
            "timestamp": get_iso_time(),
            "stage": "framing_crop",
            "message": f"Building {render['aspect_ratio']} canvas and {render['resolution']} spatial matrix...",
            "level": "info"
        })
        _sync_render_job_to_db(render_id, progress_percent=35, current_stage="framing_crop")

        # Stage 3: Rasterizing Captions / Building ASS (from real edited segments or real word tokens — never fabricated)
        if req_data.get("burn_captions", render.get("burn_captions", True)):
            render["progress"] = 60
            render["current_stage"] = "rasterizing_captions"
            render["logs"].append({
                "timestamp": get_iso_time(),
                "stage": "rasterizing_captions",
                "message": "Generating ASS subtitle script from project captions...",
                "level": "info"
            })
            _sync_render_job_to_db(render_id, progress_percent=60, current_stage="rasterizing_captions")

            caption_segments = req_data.get("captionSegments") or []
            caption_style_cfg = req_data.get("captionStyle") or {}

            if not caption_segments and render.get("project_id"):
                try:
                    s_cap = get_session()
                    try:
                        latest_pv = s_cap.execute(
                            select(ProjectVersion)
                            .where(ProjectVersion.project_id == render["project_id"])
                            .order_by(desc(ProjectVersion.version_number))
                        ).scalars().first()
                        if latest_pv and isinstance(latest_pv.snapshot_json, dict):
                            caption_segments = latest_pv.snapshot_json.get("captionSegments") or []
                            if not caption_style_cfg:
                                caption_style_cfg = latest_pv.snapshot_json.get("captionStyle") or {}
                    finally:
                        s_cap.close()
                except Exception as cap_err:
                    logger.warning(f"Could not read project captions for render {render_id}: {cap_err}")

            res_parts = str(render.get("resolution", "1080x1920")).lower().split("x")
            play_res_x = int(res_parts[0]) if len(res_parts) == 2 and res_parts[0].isdigit() else 1080
            play_res_y = int(res_parts[1]) if len(res_parts) == 2 and res_parts[1].isdigit() else 1920

            if caption_segments:
                clipped_segments = []
                for seg in caption_segments:
                    s_st = float(seg.get("start", 0.0))
                    s_en = float(seg.get("end", 0.0))
                    if s_en > start_time and s_st < end_time:
                        rel_words = []
                        for w in seg.get("words") or []:
                            w_st = float(w.get("start", s_st))
                            w_en = float(w.get("end", w_st + 0.1))
                            rel_words.append({
                                "word": w.get("word", ""),
                                "start": max(0.0, w_st - start_time),
                                "end": max(0.05, w_en - start_time),
                            })
                        clipped_segments.append({
                            "id": seg.get("id", "cap"),
                            "text": seg.get("text", ""),
                            "start": max(0.0, s_st - start_time),
                            "end": max(0.1, min(end_time - start_time, s_en - start_time)),
                            "words": rel_words,
                        })
                if clipped_segments:
                    ass_filename = f"{render_id}_captions.ass"
                    ass_path = os.path.join(RENDER_OUTPUT_DIR, ass_filename)
                    ass_content = generate_ass_from_segments(
                        clipped_segments,
                        style_config=caption_style_cfg,
                        play_res_x=play_res_x,
                        play_res_y=play_res_y,
                    )
                    os.makedirs(os.path.dirname(os.path.abspath(ass_path)), exist_ok=True)
                    with open(ass_path, "w", encoding="utf-8") as af:
                        af.write(ass_content)
                    render["logs"].append({
                        "timestamp": get_iso_time(),
                        "stage": "rasterizing_captions",
                        "message": f"Compiled {len(clipped_segments)} caption segments into '{ass_filename}'.",
                        "level": "success"
                    })
            elif all_words:
                clip_words = []
                for w in all_words:
                    w_start = float(w.get("start", 0.0))
                    w_end = float(w.get("end", w_start + 0.1))
                    if w_start >= (start_time - 0.2) and w_end <= (end_time + 0.2):
                        clip_words.append({
                            "word": w.get("word", ""),
                            "start": max(0.0, w_start - start_time),
                            "end": max(0.05, w_end - start_time)
                        })
                if clip_words:
                    ass_filename = f"{render_id}_captions.ass"
                    ass_path = os.path.join(RENDER_OUTPUT_DIR, ass_filename)
                    await asyncio.to_thread(
                        write_ass_file,
                        ass_path,
                        clip_words,
                        caption_style_cfg
                    )
                    render["logs"].append({
                        "timestamp": get_iso_time(),
                        "stage": "rasterizing_captions",
                        "message": f"Compiled {len(clip_words)} timed word tokens into '{ass_filename}'.",
                        "level": "success"
                    })
            else:
                render["logs"].append({
                    "timestamp": get_iso_time(),
                    "stage": "rasterizing_captions",
                    "message": "No real captions available on this project; rendering video without fabricated subtitles.",
                    "level": "warn"
                })

        if render.get("status") == "cancelled":
            return

        # Stage 4: Encoding Stream via FFmpeg
        render["progress"] = 80
        render["current_stage"] = "encoding_stream"
        _sync_render_job_to_db(render_id, progress_percent=80, current_stage="encoding_stream")
        out_filename = f"{render_id}_{render['title'].replace(' ', '_')}.{render['format']}"
        out_path = os.path.join(RENDER_OUTPUT_DIR, out_filename)

        render["logs"].append({
            "timestamp": get_iso_time(),
            "stage": "encoding_stream",
            "message": f"Dispatching rendering job to FFmpeg engine ({render['aspect_ratio']} at {render['fps']}fps)...",
            "level": "info"
        })

        render_source = source_path or os.path.join(os.path.dirname(__file__), "colab_pipeline", "short_01_vertical.mp4")

        def render_log_cb(msg: str, level: str = "info"):
            render["logs"].append({
                "timestamp": get_iso_time(),
                "stage": render["current_stage"],
                "message": msg,
                "level": level
            })

        success, msg = await asyncio.to_thread(
            execute_ffmpeg_render,
            input_video=render_source,
            output_path=out_path,
            start_time=start_time,
            end_time=end_time,
            aspect_ratio=render.get("aspect_ratio", "9:16"),
            resolution=render.get("resolution", "1080x1920"),
            fps=render.get("fps", 60),
            ass_subtitle_path=ass_path,
            log_callback=render_log_cb,
            job_id=render_id,
            timeline_clips=req_data.get("timeline") or req_data.get("clips"),
        )

        if render.get("status") == "cancelled":
            return

        if not success or not os.path.exists(out_path) or os.path.getsize(out_path) == 0:
            raise RuntimeError(msg or "FFmpeg failed to produce a valid non-empty output file.")

        probe_info = await asyncio.to_thread(validate_rendered_video_ffprobe, out_path, False)
        render["probe_metadata"] = probe_info
        file_bytes = os.path.getsize(out_path)

        # Stage 5: Packaging & Uploading to Private Storage (streamed, verified before completion)
        render["progress"] = 95
        render["current_stage"] = "uploading_export"
        _sync_render_job_to_db(render_id, progress_percent=95, current_stage="uploading_export")
        user_id = str(render.get("user_id") or "anonymous")
        storage_key = StorageManager.build_export_key(user_id, render_id, out_filename)
        provider = StorageManager.get_provider()
        is_cloud = hasattr(provider, "client")

        try:
            provider.put_object(
                key=storage_key,
                data=out_path,
                content_type="video/mp4",
            )
            if not provider.object_exists(storage_key):
                raise RuntimeError("Uploaded export object could not be verified in storage.")
            render["storage_key"] = storage_key
        except Exception as st_exc:
            if is_cloud or settings.is_production:
                raise RuntimeError(f"Persistent storage upload failed: {st_exc}") from st_exc
            logger.warning(f"Local storage fallback for {render_id}: {st_exc}")
            storage_key = out_filename

        render["progress"] = 100
        render["status"] = "completed"
        render["current_stage"] = "completed"
        render["completed_at"] = time.time()
        render["file_path"] = out_path if not is_cloud else None

        size_mb = file_bytes / (1024 * 1024)
        size_formatted = f"{size_mb:.1f} MB" if size_mb >= 1.0 else f"{file_bytes // 1024} KB"

        render["actual_size_bytes"] = file_bytes
        render["actual_size_formatted"] = size_formatted
        render["download_url"] = f"/api/render/download/{render_id}"
        render["logs"].append({
            "timestamp": get_iso_time(),
            "stage": "completed",
            "message": f"Render finished successfully. Output artifact: {out_filename} ({size_formatted}).",
            "level": "success"
        })

        _sync_render_job_to_db(
            render_id,
            status="completed",
            progress_percent=100,
            current_stage="completed",
            output_uri=storage_key,
            actual_size_bytes=file_bytes,
            completed_at=utc_now(),
        )

        # Release local ephemeral output after verified cloud upload
        if is_cloud and out_path and os.path.exists(out_path):
            try:
                os.remove(out_path)
            except OSError:
                pass

    except Exception as exc:
        if render.get("status") != "cancelled":
            render["status"] = "failed"
            render["current_stage"] = "failed"
            render["error_message"] = str(exc)
            render["logs"].append({
                "timestamp": get_iso_time(),
                "stage": "failed",
                "message": f"Render Engine error: {str(exc)}",
                "level": "error"
            })
            _sync_render_job_to_db(
                render_id,
                status="failed",
                current_stage="failed",
                error_message=str(exc),
            )
    finally:
        _ACTIVE_RENDER_LOCK.release()
        for tmp_f in (temp_source_file, ass_path):
            if tmp_f and os.path.exists(tmp_f):
                try:
                    os.remove(tmp_f)
                except OSError:
                    pass

@app.post("/api/render/export", response_model=RenderJobStatusResponse)
def submit_render_export(
    req: RenderExportRequest,
    background_tasks: BackgroundTasks,
    current_user: User = Depends(get_current_user)
):
    try:
        validate_export_profile(req.aspect_ratio, req.resolution, req.fps, req.format)
    except ValueError as ve:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(ve))

    # Never trust client-supplied req.user_id; bind strictly to verified JWT user
    user_id = str(current_user.id)

    # Enforce single active heavy render per web process and prevent duplicate user exports
    if _ACTIVE_RENDER_LOCK.locked():
        raise HTTPException(
            status_code=status.HTTP_429_TOO_MANY_REQUESTS,
            detail="Another export is currently rendering on this server instance. Please retry shortly."
        )

    for existing in renders_db.values():
        if existing.get("user_id") == user_id and existing.get("status") in ("queued", "processing", "running"):
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail="You already have an active export in progress."
            )

    render_id = f"rnd-{uuid.uuid4().hex[:8]}"
    duration = req.duration or (req.end_time - req.start_time if req.end_time and req.start_time else 18.5)

    # Default 720p/1080p bitrate estimate
    bitrate_bytes_per_sec = (14 * 1024 * 1024) // 8
    estimated_size = int(duration * bitrate_bytes_per_sec)

    preset_name = req.captionStyle.animationPreset if req.captionStyle else "word-highlight"
    project_id = req.project_id

    if project_id:
        s_chk = get_session()
        try:
            verify_project_ownership(project_id, current_user, s_chk)
        finally:
            s_chk.close()

    req_payload = req.model_dump()
    src_job_id = getattr(req, "source_job_id", None) or req_payload.get("source_job_id")
    if src_job_id and src_job_id in jobs_db:
        src_job = jobs_db[src_job_id]
        if not src_job.get("user_id") or str(src_job.get("user_id")) == user_id:
            if src_job.get("storage_key"):
                req_payload["source_storage_key"] = src_job["storage_key"]

    job_data = {
        "job_id": render_id,
        "clip_id": req.clip_id,
        "project_id": project_id,
        "user_id": user_id,
        "title": req.clip_title or "FRAMORA_SHORT_MASTER",
        "status": "queued",
        "progress": 0,
        "current_stage": "queued",
        "aspect_ratio": req.aspect_ratio,
        "resolution": req.resolution,
        "fps": req.fps,
        "format": req.format,
        "burn_captions": req.burn_captions,
        "caption_preset": preset_name,
        "duration": duration,
        "estimated_size_bytes": estimated_size,
        "actual_size_bytes": None,
        "actual_size_formatted": None,
        "thumbnail_url": None,
        "download_url": None,
        "error_message": None,
        "created_at": time.time(),
        "completed_at": None,
        "file_path": None,
        "render_config": req_payload,
        "logs": [
            {
                "timestamp": get_iso_time(),
                "stage": "queued",
                "message": f"Render job queued. Target: {req.resolution} {req.aspect_ratio} ({req.fps} FPS)",
                "level": "info"
            }
        ]
    }

    try:
        with transactional_session() as s:
            target_proj_id = project_id
            if not target_proj_id and user_id:
                user_p = s.execute(select(Project.id).where(and_(Project.user_id == user_id, Project.deleted_at.is_(None)))).scalars().first()
                target_proj_id = user_p
            if target_proj_id:
                pv = s.execute(select(ProjectVersion).where(ProjectVersion.project_id == target_proj_id).order_by(desc(ProjectVersion.version_number))).scalars().first()
                if pv:
                    db_job = RenderJob(
                        id=render_id,
                        project_id=target_proj_id,
                        user_id=user_id,
                        version_id=pv.id,
                        status="queued",
                        progress_percent=0,
                        current_stage="queued",
                        timeline_snapshot=pv.snapshot_json,
                        render_config=req_payload,
                        created_at=utc_now()
                    )
                    s.add(db_job)
                    job_data["project_id"] = target_proj_id
    except Exception as e:
        logger.warning(f"Could not persist DB RenderJob: {e}")

    renders_db[render_id] = job_data
    background_tasks.add_task(run_render_pipeline, render_id, req_payload)

    return RenderJobStatusResponse(**job_data)

def _assert_render_owner(job_id: str, current_user: User) -> dict:
    render = renders_db.get(job_id)
    if render:
        owner = render.get("user_id")
        if owner and owner != str(current_user.id) and not getattr(current_user, "is_superuser", False):
            raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Access denied for this render job.")
        return render
    session = get_session()
    try:
        db_job = session.get(RenderJob, job_id)
        if not db_job:
            raise HTTPException(status_code=404, detail="Render job not found.")
        if db_job.user_id and db_job.user_id != str(current_user.id) and not getattr(current_user, "is_superuser", False):
            raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Access denied for this render job.")
        reconstructed = _render_dict_from_db(db_job)
        renders_db[job_id] = reconstructed
        return reconstructed
    finally:
        session.close()


@app.get("/api/render/jobs", response_model=List[RenderJobStatusResponse])
def get_all_renders(current_user: User = Depends(get_current_user)):
    is_admin = getattr(current_user, "is_superuser", False)
    uid = str(current_user.id)
    merged: Dict[str, dict] = {}

    session = get_session()
    try:
        q = session.query(RenderJob)
        if not is_admin:
            q = q.filter(RenderJob.user_id == uid)
        for db_job in q.order_by(desc(RenderJob.created_at)).limit(100).all():
            merged[db_job.id] = _render_dict_from_db(db_job)
    except Exception as exc:
        logger.warning(f"Render list DB query fallback: {exc}")
    finally:
        session.close()

    for rid, r in renders_db.items():
        if is_admin or r.get("user_id") == uid:
            merged[rid] = r

    sorted_renders = sorted(merged.values(), key=lambda r: r["created_at"], reverse=True)
    return [RenderJobStatusResponse(**r) for r in sorted_renders]

@app.get("/api/render/jobs/{job_id}", response_model=RenderJobStatusResponse)
def get_render_job(job_id: str, current_user: User = Depends(get_current_user)):
    render = _assert_render_owner(job_id, current_user)
    return RenderJobStatusResponse(**render)

@app.post("/api/render/jobs/{job_id}/cancel")
def cancel_render_job(job_id: str, current_user: User = Depends(get_current_user)):
    render = _assert_render_owner(job_id, current_user)

    if render["status"] in ("completed", "failed", "cancelled"):
        return {"status": render["status"], "message": "Job is no longer running."}

    terminated = cancel_active_ffmpeg_process(job_id)
    render["status"] = "cancelled"
    render["current_stage"] = "cancelled"
    render["logs"].append({
        "timestamp": get_iso_time(),
        "stage": "cancelled",
        "message": f"Render job aborted by user command (ffmpeg_terminated={terminated}).",
        "level": "warn"
    })
    _sync_render_job_to_db(job_id, status="cancelled", current_stage="cancelled")
    return {"status": "cancelled", "job_id": job_id, "message": "Job cancelled."}

@app.post("/api/render/jobs/{job_id}/retry")
def retry_render_job(job_id: str, background_tasks: BackgroundTasks, current_user: User = Depends(get_current_user)):
    render = _assert_render_owner(job_id, current_user)

    if render.get("status") in ("queued", "processing", "running"):
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="Render job is already active.")

    if _ACTIVE_RENDER_LOCK.locked():
        raise HTTPException(
            status_code=status.HTTP_429_TOO_MANY_REQUESTS,
            detail="Another export is currently rendering on this server instance. Please retry shortly."
        )

    saved_config = render.get("render_config") or {}
    new_retry_count = int(render.get("retry_count", 0)) + 1
    render["retry_count"] = new_retry_count
    render["status"] = "queued"
    render["progress"] = 0
    render["current_stage"] = "queued"
    render["error_message"] = None
    render["created_at"] = time.time()
    render["logs"].append({
        "timestamp": get_iso_time(),
        "stage": "queued",
        "message": f"Render retry #{new_retry_count} initiated by operator.",
        "level": "info"
    })
    _sync_render_job_to_db(
        job_id,
        status="queued",
        progress_percent=0,
        current_stage="queued",
        error_message=None,
        retry_count=new_retry_count,
    )

    background_tasks.add_task(run_render_pipeline, job_id, saved_config)
    return RenderJobStatusResponse(**render)

@app.get("/api/render/download/{job_id}")
def download_rendered_file(job_id: str, current_user: User = Depends(get_current_user)):
    render = _assert_render_owner(job_id, current_user)

    storage_key = render.get("storage_key")
    provider = StorageManager.get_provider()
    if storage_key and hasattr(provider, "client"):
        from fastapi.responses import RedirectResponse
        signed_url = provider.get_signed_url(storage_key, expires_in_seconds=900)
        return RedirectResponse(url=signed_url, status_code=307)

    file_path = render.get("file_path")
    if file_path and os.path.exists(file_path):
        from fastapi.responses import FileResponse
        return FileResponse(path=file_path, media_type="video/mp4", filename=os.path.basename(file_path))

    if storage_key and provider.object_exists(storage_key):
        from fastapi.responses import Response
        data = provider.get_object(storage_key)
        return Response(content=data, media_type="video/mp4", headers={"Content-Disposition": f'attachment; filename="{os.path.basename(storage_key)}"'})

    raise HTTPException(status_code=404, detail="Render artifact expired or not found.")

@app.post("/api/render/zip")
def create_render_zip(req: RenderBatchZipRequest, current_user: User = Depends(get_current_user)):
    if not req.job_ids:
        raise HTTPException(status_code=400, detail="No job IDs specified for batch ZIP.")

    valid_files = []
    for jid in req.job_ids:
        r = _assert_render_owner(jid, current_user)
        if r.get("status") == "completed" and r.get("file_path") and os.path.exists(r["file_path"]):
            valid_files.append((jid, r["title"], r["file_path"]))

    if not valid_files:
        raise HTTPException(status_code=400, detail="None of the selected jobs have completed files available.")

    zip_id = f"batch_{uuid.uuid4().hex[:8]}"
    zip_filename = f"{zip_id}_FRAMORA_EXPORT_BATCH.zip"
    zip_path = os.path.join(RENDER_OUTPUT_DIR, zip_filename)

    with zipfile.ZipFile(zip_path, "w", zipfile.ZIP_DEFLATED) as zf:
        for jid, title, fpath in valid_files:
            arcname = f"{title.replace(' ', '_')}_{jid[-4:]}.mp4"
            zf.write(fpath, arcname=arcname)

    zip_key = StorageManager.build_export_key(str(current_user.id), zip_id, zip_filename)
    try:
        StorageManager.get_provider().put_object(key=zip_key, data=zip_path, content_type="application/zip")
    except Exception:
        zip_key = None

    renders_db[zip_id] = {
        "job_id": zip_id,
        "user_id": str(current_user.id),
        "file_path": zip_path,
        "storage_key": zip_key,
        "status": "completed",
        "created_at": time.time(),
    }

    return {
        "status": "ready",
        "zip_id": zip_id,
        "files_included": len(valid_files),
        "size_bytes": os.path.getsize(zip_path),
        "download_url": f"/api/render/download_zip/{zip_id}"
    }

@app.get("/api/render/download_zip/{zip_id}")
def download_render_zip(zip_id: str, current_user: User = Depends(get_current_user)):
    meta = renders_db.get(zip_id)
    if meta:
        if meta.get("user_id") and meta.get("user_id") != str(current_user.id) and not getattr(current_user, "is_superuser", False):
            raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Access denied for this ZIP export.")
        if meta.get("storage_key") and hasattr(StorageManager.get_provider(), "client"):
            from fastapi.responses import RedirectResponse
            return RedirectResponse(url=StorageManager.get_provider().get_signed_url(meta["storage_key"], expires_in_seconds=900), status_code=307)

    safe_zip_id = os.path.basename(zip_id)
    zip_path = os.path.join(RENDER_OUTPUT_DIR, f"{safe_zip_id}_FRAMORA_EXPORT_BATCH.zip")
    if not meta or not os.path.exists(zip_path):
        raise HTTPException(status_code=404, detail="Requested ZIP bundle expired or missing.")

    from fastapi.responses import FileResponse
    return FileResponse(
        path=zip_path,
        media_type="application/zip",
        filename=f"FRAMORA_EXPORT_BATCH_{safe_zip_id}.zip"
    )

# ---------------------------------------------------------------------------
# System Hardware & Video-Processing Capability Endpoints
# ---------------------------------------------------------------------------
@app.get("/api/system/capabilities", response_model=SystemCapabilities)
def read_system_capabilities():
    """Detects and returns actual system hardware and video-processing capabilities."""
    return get_system_capabilities()

@app.post("/api/system/capabilities/refresh", response_model=SystemCapabilities)
def refresh_system_capabilities():
    """Forces an immediate re-evaluation of hardware, encoders, and system specs."""
    return get_system_capabilities()

# ---------------------------------------------------------------------------
# V2 Canonical Project & Timeline Endpoints (Phase 2A Data Foundation)
# ---------------------------------------------------------------------------
@app.post("/api/v2/projects", response_model=ProjectResponse, tags=["V2 Projects"])
def create_canonical_project(
    req: ProjectCreateRequest,
    current_user: Optional[User] = Depends(get_optional_current_user)
):
    """Creates a new project with baseline sequence, default tracks, and Version 1 snapshot."""
    user = current_user if isinstance(current_user, User) else None
    if settings.is_production and not user:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Authentication required.")
    with transactional_session() as session:
        proj = TimelineRepository.create_project(
            session=session,
            title=req.title,
            fps_numerator=req.fps_numerator,
            fps_denominator=req.fps_denominator,
            width=req.width,
            height=req.height,
            user_id=user.id if user else None
        )
        snapshot = TimelineRepository.get_sequence_snapshot(session, proj.id)
        return ProjectResponse(
            id=proj.id,
            title=proj.title,
            current_version_number=proj.current_version_number,
            created_at=proj.created_at,
            updated_at=proj.updated_at,
            sequence=snapshot
        )

@app.get("/api/v2/projects", response_model=List[ProjectResponse], tags=["V2 Projects"])
def list_canonical_projects(
    limit: int = 50,
    offset: int = 0,
    search: Optional[str] = None,
    sort_by: Optional[str] = "updated_at",
    sort_dir: Optional[str] = "desc",
    current_user: Optional[User] = Depends(get_optional_current_user)
):
    """Lists all active projects with their current version snapshot."""
    user = current_user if isinstance(current_user, User) else None
    if settings.is_production and not user:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Authentication required.")
    session = get_session()
    try:
        user_filter = user.id if (user and not user.is_superuser) else None
        projects = TimelineRepository.list_projects(
            session,
            user_id=user_filter,
            search=search,
            sort_by=sort_by,
            sort_dir=sort_dir,
            limit=limit,
            offset=offset
        )
        res = []
        for p in projects:
            snapshot = TimelineRepository.get_sequence_snapshot(session, p.id)
            res.append(
                ProjectResponse(
                    id=p.id,
                    title=p.title,
                    current_version_number=p.current_version_number,
                    created_at=p.created_at,
                    updated_at=p.updated_at,
                    sequence=snapshot
                )
            )
        return res
    finally:
        session.close()

@app.patch("/api/v2/projects/{project_id}", response_model=ProjectResponse, tags=["V2 Projects"])
def update_canonical_project(
    project_id: str,
    req: ProjectUpdateRequest,
    current_user: Optional[User] = Depends(get_optional_current_user)
):
    """Renames an active project, verifying user ownership."""
    user = current_user if isinstance(current_user, User) else None
    if settings.is_production and not user:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Authentication required.")
    with transactional_session() as session:
        if user:
            verify_project_ownership(project_id, user, session)
        else:
            proj = TimelineRepository.get_project(session, project_id)
            if not proj:
                raise HTTPException(status_code=404, detail="Project not found")

        updated_proj = TimelineRepository.update_project_title(session, project_id, req.title)
        snapshot = TimelineRepository.get_sequence_snapshot(session, project_id)
        return ProjectResponse(
            id=updated_proj.id,
            title=updated_proj.title,
            current_version_number=updated_proj.current_version_number,
            created_at=updated_proj.created_at,
            updated_at=updated_proj.updated_at,
            sequence=snapshot
        )

@app.delete("/api/v2/projects/{project_id}", status_code=status.HTTP_200_OK, tags=["V2 Projects"])
def delete_canonical_project(
    project_id: str,
    current_user: Optional[User] = Depends(get_optional_current_user)
):
    """Soft-deletes a project, verifying user ownership."""
    user = current_user if isinstance(current_user, User) else None
    if settings.is_production and not user:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Authentication required.")
    with transactional_session() as session:
        if user:
            verify_project_ownership(project_id, user, session)
        deleted = TimelineRepository.delete_project(session, project_id)
        if not deleted:
            raise HTTPException(status_code=404, detail="Project not found")
        return {"status": "deleted", "project_id": project_id}

@app.post("/api/v2/projects/{project_id}/duplicate", response_model=ProjectResponse, tags=["V2 Projects"])
def duplicate_canonical_project(
    project_id: str,
    current_user: Optional[User] = Depends(get_optional_current_user)
):
    """Safely duplicates an existing project with its current timeline snapshot."""
    user = current_user if isinstance(current_user, User) else None
    if settings.is_production and not user:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Authentication required.")
    with transactional_session() as session:
        if user:
            proj = verify_project_ownership(project_id, user, session)
        else:
            proj = TimelineRepository.get_project(session, project_id)
            if not proj:
                raise HTTPException(status_code=404, detail="Project not found")

        cloned_proj = TimelineRepository.duplicate_project(
            session=session,
            source_project_id=project_id,
            user_id=user.id if user else proj.user_id
        )
        snapshot = TimelineRepository.get_sequence_snapshot(session, cloned_proj.id)
        return ProjectResponse(
            id=cloned_proj.id,
            title=cloned_proj.title,
            current_version_number=cloned_proj.current_version_number,
            created_at=cloned_proj.created_at,
            updated_at=cloned_proj.updated_at,
            sequence=snapshot
        )

@app.get("/api/v2/projects/{project_id}", response_model=ProjectResponse, tags=["V2 Projects"])
def get_canonical_project(
    project_id: str,
    current_user: Optional[User] = Depends(get_optional_current_user)
):
    """Retrieves project details and its current active timeline snapshot."""
    user = current_user if isinstance(current_user, User) else None
    if settings.is_production and not user:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Authentication required.")
    session = get_session()
    try:
        if user:
            proj = verify_project_ownership(project_id, user, session)
        else:
            proj = TimelineRepository.get_project(session, project_id)
            if not proj:
                raise HTTPException(status_code=404, detail="Project not found")
        snapshot = TimelineRepository.get_sequence_snapshot(session, project_id)
        return ProjectResponse(
            id=proj.id,
            title=proj.title,
            current_version_number=proj.current_version_number,
            created_at=proj.created_at,
            updated_at=proj.updated_at,
            sequence=snapshot
        )
    finally:
        session.close()

@app.get("/api/v2/projects/{project_id}/versions", response_model=List[ProjectVersionSummary], tags=["V2 Projects"])
def list_canonical_project_versions(
    project_id: str,
    current_user: Optional[User] = Depends(get_optional_current_user)
):
    """Lists all immutable version checkpoints in the project's append-only ledger."""
    user = current_user if isinstance(current_user, User) else None
    if settings.is_production and not user:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Authentication required.")
    session = get_session()
    try:
        if user:
            proj = verify_project_ownership(project_id, user, session)
        else:
            proj = TimelineRepository.get_project(session, project_id)
            if not proj:
                raise HTTPException(status_code=404, detail="Project not found")
        versions = TimelineRepository.list_project_versions(session, project_id)
        return [
            ProjectVersionSummary(
                id=v.id,
                project_id=v.project_id,
                version_number=v.version_number,
                parent_version_id=v.parent_version_id,
                created_by=v.created_by,
                change_summary=v.change_summary,
                created_at=v.created_at
            )
            for v in versions
        ]
    finally:
        session.close()

@app.post("/api/v2/projects/{project_id}/versions/{version_number}/restore", response_model=VersionRestoreResponse, tags=["V2 Projects"])
def restore_canonical_version_checkpoint(
    project_id: str,
    version_number: int,
    current_user: Optional[User] = Depends(get_optional_current_user)
):
    """
    Restores timeline state to an earlier version checkpoint.
    Appends a new immutable version N+1 preserving full ledger integrity.
    """
    if settings.is_production and not current_user:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Authentication required.")
    with transactional_session() as session:
        if current_user:
            verify_project_ownership(project_id, current_user, session)
        try:
            proj, new_v, snap = TimelineRepository.restore_version_checkpoint(
                session=session,
                project_id=project_id,
                target_version_number=version_number
            )
            return VersionRestoreResponse(
                status="restored",
                restored_from_version=version_number,
                new_version_number=new_v.version_number,
                new_version_id=new_v.id,
                sequence=snap
            )
        except ValueError as e:
            raise HTTPException(status_code=404, detail=str(e))

@app.get("/api/v2/projects/{project_id}/timeline", response_model=SequenceSnapshot, tags=["V2 Timeline"])
def get_canonical_timeline(
    project_id: str,
    version: Optional[int] = None,
    current_user: Optional[User] = Depends(get_optional_current_user)
):
    """Retrieves the frozen sequence snapshot at a specific version (or current active version)."""
    if settings.is_production and not current_user:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Authentication required.")
    session = get_session()
    try:
        if current_user:
            verify_project_ownership(project_id, current_user, session)
        snapshot = TimelineRepository.get_sequence_snapshot(session, project_id, version_number=version)
        if not snapshot:
            raise HTTPException(status_code=404, detail="Sequence snapshot not found for requested version")
        return snapshot
    finally:
        session.close()

@app.post("/api/v2/projects/{project_id}/timeline/save", response_model=ProjectResponse, tags=["V2 Timeline"])
def save_canonical_timeline(
    project_id: str,
    req: TimelineSaveRequest,
    current_user: Optional[User] = Depends(get_optional_current_user)
):
    """
    Atomically saves full timeline state as a new immutable project version.
    Synchronizes sequence, tracks, and clips in the relational schema.
    """
    user = current_user if isinstance(current_user, User) else None
    if settings.is_production and not user:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Authentication required.")
    with transactional_session() as session:
        if user:
            verify_project_ownership(project_id, user, session)
        try:
            proj, new_version = TimelineRepository.save_timeline_state(
                session=session,
                project_id=project_id,
                snapshot=req.snapshot,
                change_summary=req.change_summary,
                created_by=req.created_by
            )
            snapshot = TimelineRepository.get_sequence_snapshot(session, project_id)
            return ProjectResponse(
                id=proj.id,
                title=proj.title,
                current_version_number=proj.current_version_number,
                created_at=proj.created_at,
                updated_at=proj.updated_at,
                sequence=snapshot
            )
        except ValueError as e:
            raise HTTPException(status_code=404, detail=str(e))

@app.post("/api/v2/projects/{project_id}/timeline/operations", response_model=OperationBatchResponse, tags=["V2 Timeline"])
def apply_canonical_operations(
    project_id: str,
    req: OperationBatchRequest,
    current_user: Optional[User] = Depends(get_optional_current_user)
):
    """
    Applies an atomic batch of timeline operations.
    Validates idempotency, checks optimistic version lock, creates a new immutable version,
    and returns the updated sequence snapshot.
    """
    user = current_user if isinstance(current_user, User) else None
    if settings.is_production and not user:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Authentication required.")
    with transactional_session() as session:
        if user:
            verify_project_ownership(project_id, user, session)
        resp = TimelineRepository.apply_operation_batch(session, project_id, req)
        if resp.status == "conflict":
            raise HTTPException(status_code=409, detail=resp.conflict_reason)
        return resp

# ---------------------------------------------------------------------------
# V2 Media Asset Persistence Endpoints
# ---------------------------------------------------------------------------
@app.post("/api/v2/projects/{project_id}/assets", response_model=MediaAssetResponse, tags=["V2 Media Assets"])
def create_canonical_media_asset(project_id: str, req: MediaAssetCreateRequest):
    """Registers an authoritative media asset with native stream timebases."""
    with transactional_session() as session:
        proj = TimelineRepository.get_project(session, project_id)
        if not proj:
            raise HTTPException(status_code=404, detail="Project not found")
        asset = MediaAssetRepository.create_media_asset(
            session=session,
            project_id=project_id,
            original_filename=req.original_filename,
            content_sha256=req.content_sha256,
            file_size_bytes=req.file_size_bytes,
            duration_seconds=req.duration_seconds,
            width=req.width,
            height=req.height,
            fps_num=req.fps_num,
            fps_den=req.fps_den,
            video_stream_timebase_num=req.video_stream_timebase_num,
            video_stream_timebase_den=req.video_stream_timebase_den,
            audio_stream_timebase_num=req.audio_stream_timebase_num,
            audio_stream_timebase_den=req.audio_stream_timebase_den,
            audio_sample_rate=req.audio_sample_rate,
            audio_channels=req.audio_channels,
            has_alpha=req.has_alpha
        )
        return MediaAssetResponse(
            id=asset.id,
            project_id=asset.project_id,
            original_filename=asset.original_filename,
            content_sha256=asset.content_sha256,
            file_size_bytes=asset.file_size_bytes,
            duration_seconds=asset.duration_seconds,
            width=asset.width,
            height=asset.height,
            fps_num=asset.fps_num,
            fps_den=asset.fps_den,
            indexing_status=asset.indexing_status,
            created_at=asset.created_at,
            representations=[]
        )

@app.get("/api/v2/projects/{project_id}/assets", response_model=List[MediaAssetResponse], tags=["V2 Media Assets"])
def list_canonical_media_assets(project_id: str):
    """Lists all active media assets and their representations for a project."""
    session = get_session()
    try:
        proj = TimelineRepository.get_project(session, project_id)
        if not proj:
            raise HTTPException(status_code=404, detail="Project not found")
        assets = MediaAssetRepository.get_project_assets(session, project_id)
        res = []
        for a in assets:
            reps = [
                {
                    "id": r.id,
                    "representation_type": r.representation_type,
                    "storage_uri": r.storage_uri,
                    "file_size_bytes": r.file_size_bytes,
                    "checksum_sha256": r.checksum_sha256,
                    "codec": r.codec,
                    "is_ready": r.is_ready
                }
                for r in a.representations
            ]
            res.append(
                MediaAssetResponse(
                    id=a.id,
                    project_id=a.project_id,
                    original_filename=a.original_filename,
                    content_sha256=a.content_sha256,
                    file_size_bytes=a.file_size_bytes,
                    duration_seconds=a.duration_seconds,
                    width=a.width,
                    height=a.height,
                    fps_num=a.fps_num,
                    fps_den=a.fps_den,
                    indexing_status=a.indexing_status,
                    created_at=a.created_at,
                    representations=reps
                )
            )
        return res
    finally:
        session.close()

@app.post("/api/v2/projects/{project_id}/assets/{asset_id}/representations", tags=["V2 Media Assets"])
def add_canonical_representation(project_id: str, asset_id: str, req: MediaRepresentationCreateRequest):
    """Adds a derived representation (proxy, waveform, thumbnail) to an asset."""
    with transactional_session() as session:
        asset = MediaAssetRepository.get_media_asset(session, asset_id)
        if not asset or asset.project_id != project_id:
            raise HTTPException(status_code=404, detail="Media asset not found in this project")
        rep = MediaAssetRepository.add_representation(
            session=session,
            asset_id=asset_id,
            representation_type=req.representation_type,
            storage_uri=req.storage_uri,
            file_size_bytes=req.file_size_bytes,
            checksum_sha256=req.checksum_sha256,
            width=req.width,
            height=req.height,
            codec=req.codec,
            is_ready=req.is_ready
        )
        return {"status": "created", "representation_id": rep.id}

@app.post("/api/v2/projects/{project_id}/assets/{asset_id}/transcript-words", tags=["V2 Media Assets"])
def add_canonical_transcript_words(project_id: str, asset_id: str, req: TranscriptWordsBatchRequest):
    """Persists transcript word tokens anchored in source audio stream PTS."""
    with transactional_session() as session:
        asset = MediaAssetRepository.get_media_asset(session, asset_id)
        if not asset or asset.project_id != project_id:
            raise HTTPException(status_code=404, detail="Media asset not found in this project")
        words_data = [w.model_dump() for w in req.words]
        count = MediaAssetRepository.add_transcript_words(session, asset_id, words_data)
        return {"status": "persisted", "word_count": count}

@app.get("/api/v2/projects/{project_id}/transcript/search", response_model=List[TranscriptSearchResult], tags=["V2 Media Assets"])
def search_canonical_transcript(project_id: str, q: str):
    """Searches transcript words anchored in audio stream PTS, calculating exact seconds bounds."""
    if not q or not q.strip():
        return []
    session = get_session()
    try:
        proj = TimelineRepository.get_project(session, project_id)
        if not proj:
            raise HTTPException(status_code=404, detail="Project not found")
        return MediaAssetRepository.search_transcript_words(session, project_id, q.strip())
    finally:
        session.close()

# ---------------------------------------------------------------------------
# V2 Background Workers & Asynchronous Media Processing Endpoints (Phase 2B)
# ---------------------------------------------------------------------------
@app.post("/api/v2/projects/{project_id}/assets/upload", response_model=MediaJobSubmitResponse, status_code=status.HTTP_202_ACCEPTED, tags=["V2 Media Processing"])
def upload_project_asset(
    project_id: str,
    background_tasks: BackgroundTasks,
    file: UploadFile = File(...),
    current_user: User = Depends(get_current_user)
):
    """
    Accepts raw media upload for a project, registers authoritative MediaAsset,
    enforces storage quotas, validates container magic bytes, creates persistent MediaProcessingJob,
    uploads to private storage, and dispatches background processing (Celery or in-process fallback).
    """
    user = current_user
    session = get_session()
    try:
        verify_project_ownership(project_id, user, session)
    finally:
        session.close()

    # File type and extension validation
    ext = validate_file_metadata(file.filename or "", file.content_type)

    asset_id = str(uuid.uuid4())
    job_id = str(uuid.uuid4())
    clean_name = sanitize_filename(file.filename or f"video_{asset_id[:8]}.mp4")
    dest_path = str(safe_resolve_path(Path(UPLOAD_DIR), f"{job_id}_{clean_name}"))

    total_bytes = 0
    chunk_size = 1024 * 1024
    first_chunk = b""
    try:
        with open(dest_path, "wb") as buffer:
            while True:
                if hasattr(file, "file") and hasattr(file.file, "read"):
                    chunk = file.file.read(chunk_size)
                else:
                    chunk = file.read(chunk_size)
                if not chunk:
                    break
                if not first_chunk:
                    first_chunk = chunk
                total_bytes += len(chunk)
                if total_bytes > MAX_UPLOAD_SIZE_BYTES:
                    buffer.close()
                    if os.path.exists(dest_path):
                        os.remove(dest_path)
                    raise HTTPException(
                        status_code=status.HTTP_413_REQUEST_ENTITY_TOO_LARGE,
                        detail=f"File exceeds maximum allowed size of {MAX_UPLOAD_SIZE_MB}MB."
                    )
                buffer.write(chunk)
    except HTTPException:
        raise
    except Exception as exc:
        if os.path.exists(dest_path):
            os.remove(dest_path)
        raise HTTPException(status_code=500, detail=f"Failed to save upload: {str(exc)}")

    if total_bytes == 0:
        if os.path.exists(dest_path):
            os.remove(dest_path)
        raise HTTPException(status_code=400, detail="Uploaded file is empty (0 bytes).")

    # Container magic bytes validation
    if not validate_container_magic_bytes(first_chunk, ext):
        if os.path.exists(dest_path):
            os.remove(dest_path)
        raise HTTPException(
            status_code=status.HTTP_415_UNSUPPORTED_MEDIA_TYPE,
            detail=f"Uploaded file header does not match valid container structure for '{ext}'."
        )

    # Storage quota validation
    if user:
        if user.used_storage_bytes + total_bytes > user.storage_quota_bytes:
            if os.path.exists(dest_path):
                os.remove(dest_path)
            raise HTTPException(
                status_code=status.HTTP_413_REQUEST_ENTITY_TOO_LARGE,
                detail="User storage quota exceeded. Please upgrade quota or delete unused assets."
            )

    import hashlib
    h = hashlib.sha256()
    with open(dest_path, "rb") as f:
        while c := f.read(65536):
            h.update(c)
    file_sha256 = h.hexdigest()

    storage_key = StorageManager.build_original_key(str(user.id), asset_id, clean_name)
    try:
        StorageManager.get_provider().put_object(
            key=storage_key,
            data=dest_path,
            content_type=file.content_type or "video/mp4",
        )
    except Exception as st_exc:
        logger.warning(f"V2 upload storage fallback to local path: {st_exc}")
        storage_key = dest_path

    with transactional_session() as s:
        if user:
            AuthService.check_and_update_storage_quota(s, user.id, total_bytes)

        asset = MediaAssetRepository.create_media_asset(
            session=s,
            project_id=project_id,
            original_filename=clean_name,
            content_sha256=file_sha256,
            file_size_bytes=total_bytes,
            duration_seconds=0.0,
            user_id=user.id
        )
        MediaAssetRepository.add_representation(
            session=s,
            asset_id=asset.id,
            representation_type="original",
            storage_uri=storage_key,
            file_size_bytes=total_bytes,
            checksum_sha256=file_sha256,
            is_ready=True
        )
        job = MediaProcessingJobRepository.create_job(
            session=s,
            project_id=project_id,
            asset_id=asset.id,
            job_type="ingest_pipeline"
        )
        job.user_id = user.id
        assigned_job_id = job.id
        assigned_asset_id = asset.id

    task_id = _dispatch_v2_media_job(background_tasks, assigned_job_id, project_id, assigned_asset_id, dest_path)
    with transactional_session() as s:
        j = MediaProcessingJobRepository.get_job(s, assigned_job_id)
        if j:
            j.celery_task_id = task_id

    return MediaJobSubmitResponse(
        job_id=assigned_job_id,
        project_id=project_id,
        asset_id=assigned_asset_id,
        status="queued",
        message="Upload received and background media processing job queued."
    )

@app.get("/api/v2/projects/{project_id}/jobs/{job_id}", response_model=MediaJobResponse, tags=["V2 Media Processing"])
def get_media_processing_job(project_id: str, job_id: str, current_user: User = Depends(get_current_user)):
    """Retrieves authoritative persistent status and stage for an asynchronous media job."""
    session = get_session()
    try:
        verify_project_ownership(project_id, current_user, session)
        job = MediaProcessingJobRepository.get_job(session, job_id)
        if not job or job.project_id != project_id:
            raise HTTPException(status_code=404, detail="Media processing job not found")
        return MediaJobResponse(
            id=job.id,
            project_id=job.project_id,
            asset_id=job.asset_id,
            job_type=job.job_type,
            status=job.status,
            progress_percent=job.progress_percent,
            current_stage=job.current_stage,
            celery_task_id=job.celery_task_id,
            error_message=job.error_message,
            retry_count=job.retry_count,
            max_retries=job.max_retries,
            logs=job.logs_json,
            result=job.result_json,
            created_at=job.created_at,
            updated_at=job.updated_at,
            completed_at=job.completed_at
        )
    finally:
        session.close()

@app.get("/api/v2/projects/{project_id}/jobs", response_model=List[MediaJobResponse], tags=["V2 Media Processing"])
def list_media_processing_jobs(project_id: str, limit: int = 50, current_user: User = Depends(get_current_user)):
    """Lists persistent media processing jobs for a project."""
    session = get_session()
    try:
        verify_project_ownership(project_id, current_user, session)
        jobs = MediaProcessingJobRepository.list_jobs(session, project_id, limit=limit)
        return [
            MediaJobResponse(
                id=j.id,
                project_id=j.project_id,
                asset_id=j.asset_id,
                job_type=j.job_type,
                status=j.status,
                progress_percent=j.progress_percent,
                current_stage=j.current_stage,
                celery_task_id=j.celery_task_id,
                error_message=j.error_message,
                retry_count=j.retry_count,
                max_retries=j.max_retries,
                logs=j.logs_json,
                result=j.result_json,
                created_at=j.created_at,
                updated_at=j.updated_at,
                completed_at=j.completed_at
            )
            for j in jobs
        ]
    finally:
        session.close()

@app.post("/api/v2/projects/{project_id}/jobs/{job_id}/cancel", tags=["V2 Media Processing"])
def cancel_media_processing_job(project_id: str, job_id: str, current_user: User = Depends(get_current_user)):
    """Requests cancellation of an in-flight media processing job."""
    with transactional_session() as session:
        verify_project_ownership(project_id, current_user, session)
        job = MediaProcessingJobRepository.get_job(session, job_id)
        if not job or job.project_id != project_id:
            raise HTTPException(status_code=404, detail="Media processing job not found")
        if job.status == "completed":
            raise HTTPException(status_code=400, detail="Cannot cancel a completed job")

        if job.celery_task_id:
            try:
                celery_app.control.revoke(job.celery_task_id, terminate=True)
            except Exception:
                pass

        MediaProcessingJobRepository.cancel_job(session, job_id)
        return {"status": "cancelled", "job_id": job_id}

@app.post("/api/v2/projects/{project_id}/jobs/{job_id}/retry", tags=["V2 Media Processing"])
def retry_media_processing_job(project_id: str, job_id: str, background_tasks: BackgroundTasks, current_user: User = Depends(get_current_user)):
    """Retries an eligible failed or cancelled media processing job."""
    with transactional_session() as session:
        verify_project_ownership(project_id, current_user, session)
        job = MediaProcessingJobRepository.get_job(session, job_id)
        if not job or job.project_id != project_id:
            raise HTTPException(status_code=404, detail="Media processing job not found")
        if job.status not in ("failed", "cancelled"):
            raise HTTPException(status_code=400, detail=f"Job in status '{job.status}' cannot be retried")
        if job.retry_count >= job.max_retries:
            raise HTTPException(status_code=400, detail=f"Maximum retries ({job.max_retries}) exceeded")

        asset = MediaAssetRepository.get_media_asset(session, job.asset_id)
        if not asset:
            raise HTTPException(status_code=404, detail="Source media asset not found")
        asset_id = asset.id
        orig_filename = asset.original_filename

        file_path = os.path.join(UPLOAD_DIR, f"{job.id}_{orig_filename}")
        if not os.path.exists(file_path):
            file_path = os.path.join(UPLOAD_DIR, orig_filename)

        MediaProcessingJobRepository.retry_job(session, job_id)

    task_id = _dispatch_v2_media_job(background_tasks, job_id, project_id, asset_id, file_path)
    with transactional_session() as session:
        j = MediaProcessingJobRepository.get_job(session, job_id)
        if j:
            j.celery_task_id = task_id

    return {"status": "retrying", "job_id": job_id, "task_id": task_id}

# ============================================================================
# V2 Caption Studio Endpoints (Persistence, Generation & SRT/VTT/ASS Export)
# ============================================================================

class CaptionTrackUpdateRequest(BaseModel):
    captionSegments: List[Dict[str, Any]] = Field(default_factory=list, max_length=2000)
    captionStyle: Optional[Dict[str, Any]] = None
    captionStatus: Optional[str] = None
    captionMeta: Optional[Dict[str, Any]] = None
    expected_version: Optional[int] = None


class CaptionExportRequest(BaseModel):
    format: str = "srt"  # 'srt' | 'vtt' | 'ass'
    captionSegments: Optional[List[Dict[str, Any]]] = None
    captionStyle: Optional[Dict[str, Any]] = None
    aspect_ratio: str = "9:16"
    resolution: str = "1080x1920"


@app.get("/api/v2/projects/{project_id}/captions", tags=["V2 Captions"])
def get_project_captions(
    project_id: str,
    current_user: User = Depends(get_current_user),
):
    session = get_session()
    try:
        proj = verify_project_ownership(project_id, current_user, session)
        latest_pv = session.execute(
            select(ProjectVersion)
            .where(ProjectVersion.project_id == project_id)
            .order_by(desc(ProjectVersion.version_number))
        ).scalars().first()
        snap = (latest_pv.snapshot_json if latest_pv and isinstance(latest_pv.snapshot_json, dict) else {})
        segments = snap.get("captionSegments") or []
        style_cfg = snap.get("captionStyle") or {}
        cap_meta = snap.get("captionMeta") or {}
        cap_status = snap.get("captionStatus") or ("ready" if segments else "not_generated")

        # Check latest media processing job if no captions are ready yet
        if not segments and cap_status == "not_generated":
            latest_job = session.execute(
                select(MediaProcessingJob)
                .where(MediaProcessingJob.project_id == project_id)
                .order_by(desc(MediaProcessingJob.created_at))
            ).scalars().first()
            if latest_job:
                if latest_job.status == "awaiting_transcription":
                    cap_status = "awaiting_transcription"
                elif latest_job.status in ("queued", "running", "processing"):
                    cap_status = "transcribing" if latest_job.current_stage == "transcribing" else "queued"
                elif latest_job.status == "failed":
                    cap_status = "failed"

        return {
            "project_id": project_id,
            "version_number": proj.current_version_number,
            "captionStatus": cap_status,
            "captionSegments": segments,
            "captionStyle": style_cfg,
            "captionMeta": cap_meta,
        }
    finally:
        session.close()


@app.put("/api/v2/projects/{project_id}/captions", tags=["V2 Captions"])
def save_project_captions(
    project_id: str,
    req: CaptionTrackUpdateRequest,
    current_user: User = Depends(get_current_user),
):
    try:
        normalized_segments = validate_caption_segments_payload(req.captionSegments)
    except ValueError as ve:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(ve))

    with transactional_session() as session:
        proj = verify_project_ownership(project_id, current_user, session)
        if req.expected_version is not None and proj.current_version_number != req.expected_version:
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail=f"Version conflict: expected v{req.expected_version}, current is v{proj.current_version_number}.",
            )

        latest_pv = session.execute(
            select(ProjectVersion)
            .where(ProjectVersion.project_id == project_id)
            .order_by(desc(ProjectVersion.version_number))
        ).scalars().first()

        base_snap = dict(latest_pv.snapshot_json) if (latest_pv and isinstance(latest_pv.snapshot_json, dict)) else {}
        base_snap["captionSegments"] = normalized_segments
        if req.captionStyle is not None:
            base_snap["captionStyle"] = req.captionStyle
        if req.captionMeta is not None:
            base_snap["captionMeta"] = req.captionMeta
        base_snap["captionStatus"] = req.captionStatus or ("ready" if normalized_segments else "not_generated")

        new_ver_num = proj.current_version_number + 1
        new_pv = ProjectVersion(
            project_id=project_id,
            version_number=new_ver_num,
            parent_version_id=latest_pv.id if latest_pv else None,
            created_by="user",
            change_summary=f"Updated captions ({len(normalized_segments)} segments)",
            snapshot_json=base_snap,
        )
        session.add(new_pv)
        proj.current_version_number = new_ver_num
        proj.updated_at = utc_now()

        return {
            "status": "saved",
            "project_id": project_id,
            "version_number": new_ver_num,
            "captionStatus": base_snap["captionStatus"],
            "captionSegments": normalized_segments,
            "captionStyle": base_snap.get("captionStyle") or {},
            "captionMeta": base_snap.get("captionMeta") or {},
        }


@app.post("/api/v2/projects/{project_id}/captions/generate", tags=["V2 Captions"])
def generate_project_captions(
    project_id: str,
    max_words_per_group: int = 6,
    max_line_chars: int = 34,
    max_lines: int = 2,
    current_user: User = Depends(get_current_user),
):
    session = get_session()
    try:
        proj = verify_project_ownership(project_id, current_user, session)
        asset = session.execute(
            select(MediaAsset)
            .where(and_(MediaAsset.project_id == project_id, MediaAsset.deleted_at.is_(None)))
            .order_by(desc(MediaAsset.created_at))
        ).scalars().first()
        if not asset:
            raise HTTPException(status_code=404, detail="No media asset found for this project.")

        # Check if ASR provider is configured before claiming generation
        avail, provider_name = is_whisper_available()
        if not avail:
            return {
                "project_id": project_id,
                "status": "awaiting_transcription",
                "provider": "none",
                "message": "Transcription is awaiting FRAMORA's AI speech model (no ASR endpoint or provider configured).",
                "captionSegments": [],
            }

        # Prefer persisted extracted audio if present in storage, else original media
        rep = session.execute(
            select(MediaRepresentation)
            .where(MediaRepresentation.asset_id == asset.id)
            .order_by(desc(MediaRepresentation.created_at))
        ).scalars().first()

        provider = StorageManager.get_provider()
        tmp_audio = None
        try:
            key = rep.storage_uri if rep else asset.storage_uri
            if not key or not provider.object_exists(key):
                raise HTTPException(status_code=404, detail="Source media or extracted audio not found in storage.")
            ext = os.path.splitext(key)[1] or ".mp3"
            fd, tmp_audio = tempfile.mkstemp(prefix="framora_cap_", suffix=ext)
            os.close(fd)
            with open(tmp_audio, "wb") as f:
                f.write(provider.get_object(key))

            transcript = transcribe_video(tmp_audio, allow_reference_fallback=False)
            segs, align_mode = caption_engine.segment_transcript(
                transcript,
                max_words_per_group=max_words_per_group,
                max_line_chars=max_line_chars,
                max_lines=max_lines,
            )
            serialized = [s.model_dump() for s in segs]
            return {
                "project_id": project_id,
                "status": "ready",
                "provider": provider_name,
                "model_version": transcript.get("model_version") or transcript.get("engine"),
                "checkpoint_hash": transcript.get("checkpoint_hash"),
                "alignment_mode": align_mode,
                "captionSegments": serialized,
            }
        except TranscriptionUnavailableError as tue:
            return {
                "project_id": project_id,
                "status": "awaiting_transcription",
                "provider": provider_name,
                "message": str(tue),
                "captionSegments": [],
            }
        finally:
            if tmp_audio and os.path.exists(tmp_audio):
                try:
                    os.remove(tmp_audio)
                except OSError:
                    pass
    finally:
        session.close()


@app.post("/api/v2/projects/{project_id}/captions/export", tags=["V2 Captions"])
def export_project_subtitles(
    project_id: str,
    req: CaptionExportRequest,
    current_user: User = Depends(get_current_user),
):
    fmt = req.format.strip().lower()
    if fmt not in ("srt", "vtt", "ass"):
        raise HTTPException(status_code=400, detail="Unsupported subtitle format. Choose srt, vtt, or ass.")

    session = get_session()
    try:
        verify_project_ownership(project_id, current_user, session)
        segments = req.captionSegments
        style_cfg = req.captionStyle or {}
        if segments is None:
            latest_pv = session.execute(
                select(ProjectVersion)
                .where(ProjectVersion.project_id == project_id)
                .order_by(desc(ProjectVersion.version_number))
            ).scalars().first()
            snap = (latest_pv.snapshot_json if latest_pv and isinstance(latest_pv.snapshot_json, dict) else {})
            segments = snap.get("captionSegments") or []
            if not style_cfg:
                style_cfg = snap.get("captionStyle") or {}
    finally:
        session.close()

    if not segments:
        raise HTTPException(status_code=400, detail="No caption segments available to export.")

    try:
        normalized = validate_caption_segments_payload(segments)
    except ValueError as ve:
        raise HTTPException(status_code=400, detail=str(ve))

    res_parts = str(req.resolution or "1080x1920").lower().split("x")
    play_res_x = int(res_parts[0]) if len(res_parts) == 2 and res_parts[0].isdigit() else 1080
    play_res_y = int(res_parts[1]) if len(res_parts) == 2 and res_parts[1].isdigit() else 1920

    if fmt == "srt":
        content = generate_srt_from_segments(normalized, style_cfg)
    elif fmt == "vtt":
        content = generate_vtt_from_segments(normalized, style_cfg)
    else:
        content = generate_ass_from_segments(
            normalized,
            style_cfg,
            play_res_x=play_res_x,
            play_res_y=play_res_y,
        )

    try:
        validation = validate_subtitle_content(content, fmt)
    except ValueError as ve:
        raise HTTPException(status_code=500, detail=str(ve))

    export_id = f"sub_{uuid.uuid4().hex[:12]}"
    user_id = str(current_user.id)
    storage_key = f"derived/{user_id}/{project_id}/subtitles/{export_id}.{fmt}"
    mime_map = {"srt": "application/x-subrip; charset=utf-8", "vtt": "text/vtt; charset=utf-8", "ass": "text/x-ssa; charset=utf-8"}

    provider = StorageManager.get_provider()
    provider.put_object(key=storage_key, data=content.encode("utf-8"), content_type=mime_map[fmt])
    if not provider.object_exists(storage_key):
        raise HTTPException(status_code=500, detail="Subtitle export could not be verified in storage.")

    return {
        "export_id": export_id,
        "project_id": project_id,
        "format": fmt,
        "cue_count": validation["cue_count"],
        "validated": validation["valid"],
        "size_bytes": len(content.encode("utf-8")),
        "download_url": f"/api/v2/projects/{project_id}/captions/download/{export_id}?format={fmt}",
    }


@app.get("/api/v2/projects/{project_id}/captions/download/{export_id}", tags=["V2 Captions"])
def download_project_subtitles(
    project_id: str,
    export_id: str,
    format: str = "srt",
    current_user: User = Depends(get_current_user),
):
    fmt = format.strip().lower()
    if fmt not in ("srt", "vtt", "ass") or not re.match(r"^[a-zA-Z0-9_-]{4,64}$", export_id):
        raise HTTPException(status_code=400, detail="Invalid subtitle export identifier or format.")

    session = get_session()
    try:
        verify_project_ownership(project_id, current_user, session)
    finally:
        session.close()

    user_id = str(current_user.id)
    storage_key = f"derived/{user_id}/{project_id}/subtitles/{export_id}.{fmt}"
    provider = StorageManager.get_provider()
    if not provider.object_exists(storage_key):
        raise HTTPException(status_code=404, detail="Subtitle export not found.")

    raw_bytes = provider.get_object(storage_key)
    mime_map = {"srt": "application/x-subrip; charset=utf-8", "vtt": "text/vtt; charset=utf-8", "ass": "text/x-ssa; charset=utf-8"}
    return Response(
        content=raw_bytes,
        media_type=mime_map[fmt],
        headers={"Content-Disposition": f'attachment; filename="framora_captions_{project_id[:8]}.{fmt}"'},
    )


# ============================================================================
# V2 Unified Media Library & Export Center Endpoints (Phase 2I.4)
# ============================================================================

def _format_media_asset_for_user(a: MediaAsset, refs: List[Dict[str, Any]]) -> UserMediaAssetResponse:
    fn = (a.original_filename or "").lower()
    is_img = any(fn.endswith(ext) for ext in [".png", ".jpg", ".jpeg", ".webp", ".svg", ".gif"]) or a.duration_seconds == 0
    is_audio = any(fn.endswith(ext) for ext in [".mp3", ".wav", ".aac", ".m4a", ".flac", ".ogg"]) or (a.width == 0 and a.height == 0 and a.duration_seconds > 0)
    media_type = "image" if is_img else ("audio" if is_audio else "video")

    fb = a.file_size_bytes or 0
    if fb >= 1024 * 1024 * 1024:
        size_str = f"{fb / (1024 * 1024 * 1024):.2f} GB"
    elif fb >= 1024 * 1024:
        size_str = f"{fb / (1024 * 1024):.1f} MB"
    else:
        size_str = f"{max(1, fb // 1024)} KB"

    dur = a.duration_seconds or 0.0
    dur_min = int(dur // 60)
    dur_sec = int(dur % 60)
    dur_str = f"{dur_min:02d}:{dur_sec:02d}"

    stream_url = f"/storage/{a.original_filename}"
    thumb_url = None
    reps_data = []
    if a.representations:
        for r in a.representations:
            rep_dict = {
                "id": r.id,
                "representation_type": r.representation_type,
                "storage_uri": r.storage_uri,
                "file_size_bytes": r.file_size_bytes,
                "checksum_sha256": r.checksum_sha256,
                "codec": r.codec,
                "is_ready": r.is_ready
            }
            reps_data.append(rep_dict)
            if r.representation_type == "thumbnail" and r.storage_uri:
                thumb_url = f"/storage/{os.path.basename(r.storage_uri)}"

    if not thumb_url:
        thumb_url = stream_url

    return UserMediaAssetResponse(
        id=a.id,
        project_id=a.project_id,
        user_id=a.user_id,
        original_filename=a.original_filename,
        content_sha256=a.content_sha256,
        file_size_bytes=a.file_size_bytes,
        duration_seconds=a.duration_seconds,
        width=a.width,
        height=a.height,
        fps_num=a.fps_num,
        fps_den=a.fps_den,
        media_type=media_type,
        indexing_status=a.indexing_status,
        stream_url=stream_url,
        thumbnail_url=thumb_url,
        file_size_formatted=size_str,
        duration_formatted=dur_str,
        created_at=a.created_at,
        referencing_projects=refs,
        representations=reps_data
    )


@app.get("/api/v2/media/assets", response_model=List[UserMediaAssetResponse], tags=["V2 Media Library"])
def list_user_media_library(
    search: Optional[str] = None,
    media_type: Optional[str] = None,
    sort_by: str = "created_at",
    sort_dir: str = "desc",
    current_user: Optional[User] = Depends(get_optional_current_user)
):
    """
    Lists all media assets owned by the authenticated user across projects.
    Supports filtering by media type, search by filename, and multi-field sorting.
    """
    user = current_user if isinstance(current_user, User) else None
    if settings.is_production and not user:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Authentication required.")

    session = get_session()
    try:
        user_id = user.id if user else None
        if not user_id:
            first_u = session.execute(select(User)).scalars().first()
            user_id = first_u.id if first_u else "dev-user"

        assets = MediaAssetRepository.get_user_media_assets(
            session=session,
            user_id=user_id,
            search=search,
            media_type=media_type,
            sort_by=sort_by,
            sort_dir=sort_dir
        )
        result = []
        for a in assets:
            refs = MediaAssetRepository.get_asset_project_references(session, a.id)
            result.append(_format_media_asset_for_user(a, refs))
        return result
    finally:
        session.close()


@app.get("/api/v2/media/assets/{asset_id}", response_model=UserMediaAssetResponse, tags=["V2 Media Library"])
def get_user_media_asset_detail(
    asset_id: str,
    current_user: Optional[User] = Depends(get_optional_current_user)
):
    """Returns single media asset details including active project references."""
    user = current_user if isinstance(current_user, User) else None
    if settings.is_production and not user:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Authentication required.")

    session = get_session()
    try:
        asset = MediaAssetRepository.get_media_asset(session, asset_id)
        if not asset:
            raise HTTPException(status_code=404, detail="Media asset not found.")

        user_id = user.id if user else None
        if user_id:
            owns = (asset.user_id == user_id)
            if not owns:
                p = session.get(Project, asset.project_id)
                if p and p.user_id == user_id:
                    owns = True
            if not owns and not (user and user.is_superuser):
                raise HTTPException(status_code=403, detail="Not authorized to access this asset.")

        refs = MediaAssetRepository.get_asset_project_references(session, asset.id)
        return _format_media_asset_for_user(asset, refs)
    finally:
        session.close()


@app.delete("/api/v2/media/assets/{asset_id}", tags=["V2 Media Library"])
def delete_user_media_asset(
    asset_id: str,
    force: bool = False,
    current_user: Optional[User] = Depends(get_optional_current_user)
):
    """
    Safely soft-deletes a media asset from the user library.
    If the asset is referenced by active project timelines and force=False, returns HTTP 409 Conflict.
    """
    user = current_user if isinstance(current_user, User) else None
    if settings.is_production and not user:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Authentication required.")

    session = get_session()
    try:
        user_id = user.id if user else None
        if not user_id:
            first_u = session.execute(select(User)).scalars().first()
            user_id = first_u.id if first_u else "dev-user"

        success, msg, refs = MediaAssetRepository.safe_delete_media_asset(
            session=session,
            asset_id=asset_id,
            user_id=user_id,
            force=force
        )
        if not success:
            if "referenced" in msg.lower():
                raise HTTPException(
                    status_code=status.HTTP_409_CONFLICT,
                    detail={
                        "message": "Asset is currently referenced by active project timelines.",
                        "referencing_projects": refs
                    }
                )
            elif "not authorized" in msg.lower():
                raise HTTPException(status_code=403, detail=msg)
            else:
                raise HTTPException(status_code=404, detail=msg)

        session.commit()
        return {"status": "deleted", "asset_id": asset_id, "message": msg}
    finally:
        session.close()


@app.post("/api/v2/media/upload", response_model=UserMediaAssetResponse, tags=["V2 Media Library"])
def upload_to_media_library(
    file: UploadFile = File(...),
    project_id: Optional[str] = Form(None),
    current_user: Optional[User] = Depends(get_optional_current_user)
):
    """
    Uploads a media file directly into the authenticated user's Media Library.
    Enforces storage quotas, validates container magic bytes, and creates canonical MediaAsset.
    """
    user = current_user if isinstance(current_user, User) else None
    if settings.is_production and not user:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Authentication required.")

    session = get_session()
    try:
        user_id = user.id if user else None
        if not user_id:
            first_u = session.execute(select(User)).scalars().first()
            user_id = first_u.id if first_u else "dev-user"

        target_project_id = project_id
        if not target_project_id:
            user_p = session.execute(
                select(Project).where(and_(Project.user_id == user_id, Project.deleted_at.is_(None))).order_by(desc(Project.updated_at))
            ).scalars().first()
            if user_p:
                target_project_id = user_p.id
            else:
                default_p = TimelineRepository.create_project(session, title="General Media Library", user_id=user_id)
                target_project_id = default_p.id
                session.commit()
    finally:
        session.close()

    ext = validate_file_metadata(file.filename or "", file.content_type)
    asset_id = str(uuid.uuid4())
    clean_name = sanitize_filename(file.filename or f"asset_{asset_id[:8]}.mp4")
    dest_path = str(safe_resolve_path(Path(UPLOAD_DIR), f"{asset_id}_{clean_name}"))

    total_bytes = 0
    chunk_size = 1024 * 1024
    first_chunk = b""
    try:
        with open(dest_path, "wb") as buffer:
            while True:
                if hasattr(file, "file") and hasattr(file.file, "read"):
                    chunk = file.file.read(chunk_size)
                else:
                    chunk = file.read(chunk_size)
                if not chunk:
                    break
                if not first_chunk:
                    first_chunk = chunk
                total_bytes += len(chunk)
                if total_bytes > MAX_UPLOAD_SIZE_BYTES:
                    buffer.close()
                    if os.path.exists(dest_path):
                        os.remove(dest_path)
                    raise HTTPException(
                        status_code=status.HTTP_413_REQUEST_ENTITY_TOO_LARGE,
                        detail=f"File exceeds maximum allowed size of {MAX_UPLOAD_SIZE_MB}MB."
                    )
                buffer.write(chunk)
    except HTTPException:
        raise
    except Exception as exc:
        if os.path.exists(dest_path):
            os.remove(dest_path)
        raise HTTPException(status_code=500, detail=f"Failed to save upload: {str(exc)}")

    if total_bytes == 0:
        if os.path.exists(dest_path):
            os.remove(dest_path)
        raise HTTPException(status_code=400, detail="Uploaded file is empty (0 bytes).")

    if not validate_container_magic_bytes(first_chunk, ext):
        if os.path.exists(dest_path):
            os.remove(dest_path)
        raise HTTPException(
            status_code=status.HTTP_415_UNSUPPORTED_MEDIA_TYPE,
            detail=f"Uploaded file header does not match valid container structure for '{ext}'."
        )

    if user:
        if user.used_storage_bytes + total_bytes > user.storage_quota_bytes:
            if os.path.exists(dest_path):
                os.remove(dest_path)
            raise HTTPException(
                status_code=status.HTTP_413_REQUEST_ENTITY_TOO_LARGE,
                detail="User storage quota exceeded."
            )

    import hashlib
    h = hashlib.sha256()
    with open(dest_path, "rb") as f:
        while c := f.read(65536):
            h.update(c)
    file_sha256 = h.hexdigest()

    canonical_storage_path = os.path.join(STORAGE_DIR, clean_name)
    if not os.path.exists(canonical_storage_path):
        try:
            shutil.copyfile(dest_path, canonical_storage_path)
        except Exception:
            pass

    width = 1920
    height = 1080
    duration = 15.0
    fn_lower = clean_name.lower()
    if any(fn_lower.endswith(e) for e in [".png", ".jpg", ".jpeg", ".webp", ".svg"]):
        duration = 0.0
    elif any(fn_lower.endswith(e) for e in [".mp3", ".wav", ".aac", ".m4a"]):
        width = 0
        height = 0

    with transactional_session() as s:
        if user:
            AuthService.check_and_update_storage_quota(s, user.id, total_bytes)

        asset = MediaAssetRepository.create_media_asset(
            session=s,
            project_id=target_project_id,
            original_filename=clean_name,
            content_sha256=file_sha256,
            file_size_bytes=total_bytes,
            duration_seconds=duration,
            width=width,
            height=height,
            user_id=user_id
        )

        MediaAssetRepository.add_representation(
            session=s,
            asset_id=asset.id,
            representation_type="source",
            storage_uri=f"/storage/{clean_name}",
            file_size_bytes=total_bytes,
            checksum_sha256=file_sha256,
            width=width,
            height=height,
            is_ready=True
        )

        return _format_media_asset_for_user(asset, [])


@app.get("/api/v2/media/metrics", response_model=StorageMetricsResponse, tags=["V2 Media Library"])
def get_user_media_metrics(
    current_user: Optional[User] = Depends(get_optional_current_user)
):
    """Returns storage metrics and quota telemetry for the authenticated user."""
    user = current_user if isinstance(current_user, User) else None
    if settings.is_production and not user:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Authentication required.")

    session = get_session()
    try:
        user_id = user.id if user else None
        if not user_id:
            first_u = session.execute(select(User)).scalars().first()
            user_id = first_u.id if first_u else "dev-user"

        metrics = MediaAssetRepository.get_user_storage_metrics(session, user_id)
        return StorageMetricsResponse(**metrics)
    finally:
        session.close()


@app.get("/api/v2/exports", response_model=List[ExportJobSummaryResponse], tags=["V2 Export Center"])
def list_user_exports(
    status: Optional[str] = None,
    project_id: Optional[str] = None,
    current_user: Optional[User] = Depends(get_optional_current_user)
):
    """
    Lists all render jobs for the authenticated user with real-time status and telemetry.
    Combines persistent DB records with active in-memory render progress.
    """
    user = current_user if isinstance(current_user, User) else None
    if settings.is_production and not user:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Authentication required.")

    session = get_session()
    try:
        user_id = user.id if user else None
        if not user_id:
            first_u = session.execute(select(User)).scalars().first()
            user_id = first_u.id if first_u else "dev-user"

        db_jobs = RenderJobRepository.list_user_render_jobs(
            session=session,
            user_id=user_id,
            status_filter=status,
            project_id=project_id
        )

        results = []
        seen_ids = set()

        for j in db_jobs:
            seen_ids.add(j.id)
            proj = session.get(Project, j.project_id)
            proj_name = proj.title if proj else "Framora Project"

            live = renders_db.get(j.id)
            cur_status = live["status"] if live else j.status
            cur_prog = live["progress"] if live else j.progress_percent
            cur_stage = live["current_stage"] if live else j.current_stage
            err_msg = live.get("error_message") if live else j.error_message
            actual_size = live.get("actual_size_bytes") if live else j.actual_size_bytes

            cfg = j.render_config or {}
            title = live.get("title") if live else cfg.get("clip_title", "Framora Master")
            ar = live.get("aspect_ratio") if live else cfg.get("aspect_ratio", "9:16")
            res = live.get("resolution") if live else cfg.get("resolution", "1080x1920")
            fps = live.get("fps") if live else cfg.get("fps", 60)
            fmt = live.get("format") if live else cfg.get("format", "mp4")
            dur = live.get("duration") if live else float(cfg.get("duration", 18.5))
            fn = f"{j.id}_{title.replace(' ', '_')}.{fmt}"

            size_formatted = None
            if actual_size:
                size_mb = actual_size / (1024 * 1024)
                size_formatted = f"{size_mb:.1f} MB" if size_mb >= 1.0 else f"{actual_size // 1024} KB"

            results.append(
                ExportJobSummaryResponse(
                    job_id=j.id,
                    project_id=j.project_id,
                    project_name=proj_name,
                    version_id=j.version_id,
                    title=title,
                    filename=fn,
                    status=cur_status,
                    progress=cur_prog,
                    current_stage=cur_stage,
                    aspect_ratio=ar,
                    resolution=res,
                    fps=fps,
                    format=fmt,
                    duration=dur,
                    estimated_size_bytes=int(dur * 14 * 1024 * 1024 // 8),
                    actual_size_bytes=actual_size,
                    actual_size_formatted=size_formatted,
                    thumbnail_url=live.get("thumbnail_url") if live else None,
                    download_url=f"/api/render/download/{j.id}" if cur_status == "completed" else None,
                    error_message=err_msg,
                    created_at=j.created_at,
                    completed_at=j.completed_at
                )
            )

        for r_id, r in renders_db.items():
            if r_id in seen_ids:
                continue
            r_user = r.get("user_id")
            if r_user and r_user != user_id:
                continue

            if status and status.lower() != "all" and r.get("status") != status.lower():
                continue

            r_pid = r.get("project_id", "default")
            p_title = "Framora Project"
            if r_pid and r_pid != "default":
                p_obj = session.get(Project, r_pid)
                if p_obj:
                    p_title = p_obj.title

            fn = f"{r_id}_{r['title'].replace(' ', '_')}.{r.get('format', 'mp4')}"
            results.append(
                ExportJobSummaryResponse(
                    job_id=r_id,
                    project_id=r_pid,
                    project_name=p_title,
                    version_id=None,
                    title=r.get("title", "Framora Master"),
                    filename=fn,
                    status=r.get("status", "queued"),
                    progress=r.get("progress", 0),
                    current_stage=r.get("current_stage", "queued"),
                    aspect_ratio=r.get("aspect_ratio", "9:16"),
                    resolution=r.get("resolution", "1080x1920"),
                    fps=r.get("fps", 60),
                    format=r.get("format", "mp4"),
                    duration=r.get("duration", 18.5),
                    estimated_size_bytes=r.get("estimated_size_bytes"),
                    actual_size_bytes=r.get("actual_size_bytes"),
                    actual_size_formatted=r.get("actual_size_formatted"),
                    thumbnail_url=r.get("thumbnail_url"),
                    download_url=f"/api/render/download/{r_id}" if r.get("status") == "completed" else None,
                    error_message=r.get("error_message"),
                    created_at=datetime.fromtimestamp(r.get("created_at", time.time()), timezone.utc),
                    completed_at=datetime.fromtimestamp(r["completed_at"], timezone.utc) if r.get("completed_at") else None
                )
            )

        return results
    finally:
        session.close()


@app.post("/api/v2/exports/{job_id}/retry", response_model=ExportJobSummaryResponse, tags=["V2 Export Center"])
def retry_export_job(
    job_id: str,
    background_tasks: BackgroundTasks,
    current_user: Optional[User] = Depends(get_optional_current_user)
):
    """Retries a failed or cancelled export job."""
    user = current_user if isinstance(current_user, User) else None
    if settings.is_production and not user:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Authentication required.")

    user_id = user.id if user else None

    if job_id in renders_db:
        r = renders_db[job_id]
        r["status"] = "queued"
        r["progress"] = 0
        r["error_message"] = None
        r["current_stage"] = "queued"
        r["created_at"] = time.time()
        background_tasks.add_task(run_render_pipeline, job_id, {})

    with transactional_session() as s:
        db_job = RenderJobRepository.retry_render_job(s, job_id, user_id=user_id)
        if not db_job and job_id not in renders_db:
            raise HTTPException(status_code=404, detail="Render job not found.")

        if job_id not in renders_db and db_job:
            cfg = db_job.render_config or {}
            renders_db[job_id] = {
                "job_id": job_id,
                "project_id": db_job.project_id,
                "user_id": db_job.user_id,
                "title": cfg.get("clip_title", "Framora Master"),
                "status": "queued",
                "progress": 0,
                "current_stage": "queued",
                "aspect_ratio": cfg.get("aspect_ratio", "9:16"),
                "resolution": cfg.get("resolution", "1080x1920"),
                "fps": cfg.get("fps", 60),
                "format": cfg.get("format", "mp4"),
                "duration": float(cfg.get("duration", 18.5)),
                "created_at": time.time(),
                "logs": []
            }
            background_tasks.add_task(run_render_pipeline, job_id, cfg)

    res = list_user_exports(current_user=current_user)
    for it in res:
        if it.job_id == job_id:
            return it

    raise HTTPException(status_code=404, detail="Render job not found.")


@app.post("/api/v2/exports/{job_id}/cancel", tags=["V2 Export Center"])
def cancel_export_job(
    job_id: str,
    current_user: Optional[User] = Depends(get_optional_current_user)
):
    """Cancels an active or queued export job."""
    user = current_user if isinstance(current_user, User) else None
    if settings.is_production and not user:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Authentication required.")

    user_id = user.id if user else None
    found = False

    if job_id in renders_db:
        r = renders_db[job_id]
        if r.get("status") in ("queued", "processing", "running"):
            r["status"] = "cancelled"
            r["current_stage"] = "cancelled"
            found = True

    with transactional_session() as s:
        db_job = RenderJobRepository.cancel_render_job(s, job_id, user_id=user_id)
        if db_job:
            found = True

    if not found and job_id not in renders_db:
        raise HTTPException(status_code=404, detail="Render job not found.")

    return {"status": "cancelled", "job_id": job_id, "message": "Render job successfully cancelled."}

if __name__ == "__main__":
    import uvicorn
    uvicorn.run("main:app", host="0.0.0.0", port=8000, reload=True)
