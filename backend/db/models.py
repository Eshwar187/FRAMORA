"""
FRAMORA Canonical SQLAlchemy 2.0 Database Models.
Implements complete entity relationships, composite keys, immutable versioning,
and source-stream timebases according to the architecture specification.
"""

import uuid
from datetime import datetime, timezone
from typing import List, Optional, Any
from sqlalchemy import (
    Column,
    String,
    Integer,
    BigInteger,
    Float,
    Boolean,
    DateTime,
    ForeignKey,
    UniqueConstraint,
    CheckConstraint,
    Index,
    Text,
    JSON
)
from sqlalchemy.orm import relationship, Mapped, mapped_column
try:
    from .config import Base
except ImportError:
    from config import Base

def generate_uuid() -> str:
    return str(uuid.uuid4())

def utc_now() -> datetime:
    return datetime.now(timezone.utc)


# ============================================================================
# 0. IDENTITY, AUTHENTICATION & ACCESS CONTROL (PHASE 2H)
# ============================================================================

class User(Base):
    """
    Authoritative user model for identity, access control, and storage quotas.
    """
    __tablename__ = "users"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=generate_uuid)
    email: Mapped[str] = mapped_column(String(255), unique=True, index=True, nullable=False)
    hashed_password: Mapped[str] = mapped_column(String(255), nullable=False)
    full_name: Mapped[Optional[str]] = mapped_column(String(255), nullable=True)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    is_superuser: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    role: Mapped[str] = mapped_column(String(32), default="user", nullable=False)  # 'owner', 'admin', 'user'
    is_suspended: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    suspended_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
    suspension_reason: Mapped[Optional[str]] = mapped_column(String(255), nullable=True)
    storage_quota_bytes: Mapped[int] = mapped_column(BigInteger, default=524288000, nullable=False)  # 500 MB
    used_storage_bytes: Mapped[int] = mapped_column(BigInteger, default=0, nullable=False)
    preferences_json: Mapped[Optional[dict]] = mapped_column(JSON, nullable=True, default=dict)
    password_changed_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
    deleted_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now, nullable=False)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now, onupdate=utc_now, nullable=False)

    # Relationships
    projects: Mapped[List["Project"]] = relationship("Project", back_populates="owner", cascade="all, delete-orphan")
    revoked_tokens: Mapped[List["TokenRevocation"]] = relationship("TokenRevocation", back_populates="user", cascade="all, delete-orphan")
    refresh_tokens: Mapped[List["RefreshToken"]] = relationship("RefreshToken", back_populates="user", cascade="all, delete-orphan")


class TokenRevocation(Base):
    """
    Tracks invalidated JWT access and refresh tokens upon logout or revocation.
    """
    __tablename__ = "token_revocations"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=generate_uuid)
    jti: Mapped[str] = mapped_column(String(64), unique=True, index=True, nullable=False)
    token_type: Mapped[str] = mapped_column(String(16), nullable=False)  # "access" or "refresh"
    user_id: Mapped[str] = mapped_column(String(36), ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    expires_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    revoked_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now, nullable=False)

    user: Mapped["User"] = relationship("User", back_populates="revoked_tokens")


class RefreshToken(Base):
    """
    Stateful refresh token entity for rotation, token family tracking,
    and automatic replay attack revocation.
    """
    __tablename__ = "refresh_tokens"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=generate_uuid)
    jti: Mapped[str] = mapped_column(String(64), unique=True, index=True, nullable=False)
    family_id: Mapped[str] = mapped_column(String(64), index=True, nullable=False)
    user_id: Mapped[str] = mapped_column(String(36), ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    is_revoked: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    is_used: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    expires_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now, nullable=False)
    rotated_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
    replaced_by_jti: Mapped[Optional[str]] = mapped_column(String(64), nullable=True)

    user: Mapped["User"] = relationship("User", back_populates="refresh_tokens")


# ============================================================================
# 1. TENANCY, PROJECTS & IMMUTABLE VERSIONS
# ============================================================================

class Project(Base):
    __tablename__ = "projects"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=generate_uuid)
    user_id: Mapped[Optional[str]] = mapped_column(String(36), ForeignKey("users.id", ondelete="SET NULL"), nullable=True, index=True)
    title: Mapped[str] = mapped_column(String(255), nullable=False)
    current_version_number: Mapped[int] = mapped_column(Integer, nullable=False, default=1)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now, nullable=False)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now, onupdate=utc_now, nullable=False)
    deleted_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)

    # Relationships
    owner: Mapped[Optional["User"]] = relationship("User", back_populates="projects")
    versions: Mapped[List["ProjectVersion"]] = relationship(
        "ProjectVersion",
        back_populates="project",
        cascade="all, delete-orphan",
        order_by="ProjectVersion.version_number.desc()"
    )
    assets: Mapped[List["MediaAsset"]] = relationship(
        "MediaAsset",
        back_populates="project",
        cascade="all, delete-orphan"
    )
    render_jobs: Mapped[List["RenderJob"]] = relationship(
        "RenderJob",
        back_populates="project",
        cascade="all, delete-orphan"
    )


