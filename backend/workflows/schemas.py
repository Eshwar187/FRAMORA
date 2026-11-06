"""
FRAMORA Intelligent Editing Workflows Schemas (Phase 2F).
Defines typed Pydantic models for highlight discovery, automatic shorts generation,
silence removal, hook optimization, B-roll suggestion, and FFmpeg export workflows.
"""

import uuid
from datetime import datetime, timezone
from typing import List, Dict, Any, Optional, Literal
from pydantic import BaseModel, Field

try:
    from ai.schemas import EditPlan, EditOperation
    from db.schemas import SequenceSnapshot
except ImportError:
    from ..ai.schemas import EditPlan, EditOperation
    from ..db.schemas import SequenceSnapshot


def generate_uuid() -> str:
    return str(uuid.uuid4())


def utc_now() -> datetime:
    return datetime.now(timezone.utc)


# ============================================================================
# 1. Highlight Discovery & Shorts Schemas
# ============================================================================

class HighlightCriteria(BaseModel):
    """Configurable scoring weights for intelligent highlight discovery."""
    target_duration_seconds: float = Field(default=30.0, ge=10.0, le=120.0)
    tolerance_seconds: float = Field(default=6.0, ge=1.0, le=20.0)
    speech_density_weight: float = Field(default=0.30, ge=0.0, le=1.0)
    transcript_relevance_weight: float = Field(default=0.30, ge=0.0, le=1.0)
    motion_weight: float = Field(default=0.20, ge=0.0, le=1.0)
    completeness_weight: float = Field(default=0.20, ge=0.0, le=1.0)
    max_iou_overlap: float = Field(default=0.25, ge=0.0, le=0.9, description="Maximum temporal overlap between candidate highlights")


class SceneRef(BaseModel):
    """Reference to an underlying visual scene within a highlight."""
    scene_id: str
    start_seconds: float
    end_seconds: float
    thumbnail_uri: Optional[str] = None
    motion_score: float = 0.5
    visual_description: Optional[str] = None


class HighlightCandidate(BaseModel):
    """An intelligently discovered, ranked video section suitable for a Short."""
    candidate_id: str = Field(default_factory=generate_uuid)
    start_seconds: float
    end_seconds: float
    duration_seconds: float
    transcript_excerpt: str
    scene_references: List[SceneRef] = Field(default_factory=list)
    relevance_score: float = Field(ge=0.0, le=100.0)
    engagement_score: float = Field(ge=0.0, le=100.0)
    total_score: float = Field(ge=0.0, le=100.0)
    explanation: str
    suggested_hook: str
    suggested_ending: str
    word_count: int
    words_per_second: float
    average_motion_score: float
    sentence_cleanliness: float = 1.0


class ShortsGenerationRequest(BaseModel):
    """Request to automatically generate multiple Shorts from source material."""
    target_duration: Literal[15, 30, 45, 60] = 30
    count: int = Field(default=3, ge=1, le=5)
    aspect_ratio: Literal["9:16", "1:1", "16:9"] = "9:16"
    include_captions: bool = True
    caption_style: str = "bold_yellow"
    criteria: Optional[HighlightCriteria] = None


class ShortEditSuggestion(BaseModel):
    """A complete proposal for one Short, including highlight metadata and an editable EditPlan."""
    short_index: int
    title: str
    candidate: HighlightCandidate
    aspect_ratio: str
    edit_plan: EditPlan
    sequence_preview_summary: str


class ShortsGenerationResponse(BaseModel):
    """Result of the multi-short discovery and planning engine."""
    project_id: str
    asset_id: str
    source_duration_seconds: float
    target_duration: int
    aspect_ratio: str
    candidates_count: int
    shorts: List[ShortEditSuggestion]


class MaterializeShortRequest(BaseModel):
    """Request to persist an approved Short as a separate editable Sequence in PostgreSQL."""
    candidate_id: str
    sequence_name: str
    aspect_ratio: Literal["9:16", "1:1", "16:9"] = "9:16"
    include_captions: bool = True


