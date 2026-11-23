"""
FRAMORA Canonical Pydantic V2 Schemas.
Enforces the three-coordinate timing design:
1. Sequence Integer Frame Coordinates
2. Source Media Stream PTS & Timebases
3. Continuous Rational Seconds & Audio Sample Bounds
"""

from typing import List, Optional, Literal, Dict, Any
from pydantic import BaseModel, Field, model_validator
from datetime import datetime


# ============================================================================
# 1. RATIONAL TIMING & COORDINATE SCHEMAS
# ============================================================================

class RationalFrameRate(BaseModel):
    numerator: int = Field(gt=0, description="Frame rate numerator e.g. 30000 for 29.97 FPS")
    denominator: int = Field(gt=0, description="Frame rate denominator e.g. 1001 for 29.97 FPS")

    @property
    def fps_float(self) -> float:
        return self.numerator / self.denominator

    @classmethod
    def from_fps_enum(cls, fps_name: str) -> "RationalFrameRate":
        rates = {
            "23.976": cls(numerator=24000, denominator=1001),
            "24": cls(numerator=24, denominator=1),
            "25": cls(numerator=25, denominator=1),
            "29.97": cls(numerator=30000, denominator=1001),
            "30": cls(numerator=30, denominator=1),
            "59.94": cls(numerator=60000, denominator=1001),
            "60": cls(numerator=60, denominator=1),
        }
        return rates.get(fps_name, cls(numerator=30, denominator=1))


class SourceTimebase(BaseModel):
    numerator: int = Field(gt=0, default=1)
    denominator: int = Field(gt=0, default=90000)


# ============================================================================
# 2. CANONICAL TIMELINE SCHEMAS
# ============================================================================

class TransformProperties(BaseModel):
    pan_x: float = 0.0
    pan_y: float = 0.0
    scale: float = 1.0
    rotation_deg: float = 0.0
    opacity: float = 1.0
    blend_mode: str = "source-over"


class ClipSchema(BaseModel):
    id: str
    track_id: str
    asset_id: Optional[str] = None
    name: str
    # Sequence frame coordinate
    timeline_start_frame: int = Field(ge=0)
    timeline_duration_frames: int = Field(gt=0)
    # Source media stream coordinate
    source_in_pts: int = Field(ge=0, default=0)
    source_out_pts: int = Field(ge=0, default=0)
    source_stream_timebase_num: int = Field(gt=0, default=1)
    source_stream_timebase_den: int = Field(gt=0, default=90000)
    # Speed multiplier (rational)
    speed_rational_num: int = Field(gt=0, default=1)
    speed_rational_den: int = Field(gt=0, default=1)
    # Visual & Audio
    transform: TransformProperties = Field(default_factory=TransformProperties)
    volume_db: float = 0.0
    fade_in_frames: int = 0
    fade_out_frames: int = 0
    style_payload: Optional[Dict[str, Any]] = None

    @property
    def timeline_end_frame(self) -> int:
        return self.timeline_start_frame + self.timeline_duration_frames


class TrackSchema(BaseModel):
    id: str
    track_identifier: str # 'V1', 'V2', 'A1', 'A2', 'CC1', 'G1'
    track_type: Literal["exclusive_video", "overlay_video", "audio", "caption", "graphics"]
    z_index: int = 0
    is_muted: bool = False
    is_locked: bool = False
    volume_db: float = 0.0
    pan: float = 0.0
    clips: List[ClipSchema] = Field(default_factory=list)


class SequenceSnapshot(BaseModel):
    id: str
    project_id: str
    version_number: int
    name: str = "Master Sequence"
    fps_numerator: int = 30
    fps_denominator: int = 1
    width: int = 1080
    height: int = 1920
    sample_rate: int = 48000
    duration_frames: int = 0
    tracks: List[TrackSchema] = Field(default_factory=list)

    @property
    def fps_rational(self) -> RationalFrameRate:
        return RationalFrameRate(numerator=self.fps_numerator, denominator=self.fps_denominator)

    @property
    def duration_seconds(self) -> float:
        return (self.duration_frames * self.fps_denominator) / self.fps_numerator