class ProjectVersion(Base):
    """
    Append-only immutable ledger of project state.
    Once committed, snapshot_json is frozen and never mutated.
    """
    __tablename__ = "project_versions"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=generate_uuid)
    project_id: Mapped[str] = mapped_column(String(36), ForeignKey("projects.id", ondelete="CASCADE"), nullable=False)
    version_number: Mapped[int] = mapped_column(Integer, nullable=False)
    parent_version_id: Mapped[Optional[str]] = mapped_column(String(36), nullable=True)
    created_by: Mapped[str] = mapped_column(String(50), nullable=False, default="user") # 'user', 'ai_orchestrator', 'checkpoint_restore'
    change_summary: Mapped[str] = mapped_column(Text, nullable=False)
    snapshot_json: Mapped[dict] = mapped_column(JSON, nullable=False) # Complete canonical sequence tree
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now, nullable=False)

    __table_args__ = (
        UniqueConstraint("project_id", "version_number", name="uq_project_version_number"),
        UniqueConstraint("project_id", "id", name="uq_project_version_composite"),
        Index("idx_project_versions_lookup", "project_id", "version_number"),
    )

    project: Mapped["Project"] = relationship("Project", back_populates="versions")
    sequence: Mapped[Optional["Sequence"]] = relationship(
        "Sequence",
        back_populates="version",
        uselist=False,
        cascade="all, delete-orphan"
    )


class Sequence(Base):
    """
    Represents the active timeline configuration associated with a project version.
    """
    __tablename__ = "sequences"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=generate_uuid)
    project_id: Mapped[str] = mapped_column(String(36), ForeignKey("projects.id", ondelete="CASCADE"), nullable=False)
    version_id: Mapped[str] = mapped_column(String(36), ForeignKey("project_versions.id", ondelete="CASCADE"), nullable=False, unique=True)
    name: Mapped[str] = mapped_column(String(255), nullable=False, default="Master Sequence")
    fps_numerator: Mapped[int] = mapped_column(Integer, nullable=False, default=30)
    fps_denominator: Mapped[int] = mapped_column(Integer, nullable=False, default=1)
    width: Mapped[int] = mapped_column(Integer, nullable=False, default=1080)
    height: Mapped[int] = mapped_column(Integer, nullable=False, default=1920)
    sample_rate: Mapped[int] = mapped_column(Integer, nullable=False, default=48000)
    duration_frames: Mapped[int] = mapped_column(BigInteger, nullable=False, default=0)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now, nullable=False)

    __table_args__ = (
        UniqueConstraint("project_id", "version_id", "id", name="uq_sequence_composite"),
    )

    version: Mapped["ProjectVersion"] = relationship("ProjectVersion", back_populates="sequence")
    tracks: Mapped[List["Track"]] = relationship(
        "Track",
        back_populates="sequence",
        cascade="all, delete-orphan",
        order_by="Track.z_index.asc()"
    )


class Track(Base):
    """
    Specialized timeline lanes (exclusive video, overlay, audio, captions, graphics).
    """
    __tablename__ = "tracks"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=generate_uuid)
    sequence_id: Mapped[str] = mapped_column(String(36), ForeignKey("sequences.id", ondelete="CASCADE"), nullable=False)
    track_identifier: Mapped[str] = mapped_column(String(16), nullable=False) # 'V1', 'V2', 'A1', 'A2', 'CC1', 'G1'
    track_type: Mapped[str] = mapped_column(String(32), nullable=False) # 'exclusive_video', 'overlay_video', 'audio', 'caption', 'graphics'
    z_index: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    is_muted: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    is_locked: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    volume_db: Mapped[float] = mapped_column(Float, nullable=False, default=0.0)
    pan: Mapped[float] = mapped_column(Float, nullable=False, default=0.0) # -1.0 (Left) to +1.0 (Right)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now, nullable=False)

    __table_args__ = (
        UniqueConstraint("sequence_id", "track_identifier", name="uq_sequence_track"),
        UniqueConstraint("id", "sequence_id", name="uq_track_composite"),
    )

    sequence: Mapped["Sequence"] = relationship("Sequence", back_populates="tracks")
    clips: Mapped[List["Clip"]] = relationship(
        "Clip",
        back_populates="track",
        cascade="all, delete-orphan",
        order_by="Clip.timeline_start_frame.asc()"
    )
    transitions: Mapped[List["Transition"]] = relationship(
        "Transition",
        back_populates="track",
        cascade="all, delete-orphan"
    )


# ============================================================================
# 2. MEDIA ASSETS & INTELLIGENCE CACHE
# ============================================================================

class MediaAnalysisCache(Base):
    """
    Tenant-neutral cache for computationally expensive intelligence
    (Whisper transcripts, diarization clustering, visual embeddings).
    Keyed exclusively by content hash + model fingerprint.
    """
    __tablename__ = "media_analysis_cache"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=generate_uuid)
    content_sha256: Mapped[str] = mapped_column(String(64), nullable=False)
    analysis_type: Mapped[str] = mapped_column(String(64), nullable=False) # 'transcript_whisper', 'diarization_clustering', 'visual_clip'
    model_fingerprint: Mapped[str] = mapped_column(String(128), nullable=False)
    data_payload: Mapped[dict] = mapped_column(JSON, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now, nullable=False)
    last_accessed_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now, nullable=False)

    __table_args__ = (
        UniqueConstraint("content_sha256", "analysis_type", "model_fingerprint", name="uq_media_analysis"),
        Index("idx_analysis_cache_lookup", "content_sha256", "analysis_type"),
    )