class MaterializeShortResponse(BaseModel):
    """Details of the newly created persistent Sequence."""
    sequence_id: str
    sequence_name: str
    version_number: int
    duration_frames: int
    duration_seconds: float
    width: int
    height: int
    snapshot: SequenceSnapshot


# ============================================================================
# 2. Silence & Filler Removal Schemas
# ============================================================================

class SilenceDetectionRequest(BaseModel):
    """Parameters for acoustic pause and dead-air detection."""
    threshold_seconds: float = Field(default=0.6, ge=0.2, le=3.0, description="Minimum silent pause duration to consider")
    padding_ms: int = Field(default=120, ge=40, le=300, description="Natural breath padding preserved around words")


class SilenceInterval(BaseModel):
    """A detected pause interval proposed for removal."""
    interval_id: str = Field(default_factory=generate_uuid)
    start_seconds: float
    end_seconds: float
    duration_seconds: float
    preceding_word: Optional[str] = None
    next_word: Optional[str] = None
    safe_cut_start: float
    safe_cut_end: float


class SilenceDetectionResponse(BaseModel):
    """Summary of detected dead air and proposed non-destructive trimming."""
    initial_duration_seconds: float
    total_silence_seconds: float
    projected_duration_seconds: float
    intervals_count: int
    intervals: List[SilenceInterval]
    proposed_plan: Optional[EditPlan] = None


# ============================================================================
# 3. Hook & Retention Optimization Schemas
# ============================================================================

class HookEvaluationRequest(BaseModel):
    """Request to analyze video opening and generate alternative retention hooks."""
    opening_window_seconds: float = Field(default=20.0, ge=5.0, le=60.0)


class HookAlternative(BaseModel):
    """An alternative opening structure designed to maximize viewer retention."""
    hook_id: str
    hook_type: Literal["cold_open", "question_lead", "direct_problem"]
    title: str
    hook_text: str
    source_timestamp_seconds: float
    hook_duration_seconds: float
    rationale: str
    edit_plan: EditPlan


class HookEvaluationResponse(BaseModel):
    """Evaluation of the original opening and three proposed hook variations."""
    original_opening_text: str
    original_assessment: str
    hook_alternatives: List[HookAlternative]


# ============================================================================
# 4. B-roll Suggestion Schemas
# ============================================================================

class BRollSuggestionRequest(BaseModel):
    """Request to match project scenes to spoken transcript topics for overlay B-roll."""
    max_suggestions: int = Field(default=4, ge=1, le=10)


class BRollSuggestionItem(BaseModel):
    """A suggested B-roll overlay cut matched to a specific transcript section."""
    suggestion_id: str = Field(default_factory=generate_uuid)
    scene_id: str
    target_timeline_start_seconds: float
    target_duration_seconds: float
    source_start_seconds: float
    source_end_seconds: float
    thumbnail_uri: Optional[str] = None
    topic_matched: str
    visual_description: str
    relevance_explanation: str
    score: float


class BRollSuggestionResponse(BaseModel):
    """List of project footage B-roll recommendations."""
    has_suggestions: bool
    message: str
    suggestions: List[BRollSuggestionItem]


class ApplyBRollRequest(BaseModel):
    """Request to insert chosen B-roll item onto Track V2."""
    suggestion_id: str
    scene_id: str
    target_timeline_start_seconds: float
    duration_seconds: float
    source_start_seconds: float
    source_end_seconds: float


# ============================================================================
# 5. FFmpeg Export & Render Job Schemas
# ============================================================================

class WorkflowExportRequest(BaseModel):
    """Configures preview or master FFmpeg export for an approved timeline."""
    sequence_id: Optional[str] = None
    preset: Literal["9:16_vertical", "1:1_square", "16:9_landscape"] = "9:16_vertical"
    quality: Literal["preview", "final_master"] = "final_master"
    burn_captions: bool = True
    caption_style: str = "bold_yellow"
    fps: int = 30


class WorkflowExportResponse(BaseModel):
    """Initial response returning RenderJob ID."""
    job_id: str
    project_id: str
    status: str
    preset: str
    quality: str
    target_resolution: str
    message: str