# ============================================================================
# 3. OPERATION & MUTATION SCHEMAS
# ============================================================================

class TimelineOperationSchema(BaseModel):
    operation_id: str
    type: Literal[
        "split_clip", "trim_clip", "move_clip", "delete_clip",
        "insert_clip", "set_transform", "set_audio_volume", "ripple_trim"
    ]
    target_entity_id: str
    parameters: Dict[str, Any]
    inverse_parameters: Dict[str, Any]
    origin: Literal["user", "ai_orchestrator"] = "user"


class OperationBatchRequest(BaseModel):
    client_mutation_id: str
    base_version: int
    operations: List[TimelineOperationSchema]


class OperationBatchResponse(BaseModel):
    status: Literal["applied", "rebased", "conflict"]
    applied_version: int
    operations_count: int
    applied_at: datetime
    sequence_snapshot: Optional[SequenceSnapshot] = None
    conflict_reason: Optional[str] = None


# ============================================================================
# 4. ENTITY API RESPONSES
# ============================================================================

class ProjectCreateRequest(BaseModel):
    title: str = Field(min_length=1, max_length=255)
    fps_numerator: int = 30
    fps_denominator: int = 1
    width: int = 1080
    height: int = 1920


class ProjectUpdateRequest(BaseModel):
    title: str = Field(min_length=1, max_length=255)


class ProjectResponse(BaseModel):
    id: str
    title: str
    current_version_number: int
    created_at: datetime
    updated_at: datetime
    sequence: Optional[SequenceSnapshot] = None


class MediaAssetResponse(BaseModel):
    id: str
    project_id: str
    original_filename: str
    content_sha256: str
    file_size_bytes: int
    duration_seconds: float
    width: int
    height: int
    fps_num: int
    fps_den: int
    indexing_status: str
    created_at: datetime
    representations: List[Dict[str, Any]] = Field(default_factory=list)


class UserMediaAssetResponse(BaseModel):
    id: str
    project_id: str
    user_id: Optional[str] = None
    original_filename: str
    content_sha256: str
    file_size_bytes: int
    duration_seconds: float
    width: int
    height: int
    fps_num: int
    fps_den: int
    media_type: str = "video"  # "video" | "audio" | "image"
    indexing_status: str
    stream_url: Optional[str] = None
    thumbnail_url: Optional[str] = None
    file_size_formatted: str
    duration_formatted: str
    created_at: datetime
    referencing_projects: List[Dict[str, Any]] = Field(default_factory=list)
    representations: List[Dict[str, Any]] = Field(default_factory=list)


class StorageMetricsResponse(BaseModel):
    quota_bytes: int
    total_used_bytes: int
    available_bytes: int
    usage_percent: float
    asset_count: int
    asset_storage_bytes: int
    render_count: int
    render_storage_bytes: int


class ExportJobSummaryResponse(BaseModel):
    job_id: str
    project_id: str
    project_name: str
    version_id: Optional[str] = None
    title: str
    filename: str
    status: str
    progress: int
    current_stage: str
    aspect_ratio: str
    resolution: str
    fps: int
    format: str
    duration: float
    estimated_size_bytes: Optional[int] = None
    actual_size_bytes: Optional[int] = None
    actual_size_formatted: Optional[str] = None
    thumbnail_url: Optional[str] = None
    download_url: Optional[str] = None
    error_message: Optional[str] = None
    created_at: datetime
    completed_at: Optional[datetime] = None


class RenderJobResponse(BaseModel):
    id: str
    project_id: str
    version_id: str
    status: str
    progress_percent: int
    current_stage: str
    output_uri: Optional[str] = None
    actual_size_bytes: Optional[int] = None
    error_message: Optional[str] = None
    warnings: List[str] = Field(default_factory=list)
    created_at: datetime
    completed_at: Optional[datetime] = None