class MediaAsset(Base):
    """
    Authoritative media asset belonging to a project.
    Stores stream-specific native timebases and format properties.
    """
    __tablename__ = "media_assets"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=generate_uuid)
    project_id: Mapped[str] = mapped_column(String(36), ForeignKey("projects.id", ondelete="CASCADE"), nullable=False)
    user_id: Mapped[Optional[str]] = mapped_column(String(36), ForeignKey("users.id", ondelete="SET NULL"), nullable=True, index=True)
    original_filename: Mapped[str] = mapped_column(String(512), nullable=False)
    content_sha256: Mapped[str] = mapped_column(String(64), nullable=False)
    file_size_bytes: Mapped[int] = mapped_column(BigInteger, nullable=False)
    duration_seconds: Mapped[float] = mapped_column(Float, nullable=False)
    # Stream-specific native timebase
    video_stream_timebase_num: Mapped[int] = mapped_column(Integer, nullable=False, default=1)
    video_stream_timebase_den: Mapped[int] = mapped_column(Integer, nullable=False, default=90000)
    audio_stream_timebase_num: Mapped[Optional[int]] = mapped_column(Integer, nullable=True, default=1)
    audio_stream_timebase_den: Mapped[Optional[int]] = mapped_column(Integer, nullable=True, default=48000)
    audio_sample_rate: Mapped[Optional[int]] = mapped_column(Integer, nullable=True, default=48000)
    audio_channels: Mapped[Optional[int]] = mapped_column(Integer, nullable=True, default=2)
    width: Mapped[int] = mapped_column(Integer, nullable=False, default=1920)
    height: Mapped[int] = mapped_column(Integer, nullable=False, default=1080)
    fps_num: Mapped[int] = mapped_column(Integer, nullable=False, default=30)
    fps_den: Mapped[int] = mapped_column(Integer, nullable=False, default=1)
    has_alpha: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    indexing_status: Mapped[str] = mapped_column(String(32), nullable=False, default="pending")
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now, nullable=False)
    deleted_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)

    __table_args__ = (
        Index("idx_media_assets_project", "project_id"),
        Index("idx_media_assets_hash", "content_sha256"),
    )

    project: Mapped["Project"] = relationship("Project", back_populates="assets")
    representations: Mapped[List["MediaRepresentation"]] = relationship(
        "MediaRepresentation",
        back_populates="asset",
        cascade="all, delete-orphan"
    )
    segments: Mapped[List["MediaSegment"]] = relationship(
        "MediaSegment",
        back_populates="asset",
        cascade="all, delete-orphan"
    )
    words: Mapped[List["TranscriptWord"]] = relationship(
        "TranscriptWord",
        back_populates="asset",
        cascade="all, delete-orphan"
    )


class AssetAnalysisLink(Base):
    """
    Associates a tenant media asset with shared cached analysis
    without violating tenant isolation boundaries.
    """
    __tablename__ = "asset_analysis_links"

    asset_id: Mapped[str] = mapped_column(String(36), ForeignKey("media_assets.id", ondelete="CASCADE"), primary_key=True)
    analysis_cache_id: Mapped[str] = mapped_column(String(36), ForeignKey("media_analysis_cache.id", ondelete="RESTRICT"), primary_key=True)
    linked_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now, nullable=False)


class MediaRepresentation(Base):
    """
    Distinct representations for a media asset: original master, editing proxy (540p CFR),
    extracted audio stem, audio waveform peaks, and poster thumbnail.
    """
    __tablename__ = "media_representations"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=generate_uuid)
    asset_id: Mapped[str] = mapped_column(String(36), ForeignKey("media_assets.id", ondelete="CASCADE"), nullable=False)
    representation_type: Mapped[str] = mapped_column(String(32), nullable=False) # 'original', 'proxy_540p', 'proxy_360p', 'audio_wav', 'waveform', 'thumbnail'
    storage_uri: Mapped[str] = mapped_column(Text, nullable=False)
    file_size_bytes: Mapped[int] = mapped_column(BigInteger, nullable=False)
    checksum_sha256: Mapped[str] = mapped_column(String(64), nullable=False)
    width: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)
    height: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)
    codec: Mapped[str] = mapped_column(String(32), nullable=False, default="h264")
    is_ready: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now, nullable=False)

    __table_args__ = (
        UniqueConstraint("asset_id", "representation_type", name="uq_asset_representation"),
    )

    asset: Mapped["MediaAsset"] = relationship("MediaAsset", back_populates="representations")


# ============================================================================
# 3. SOURCE-STREAM INTELLIGENCE (SEGMENTS, EMBEDDINGS & WORDS)
# ============================================================================

class MediaSegment(Base):
    """
    Source-time segmented intelligence (speech phrase, scene boundary, speaker turn).
    All timestamps are anchored in source stream PTS, completely independent of project frames.
    """
    __tablename__ = "media_segments"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=generate_uuid)
    asset_id: Mapped[str] = mapped_column(String(36), ForeignKey("media_assets.id", ondelete="CASCADE"), nullable=False)
    segment_type: Mapped[str] = mapped_column(String(32), nullable=False) # 'speech_phrase', 'visual_scene', 'speaker_turn'
    start_pts: Mapped[int] = mapped_column(BigInteger, nullable=False)
    end_pts: Mapped[int] = mapped_column(BigInteger, nullable=False)
    timebase_num: Mapped[int] = mapped_column(Integer, nullable=False)
    timebase_den: Mapped[int] = mapped_column(Integer, nullable=False)
    speaker_id: Mapped[str] = mapped_column(String(64), nullable=False, default="SPEAKER_00")
    transcript_text: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    thumbnail_path: Mapped[Optional[str]] = mapped_column(String(512), nullable=True)
    visual_description: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    visual_tags: Mapped[Optional[List[str]]] = mapped_column(JSON, nullable=True)
    motion_score: Mapped[Optional[float]] = mapped_column(Float, nullable=True, default=0.0)
    confidence_score: Mapped[Optional[float]] = mapped_column(Float, nullable=True, default=1.0)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now, nullable=False)

    __table_args__ = (
        Index("idx_media_segments_pts", "asset_id", "start_pts", "end_pts"),
    )

    asset: Mapped["MediaAsset"] = relationship("MediaAsset", back_populates="segments")
    words: Mapped[List["TranscriptWord"]] = relationship("TranscriptWord", back_populates="segment", cascade="all, delete-orphan")
    visual_embeddings: Mapped[List["VisualSceneEmbedding"]] = relationship("VisualSceneEmbedding", back_populates="segment", cascade="all, delete-orphan")
    text_embeddings: Mapped[List["TranscriptTextEmbedding"]] = relationship("TranscriptTextEmbedding", back_populates="segment", cascade="all, delete-orphan")


class VisualSceneEmbedding(Base):
    """
    Visual scene vector embeddings (e.g. CLIP ViT-B/32, 512 dimensions).
    Stored in a dedicated table to avoid mixed-dimension vector union issues.
    """
    __tablename__ = "visual_scene_embeddings"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=generate_uuid)
    segment_id: Mapped[str] = mapped_column(String(36), ForeignKey("media_segments.id", ondelete="CASCADE"), nullable=False)
    keyframe_pts: Mapped[int] = mapped_column(BigInteger, nullable=False)
    embedding: Mapped[List[float]] = mapped_column(JSON, nullable=False) # Array of 512 floats (maps to VECTOR(512) in PG)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now, nullable=False)

    segment: Mapped["MediaSegment"] = relationship("MediaSegment", back_populates="visual_embeddings")


class TranscriptTextEmbedding(Base):
    """
    Transcript semantic text embeddings (e.g. all-MiniLM-L6-v2, 384 dimensions).
    """
    __tablename__ = "transcript_text_embeddings"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=generate_uuid)
    segment_id: Mapped[str] = mapped_column(String(36), ForeignKey("media_segments.id", ondelete="CASCADE"), nullable=False)
    embedding: Mapped[List[float]] = mapped_column(JSON, nullable=False) # Array of 384 floats (maps to VECTOR(384) in PG)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now, nullable=False)

    segment: Mapped["MediaSegment"] = relationship("MediaSegment", back_populates="text_embeddings")


class TranscriptWord(Base):
    """
    Searchable word tokens anchored directly in source audio stream PTS.
    """
    __tablename__ = "transcript_words"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=generate_uuid)
    asset_id: Mapped[str] = mapped_column(String(36), ForeignKey("media_assets.id", ondelete="CASCADE"), nullable=False)
    segment_id: Mapped[Optional[str]] = mapped_column(String(36), ForeignKey("media_segments.id", ondelete="CASCADE"), nullable=True)
    word: Mapped[str] = mapped_column(String(128), nullable=False)
    cleaned_word: Mapped[str] = mapped_column(String(128), nullable=False)
    start_audio_pts: Mapped[int] = mapped_column(BigInteger, nullable=False)
    end_audio_pts: Mapped[int] = mapped_column(BigInteger, nullable=False)
    audio_timebase_num: Mapped[int] = mapped_column(Integer, nullable=False, default=1)
    audio_timebase_den: Mapped[int] = mapped_column(Integer, nullable=False, default=48000)
    confidence: Mapped[float] = mapped_column(Float, nullable=False, default=1.0)
    speaker_id: Mapped[str] = mapped_column(String(64), nullable=False, default="SPEAKER_00")

    __table_args__ = (
        Index("idx_transcript_words_search", "asset_id", "cleaned_word"),
        Index("idx_transcript_words_pts", "asset_id", "start_audio_pts", "end_audio_pts"),
    )

    asset: Mapped["MediaAsset"] = relationship("MediaAsset", back_populates="words")
    segment: Mapped[Optional["MediaSegment"]] = relationship("MediaSegment", back_populates="words")


# ============================================================================
# 4. CLIPS & CONSTRAINED TRANSITIONS
# ============================================================================