# ============================================================================
# 5. VERSIONING, TIMELINE SAVE/LOAD & ASSET SCHEMAS
# ============================================================================

class ProjectVersionSummary(BaseModel):
    id: str
    project_id: str
    version_number: int
    parent_version_id: Optional[str] = None
    created_by: str
    change_summary: str
    created_at: datetime


class TimelineSaveRequest(BaseModel):
    snapshot: SequenceSnapshot
    change_summary: str = Field(default="User saved timeline changes", min_length=1)
    created_by: str = Field(default="user", max_length=50)


class VersionRestoreResponse(BaseModel):
    status: str = "restored"
    restored_from_version: int
    new_version_number: int
    new_version_id: str
    sequence: SequenceSnapshot


class MediaAssetCreateRequest(BaseModel):
    original_filename: str = Field(min_length=1, max_length=512)
    content_sha256: str = Field(min_length=64, max_length=64)
    file_size_bytes: int = Field(gt=0)
    duration_seconds: float = Field(ge=0.0)
    width: int = Field(default=1920, gt=0)
    height: int = Field(default=1080, gt=0)
    fps_num: int = Field(default=30, gt=0)
    fps_den: int = Field(default=1, gt=0)
    video_stream_timebase_num: int = Field(default=1, gt=0)
    video_stream_timebase_den: int = Field(default=90000, gt=0)
    audio_stream_timebase_num: Optional[int] = Field(default=1, gt=0)
    audio_stream_timebase_den: Optional[int] = Field(default=48000, gt=0)
    audio_sample_rate: Optional[int] = Field(default=48000, gt=0)
    audio_channels: Optional[int] = Field(default=2, ge=1)
    has_alpha: bool = False


class MediaRepresentationCreateRequest(BaseModel):
    representation_type: str = Field(min_length=1, max_length=32)
    storage_uri: str = Field(min_length=1)
    file_size_bytes: int = Field(gt=0)
    checksum_sha256: str = Field(min_length=64, max_length=64)
    width: Optional[int] = None
    height: Optional[int] = None
    codec: str = "h264"
    is_ready: bool = True


class TranscriptWordSchema(BaseModel):
    id: Optional[str] = None
    word: str
    cleaned_word: Optional[str] = None
    start_audio_pts: int = Field(ge=0)
    end_audio_pts: int = Field(ge=0)
    audio_timebase_num: int = Field(default=1, gt=0)
    audio_timebase_den: int = Field(default=48000, gt=0)
    confidence: float = Field(default=1.0, ge=0.0, le=1.0)
    speaker_id: str = "SPEAKER_00"


class TranscriptWordsBatchRequest(BaseModel):
    words: List[TranscriptWordSchema]


class TranscriptSearchResult(BaseModel):
    asset_id: str
    word: str
    cleaned_word: str
    start_audio_pts: int
    end_audio_pts: int
    start_seconds: float
    end_seconds: float
    confidence: float
    speaker_id: str


class MediaJobResponse(BaseModel):
    id: str
    project_id: str
    asset_id: str
    job_type: str = "ingest_pipeline"
    status: str
    progress_percent: int
    current_stage: str
    celery_task_id: Optional[str] = None
    error_message: Optional[str] = None
    retry_count: int = 0
    max_retries: int = 3
    logs: List[Dict[str, Any]] = Field(default_factory=list)
    result: Optional[Dict[str, Any]] = None
    created_at: datetime
    updated_at: datetime
    completed_at: Optional[datetime] = None


class MediaJobSubmitResponse(BaseModel):
    job_id: str
    project_id: str
    asset_id: str
    status: str
    message: str


class WorkerHealthResponse(BaseModel):
    status: str
    broker_url: str
    redis_connected: bool
    eager_mode: bool
    active_workers: int
    task_queues: List[str]
    timestamp: float