class Clip(Base):
    """
    Non-destructive clip placement on a sequence track.
    Combines sequence integer frame coordinates with source media PTS bounds.
    """
    __tablename__ = "clips"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=generate_uuid)
    track_id: Mapped[str] = mapped_column(String(36), ForeignKey("tracks.id", ondelete="CASCADE"), nullable=False)
    asset_id: Mapped[Optional[str]] = mapped_column(String(36), ForeignKey("media_assets.id", ondelete="RESTRICT"), nullable=True)
    name: Mapped[str] = mapped_column(String(255), nullable=False)
    # Timeline Sequence Placement (Integer frame coordinates)
    timeline_start_frame: Mapped[int] = mapped_column(BigInteger, nullable=False)
    timeline_duration_frames: Mapped[int] = mapped_column(BigInteger, nullable=False)
    # Source Stream Placement (Integer PTS units on asset stream timebase)
    source_in_pts: Mapped[int] = mapped_column(BigInteger, nullable=False, default=0)
    source_out_pts: Mapped[int] = mapped_column(BigInteger, nullable=False, default=0)
    source_stream_timebase_num: Mapped[int] = mapped_column(Integer, nullable=False, default=1)
    source_stream_timebase_den: Mapped[int] = mapped_column(Integer, nullable=False, default=90000)
    # Rational Playback Speed
    speed_rational_num: Mapped[int] = mapped_column(Integer, nullable=False, default=1)
    speed_rational_den: Mapped[int] = mapped_column(Integer, nullable=False, default=1)
    # Transform & Compositing
    transform_pan_x: Mapped[float] = mapped_column(Float, nullable=False, default=0.0)
    transform_pan_y: Mapped[float] = mapped_column(Float, nullable=False, default=0.0)
    transform_scale: Mapped[float] = mapped_column(Float, nullable=False, default=1.0)
    transform_rotation_deg: Mapped[float] = mapped_column(Float, nullable=False, default=0.0)
    opacity: Mapped[float] = mapped_column(Float, nullable=False, default=1.0)
    blend_mode: Mapped[str] = mapped_column(String(32), nullable=False, default="source-over")
    # Audio Properties
    volume_db: Mapped[float] = mapped_column(Float, nullable=False, default=0.0)
    fade_in_frames: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    fade_out_frames: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    # Dynamic styling / caption payload
    style_payload: Mapped[Optional[dict]] = mapped_column(JSON, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now, nullable=False)

    __table_args__ = (
        CheckConstraint("timeline_duration_frames > 0", name="chk_positive_duration"),
        UniqueConstraint("track_id", "id", name="uq_clip_track_composite"),
        Index("idx_clips_track_timeline", "track_id", "timeline_start_frame"),
    )

    track: Mapped["Track"] = relationship("Track", back_populates="clips")
    asset: Mapped[Optional["MediaAsset"]] = relationship("MediaAsset")


class Transition(Base):
    """
    First-class transition connecting two adjacent clips on the same track.
    """
    __tablename__ = "transitions"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=generate_uuid)
    track_id: Mapped[str] = mapped_column(String(36), ForeignKey("tracks.id", ondelete="CASCADE"), nullable=False)
    outgoing_clip_id: Mapped[str] = mapped_column(String(36), nullable=False)
    incoming_clip_id: Mapped[str] = mapped_column(String(36), nullable=False)
    transition_type: Mapped[str] = mapped_column(String(64), nullable=False, default="crossfade") # 'crossfade', 'dip_to_black', 'wipe_left'
    duration_frames: Mapped[int] = mapped_column(Integer, nullable=False)
    alignment: Mapped[str] = mapped_column(String(32), nullable=False, default="centered") # 'centered', 'start_on_cut', 'end_on_cut'
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now, nullable=False)

    __table_args__ = (
        UniqueConstraint("outgoing_clip_id", "incoming_clip_id", name="uq_adjacent_transition"),
    )

    track: Mapped["Track"] = relationship("Track", back_populates="transitions")


# ============================================================================
# 5. OPERATIONS, LOGS, UPLOADS & RENDER JOBS
# ============================================================================

class TimelineOperation(Base):
    """
    Auditable log of atomic operations and their exact mathematical inverses.
    """
    __tablename__ = "timeline_operations"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=generate_uuid)
    project_id: Mapped[str] = mapped_column(String(36), ForeignKey("projects.id", ondelete="CASCADE"), nullable=False)
    version_id: Mapped[str] = mapped_column(String(36), ForeignKey("project_versions.id", ondelete="CASCADE"), nullable=False)
    sequence_id: Mapped[str] = mapped_column(String(36), ForeignKey("sequences.id", ondelete="CASCADE"), nullable=False)
    batch_id: Mapped[str] = mapped_column(String(36), nullable=False)
    operation_type: Mapped[str] = mapped_column(String(64), nullable=False)
    target_entity_id: Mapped[str] = mapped_column(String(36), nullable=False)
    parameters: Mapped[dict] = mapped_column(JSON, nullable=False)
    inverse_parameters: Mapped[dict] = mapped_column(JSON, nullable=False)
    origin: Mapped[str] = mapped_column(String(32), nullable=False, default="user") # 'user', 'ai_orchestrator'
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now, nullable=False)

    __table_args__ = (
        Index("idx_operations_version", "version_id"),
        Index("idx_operations_batch", "batch_id"),
    )


class TimelineMutationLog(Base):
    """
    Idempotency registry caching client mutation results.
    """
    __tablename__ = "timeline_mutation_log"

    client_mutation_id: Mapped[str] = mapped_column(String(36), primary_key=True)
    project_id: Mapped[str] = mapped_column(String(36), ForeignKey("projects.id", ondelete="CASCADE"), nullable=False)
    applied_version_number: Mapped[int] = mapped_column(Integer, nullable=False)
    response_payload: Mapped[dict] = mapped_column(JSON, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now, nullable=False)


class UploadSession(Base):
    """
    Chunked, resumable upload session with byte integrity tracking.
    """
    __tablename__ = "upload_sessions"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=generate_uuid)
    project_id: Mapped[str] = mapped_column(String(36), ForeignKey("projects.id", ondelete="CASCADE"), nullable=False)
    user_id: Mapped[Optional[str]] = mapped_column(String(36), ForeignKey("users.id", ondelete="SET NULL"), nullable=True, index=True)
    filename: Mapped[str] = mapped_column(String(512), nullable=False)
    total_size_bytes: Mapped[int] = mapped_column(BigInteger, nullable=False)
    chunk_size_bytes: Mapped[int] = mapped_column(Integer, nullable=False, default=5242880) # 5 MB
    total_chunks: Mapped[int] = mapped_column(Integer, nullable=False)
    uploaded_chunks_mask: Mapped[str] = mapped_column(Text, nullable=False) # Serialized bitstring or chunk list
    expected_checksum_sha256: Mapped[Optional[str]] = mapped_column(String(64), nullable=True)
    temp_directory: Mapped[str] = mapped_column(Text, nullable=False)
    status: Mapped[str] = mapped_column(String(32), nullable=False, default="active") # 'active', 'assembling', 'completed', 'failed', 'expired'
    expires_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now, nullable=False)


class RenderJob(Base):
    """
    Distributed render job with worker lease management, heartbeats,
    and crash-safe publication guarantees.
    """
    __tablename__ = "render_jobs"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=generate_uuid)
    project_id: Mapped[str] = mapped_column(String(36), ForeignKey("projects.id", ondelete="CASCADE"), nullable=False)
    user_id: Mapped[Optional[str]] = mapped_column(String(36), ForeignKey("users.id", ondelete="SET NULL"), nullable=True, index=True)
    version_id: Mapped[str] = mapped_column(String(36), ForeignKey("project_versions.id", ondelete="RESTRICT"), nullable=False)
    status: Mapped[str] = mapped_column(String(32), nullable=False, default="queued") # 'queued', 'running', 'retrying', 'completed', 'failed', 'cancelled'
    progress_percent: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    current_stage: Mapped[str] = mapped_column(String(64), nullable=False, default="queued")
    timeline_snapshot: Mapped[dict] = mapped_column(JSON, nullable=False) # Frozen snapshot at export time
    render_config: Mapped[dict] = mapped_column(JSON, nullable=False)
    output_uri: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    actual_size_bytes: Mapped[Optional[int]] = mapped_column(BigInteger, nullable=True)
    error_message: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    error_details: Mapped[Optional[dict]] = mapped_column(JSON, nullable=True)
    warnings_json: Mapped[list] = mapped_column(JSON, nullable=False, default=list)
    # Distributed Worker Lease Protocol
    locked_by_worker_id: Mapped[Optional[str]] = mapped_column(String(128), nullable=True)
    lease_token: Mapped[Optional[str]] = mapped_column(String(36), nullable=True)
    lease_expires_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
    retry_count: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now, nullable=False)
    started_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
    completed_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)

    __table_args__ = (
        Index("idx_render_jobs_status_lease", "status", "lease_expires_at"),
    )

    project: Mapped["Project"] = relationship("Project", back_populates="render_jobs")
    version: Mapped["ProjectVersion"] = relationship("ProjectVersion")


class MediaProcessingJob(Base):
    """
    Authoritative persistent record of an asynchronous media processing job
    (probing, proxy generation, audio extraction, waveform, thumbnail, transcription indexing).
    """
    __tablename__ = "media_processing_jobs"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=generate_uuid)
    project_id: Mapped[str] = mapped_column(String(36), ForeignKey("projects.id", ondelete="CASCADE"), nullable=False)
    user_id: Mapped[Optional[str]] = mapped_column(String(36), ForeignKey("users.id", ondelete="SET NULL"), nullable=True, index=True)
    asset_id: Mapped[str] = mapped_column(String(36), ForeignKey("media_assets.id", ondelete="CASCADE"), nullable=False)
    job_type: Mapped[str] = mapped_column(String(64), nullable=False, default="ingest_pipeline")
    status: Mapped[str] = mapped_column(String(32), nullable=False, default="queued") # 'queued', 'running', 'completed', 'failed', 'retrying', 'cancelled'
    progress_percent: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    current_stage: Mapped[str] = mapped_column(String(64), nullable=False, default="queued")
    celery_task_id: Mapped[Optional[str]] = mapped_column(String(128), nullable=True)
    error_message: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    retry_count: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    max_retries: Mapped[int] = mapped_column(Integer, nullable=False, default=3)
    logs_json: Mapped[list] = mapped_column(JSON, nullable=False, default=list)
    result_json: Mapped[Optional[dict]] = mapped_column(JSON, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now, nullable=False)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now, onupdate=utc_now, nullable=False)
    completed_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)

    __table_args__ = (
        Index("idx_media_jobs_project", "project_id"),
        Index("idx_media_jobs_status", "status"),
        Index("idx_media_jobs_asset", "asset_id"),
    )

    project: Mapped["Project"] = relationship("Project")
    asset: Mapped["MediaAsset"] = relationship("MediaAsset")


# ============================================================================
# Phase 2K: Owner Control Center & Platform Administration Models
# ============================================================================

class AdminAuditLog(Base):
    """
    Immutable audit trail recording sensitive owner and administrator actions.
    Tracks who performed the action, the target resource, parameters, and results.
    """
    __tablename__ = "admin_audit_logs"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=generate_uuid)
    actor_id: Mapped[Optional[str]] = mapped_column(String(36), ForeignKey("users.id", ondelete="SET NULL"), nullable=True)
    actor_email: Mapped[str] = mapped_column(String(255), nullable=False, index=True)
    action: Mapped[str] = mapped_column(String(64), nullable=False, index=True) # e.g. 'user.suspend', 'user.role_change', 'feature_flag.update'
    target_resource: Mapped[str] = mapped_column(String(64), nullable=False, index=True) # 'user', 'project', 'media', 'feature_flag', 'system'
    target_id: Mapped[Optional[str]] = mapped_column(String(128), nullable=True)
    previous_value_json: Mapped[Optional[dict]] = mapped_column(JSON, nullable=True)
    new_value_json: Mapped[Optional[dict]] = mapped_column(JSON, nullable=True)
    reason: Mapped[Optional[str]] = mapped_column(String(500), nullable=True)
    ip_address: Mapped[Optional[str]] = mapped_column(String(64), nullable=True)
    status: Mapped[str] = mapped_column(String(32), default="success", nullable=False) # 'success', 'failure'
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now, nullable=False, index=True)

    __table_args__ = (
        Index("idx_audit_actor_action", "actor_email", "action"),
        Index("idx_audit_target", "target_resource", "target_id"),
    )

    actor: Mapped[Optional["User"]] = relationship("User")


class FeatureFlag(Base):
    """
    Dynamic server-side feature flag configuration with rollout percentage and targeting.
    """
    __tablename__ = "feature_flags"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=generate_uuid)
    key: Mapped[str] = mapped_column(String(64), unique=True, index=True, nullable=False)
    name: Mapped[str] = mapped_column(String(128), nullable=False)
    description: Mapped[Optional[str]] = mapped_column(String(500), nullable=True)
    is_enabled: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    rollout_percentage: Mapped[int] = mapped_column(Integer, default=100, nullable=False) # 0 to 100
    user_targets_json: Mapped[list] = mapped_column(JSON, default=list, nullable=False) # Array of user IDs or emails
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now, onupdate=utc_now, nullable=False)
    updated_by: Mapped[Optional[str]] = mapped_column(String(255), nullable=True)


class AIServiceConfig(Base):
    """
    Centralized administrative governance for AI model capabilities and limits.
    """
    __tablename__ = "ai_service_configs"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=generate_uuid)
    capability_id: Mapped[str] = mapped_column(String(64), unique=True, index=True, nullable=False)
    name: Mapped[str] = mapped_column(String(128), nullable=False)
    is_enabled: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    max_processing_duration_sec: Mapped[float] = mapped_column(Float, default=300.0, nullable=False)
    rate_limit_per_min: Mapped[int] = mapped_column(Integer, default=30, nullable=False)
    config_json: Mapped[dict] = mapped_column(JSON, default=dict, nullable=False)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now, onupdate=utc_now, nullable=False)
    updated_by: Mapped[Optional[str]] = mapped_column(String(255), nullable=True)


class SystemSetting(Base):
    """
    Key-value operational platform switches (maintenance mode, service switches).
    """
    __tablename__ = "system_settings"

    key: Mapped[str] = mapped_column(String(64), primary_key=True)
    value_json: Mapped[dict] = mapped_column(JSON, nullable=False)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now, onupdate=utc_now, nullable=False)
    updated_by: Mapped[Optional[str]] = mapped_column(String(255), nullable=True)


# ============================================================================
# 7. AI HUMAN EVALUATION & BLIND MODEL COMPARISON (v4)
# ============================================================================

class BlindHighlightPair(Base):
    """
    Anonymized, randomized A/B highlight comparison pair from the same uploaded source video.
    Never mutates production timelines or original uploads.
    """
    __tablename__ = "blind_highlight_pairs"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=generate_uuid)
    project_id: Mapped[str] = mapped_column(String(36), nullable=False, index=True)
    asset_id: Mapped[str] = mapped_column(String(36), nullable=False)
    source_video_id: Mapped[str] = mapped_column(String(128), nullable=False, index=True)
    owner_user_id: Mapped[Optional[str]] = mapped_column(String(36), nullable=True, index=True)
    clip_a_source: Mapped[str] = mapped_column(String(32), nullable=False)  # 'heuristic' | 'highlightnet_v2'
    clip_b_source: Mapped[str] = mapped_column(String(32), nullable=False)
    clip_a_json: Mapped[dict] = mapped_column(JSON, nullable=False)
    clip_b_json: Mapped[dict] = mapped_column(JSON, nullable=False)
    model_version: Mapped[str] = mapped_column(String(32), nullable=False, default="2.0.0")
    checkpoint_sha256: Mapped[Optional[str]] = mapped_column(String(128), nullable=True)
    category: Mapped[str] = mapped_column(String(64), nullable=False, default="general")
    content_type: Mapped[str] = mapped_column(String(64), nullable=False, default="video")
    heuristic_neural_disagreement: Mapped[float] = mapped_column(Float, nullable=False, default=0.0)
    consent_asset_id: Mapped[Optional[str]] = mapped_column(String(36), nullable=True)
    consent_purpose: Mapped[Optional[str]] = mapped_column(String(64), nullable=True, default="blind_highlight_eval")
    consent_revoked: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now, nullable=False)

    __table_args__ = (
        CheckConstraint("clip_a_source IN ('heuristic', 'highlightnet_v2')", name="ck_blind_pair_clip_a_src"),
        CheckConstraint("clip_b_source IN ('heuristic', 'highlightnet_v2')", name="ck_blind_pair_clip_b_src"),
        CheckConstraint("clip_a_source != clip_b_source", name="ck_blind_pair_distinct_sources"),
    )


class BlindHighlightReview(Base):
    """
    Human reviewer preference & quality ratings for an anonymized BlindHighlightPair.
    """
    __tablename__ = "blind_highlight_reviews"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=generate_uuid)
    pair_id: Mapped[str] = mapped_column(String(36), ForeignKey("blind_highlight_pairs.id", ondelete="CASCADE"), nullable=False, index=True)
    project_id: Mapped[str] = mapped_column(String(36), nullable=False, index=True)
    source_video_id: Mapped[str] = mapped_column(String(128), nullable=False, index=True)
    reviewer_id: Mapped[str] = mapped_column(String(128), nullable=False, index=True)
    preference: Mapped[str] = mapped_column(String(32), nullable=False)  # 'clip_a' | 'clip_b' | 'equally_good' | 'neither'
    engagement_a: Mapped[int] = mapped_column(Integer, nullable=False)
    engagement_b: Mapped[int] = mapped_column(Integer, nullable=False)
    context_a: Mapped[int] = mapped_column(Integer, nullable=False)
    context_b: Mapped[int] = mapped_column(Integer, nullable=False)
    boundary_a: Mapped[int] = mapped_column(Integer, nullable=False)
    boundary_b: Mapped[int] = mapped_column(Integer, nullable=False)
    redundancy_a: Mapped[int] = mapped_column(Integer, nullable=False)
    redundancy_b: Mapped[int] = mapped_column(Integer, nullable=False)
    notes: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    user_consent_verified: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    consent_asset_id: Mapped[Optional[str]] = mapped_column(String(36), nullable=True)
    consent_purpose: Mapped[Optional[str]] = mapped_column(String(64), nullable=True, default="blind_highlight_eval")
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now, nullable=False)

    __table_args__ = (
        UniqueConstraint("pair_id", "reviewer_id", name="uq_blind_review_pair_reviewer"),
        CheckConstraint("preference IN ('clip_a', 'clip_b', 'equally_good', 'neither')", name="ck_blind_review_pref"),
        CheckConstraint("engagement_a BETWEEN 1 AND 5 AND engagement_b BETWEEN 1 AND 5", name="ck_blind_review_eng"),
        CheckConstraint("context_a BETWEEN 1 AND 5 AND context_b BETWEEN 1 AND 5", name="ck_blind_review_ctx"),
        CheckConstraint("boundary_a BETWEEN 1 AND 5 AND boundary_b BETWEEN 1 AND 5", name="ck_blind_review_bnd"),
        CheckConstraint("redundancy_a BETWEEN 1 AND 5 AND redundancy_b BETWEEN 1 AND 5", name="ck_blind_review_red"),
    )


class BRollHumanReview(Base):
    """
    Human-reviewed transcript-to-footage B-roll relevance judgement (positive/borderline/negative).
    Kept strictly separate from weak visual-cosine labels.
    """
    __tablename__ = "broll_human_reviews"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=generate_uuid)
    source_video_id: Mapped[str] = mapped_column(String(128), nullable=False, index=True)
    transcript_segment: Mapped[str] = mapped_column(Text, nullable=False)
    candidate_clip_id: Mapped[str] = mapped_column(String(128), nullable=False)
    candidate_description: Mapped[str] = mapped_column(Text, nullable=False)
    relevance_rating: Mapped[str] = mapped_column(String(32), nullable=False)  # 'positive' | 'borderline' | 'negative'
    reviewer_id: Mapped[str] = mapped_column(String(128), nullable=False, index=True)
    label_provenance: Mapped[str] = mapped_column(String(64), nullable=False, default="human_reviewed")
    category: Mapped[str] = mapped_column(String(64), nullable=False, default="general")
    content_type: Mapped[str] = mapped_column(String(64), nullable=False, default="video")
    lexical_score: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    visual_embedding_score: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    learned_ranker_score: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    model_version: Mapped[str] = mapped_column(String(32), nullable=False, default="1.0.0")
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now, nullable=False)

    __table_args__ = (
        UniqueConstraint("source_video_id", "candidate_clip_id", "reviewer_id", name="uq_broll_human_review_clip_reviewer"),
        CheckConstraint("relevance_rating IN ('positive', 'borderline', 'negative')", name="ck_broll_human_rating"),
        CheckConstraint("label_provenance = 'human_reviewed'", name="ck_broll_human_provenance"),
    )

