"""
FRAMORA Intelligent Editing Workflows Schemas (Phase 2F & 2J.3).
Defines typed Pydantic models for multi-factor highlight discovery, automatic shorts generation,
explainable ranking, independent project materialization, vertical reframing, and caption styling.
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
# 1. Highlight Discovery & Shorts Schemas (Phase 2J.3)
# ============================================================================

class HighlightCriteria(BaseModel):
    """Configurable scoring weights for intelligent highlight discovery."""
    target_duration_seconds: float = Field(default=30.0, ge=10.0, le=120.0)
    tolerance_seconds: float = Field(default=6.0, ge=1.0, le=20.0)
    speech_density_weight: float = Field(default=0.25, ge=0.0, le=1.0)
    transcript_relevance_weight: float = Field(default=0.30, ge=0.0, le=1.0)
    motion_weight: float = Field(default=0.15, ge=0.0, le=1.0)
    completeness_weight: float = Field(default=0.20, ge=0.0, le=1.0)
    silence_penalty_weight: float = Field(default=0.10, ge=0.0, le=1.0)
    max_iou_overlap: float = Field(default=0.25, ge=0.0, le=0.9, description="Maximum temporal overlap between candidate highlights")


class SceneRef(BaseModel):
    """Reference to an underlying visual scene within a highlight."""
    scene_id: str
    start_seconds: float
    end_seconds: float
    thumbnail_uri: Optional[str] = None
    motion_score: float = 0.5
    visual_description: Optional[str] = None


class ScoringBreakdown(BaseModel):
    """Transparent, explainable multi-factor component breakdown (0-100 scale)."""
    speech_density_score: float
    hook_quality_score: float
    visual_motion_score: float
    sentence_cleanliness_score: float
    topic_relevance_score: float
    silence_penalty: float = 0.0
    expressive_delivery_score: float = 50.0


class BRollSuggestion(BaseModel):
    """Contextual B-roll cutaway recommendation from indexed footage."""
    suggestion_id: str = Field(default_factory=generate_uuid)
    scene_id: str
    target_timeline_start_seconds: float
    duration_seconds: float
    source_start_seconds: float
    source_end_seconds: float
    thumbnail_uri: Optional[str] = None
    topic_matched: str
    visual_description: str
    relevance_explanation: str
    score: float


class HighlightCandidate(BaseModel):
    """An intelligently discovered, ranked video section suitable for an independent Short."""
    candidate_id: str = Field(default_factory=generate_uuid)
    source_media_id: Optional[str] = None
    start_seconds: float
    end_seconds: float
    duration_seconds: float
    start_pts: Optional[int] = None
    end_pts: Optional[int] = None
    timebase_num: int = 1
    timebase_den: int = 90000
    transcript_excerpt: str
    main_topic: str = "General Highlight"
    speaker_id: Optional[str] = "SPEAKER_00"
    scene_references: List[SceneRef] = Field(default_factory=list)
    relevance_score: float = Field(ge=0.0, le=100.0)
    engagement_score: float = Field(ge=0.0, le=100.0)
    total_score: float = Field(ge=0.0, le=100.0)
    scoring_breakdown: Optional[ScoringBreakdown] = None
    explanation: str
    suggested_hook: str
    suggested_ending: str
    word_count: int
    words_per_second: float
    average_motion_score: float
    sentence_cleanliness: float = 1.0
    broll_suggestions: List[BRollSuggestion] = Field(default_factory=list)


class ShortsGenerationRequest(BaseModel):
    """Request to automatically generate multiple Shorts from source material."""
    target_duration: Optional[int] = Field(default=30, ge=10, le=120)
    count: int = Field(default=3, ge=1, le=10)
    aspect_ratio: Literal["9:16", "1:1", "16:9"] = "9:16"
    include_captions: bool = True
    caption_style: str = "bold_yellow"
    custom_min_duration: Optional[float] = None
    custom_max_duration: Optional[float] = None
    criteria: Optional[HighlightCriteria] = None


class ShortEditSuggestion(BaseModel):
    """A complete proposal for one Short, including candidate metadata and an editable EditPlan."""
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
    """Request to persist an approved Short as an independent project or sequence in PostgreSQL."""
    candidate_id: str
    sequence_name: str
    aspect_ratio: Literal["9:16", "1:1", "16:9"] = "9:16"
    include_captions: bool = True
    caption_style: str = "bold_yellow"
    create_as_new_project: bool = True  # Creates an independent Project entity if True
    adjusted_start_seconds: Optional[float] = None
    adjusted_end_seconds: Optional[float] = None
    custom_hook_title: Optional[str] = None


class MaterializeShortResponse(BaseModel):
    """Details of the newly created persistent Sequence or Project."""
    project_id: str
    project_title: str
    sequence_id: str
    sequence_name: str
    version_number: int
    duration_frames: int
    duration_seconds: float
    width: int
    height: int
    snapshot: SequenceSnapshot
    is_new_project: bool = True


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
    following_word: Optional[str] = None
    next_word: Optional[str] = None
    safe_cut_start: Optional[float] = None
    safe_cut_end: Optional[float] = None


class SilenceDetectionResponse(BaseModel):
    """Result of silence analysis with actionable removal plan."""
    project_id: Optional[str] = None
    initial_duration_seconds: Optional[float] = None
    projected_duration_seconds: Optional[float] = None
    total_silence_seconds: float = 0.0
    silence_percentage: float = 0.0
    intervals_count: int = 0
    intervals: List[SilenceInterval] = Field(default_factory=list)
    proposed_plan: Optional[EditPlan] = None
    edit_plan: Optional[EditPlan] = None


# ============================================================================
# 3. Hook Optimization Schemas
# ============================================================================

class HookAlternative(BaseModel):
    """A candidate alternative statement that could serve as a stronger opening hook."""
    hook_id: str = Field(default_factory=generate_uuid)
    start_seconds: Optional[float] = None
    end_seconds: Optional[float] = None
    source_timestamp_seconds: Optional[float] = None
    title: Optional[str] = None
    hook_text: str
    hook_type: Literal["cold_open", "question_lead", "direct_problem", "provocative_question", "surprising_fact", "action_command", "direct_address"] = "provocative_question"
    score: float = Field(default=80.0, ge=0.0, le=100.0)
    hook_duration_seconds: float
    rationale: str
    edit_plan: Optional[EditPlan] = None


class HookEvaluationRequest(BaseModel):
    """Parameters for evaluating and re-ordering opening hooks."""
    opening_window_seconds: float = Field(default=20.0, ge=5.0, le=60.0)


class HookEvaluationResponse(BaseModel):
    """Evaluation of the current opening with recommended stronger alternatives."""
    original_opening_text: str
    original_assessment: str
    hook_alternatives: List[HookAlternative]


# ============================================================================
# 4. Contextual B-Roll & Creative Intelligence Schemas (Phase 2J.4)
# ============================================================================

class ContextualMatchBreakdown(BaseModel):
    """Explainable breakdown of contextual B-roll scoring factors."""
    semantic_relevance_score: float = Field(ge=0.0, le=100.0, description="Match between spoken dialogue concepts and visual imagery")
    action_concept_score: float = Field(ge=0.0, le=100.0, description="Correlation with actions, verbs, and processes described")
    visual_motion_score: float = Field(ge=0.0, le=100.0, description="Dynamic camera movement and visual engagement value")
    shot_pacing_score: float = Field(ge=0.0, le=100.0, description="Fitness for natural cutaway duration without rushing or dragging")
    freshness_score: float = Field(ge=0.0, le=100.0, description="Penalty avoidance for repeatedly using same footage")
    composite_score: float = Field(ge=0.0, le=100.0, description="Weighted composite confidence score")


class BRollSuggestionItem(BaseModel):
    """A specific scene recommended as cutaway overlay over a talking head."""
    suggestion_id: str = Field(default_factory=generate_uuid)
    scene_id: str
    source_asset_id: Optional[str] = None
    source_asset_name: Optional[str] = None
    target_timeline_start_seconds: float
    target_duration_seconds: float
    source_start_seconds: float
    source_end_seconds: float
    source_in_pts: Optional[int] = None
    source_out_pts: Optional[int] = None
    thumbnail_uri: Optional[str] = None
    topic_matched: str
    extracted_entities: List[str] = Field(default_factory=list)
    visual_description: str
    relevance_explanation: str
    evidence_type: Literal[
        "neural_embedding",
        "semantic_concept",
        "visual_tag_match",
        "scene_description_match",
        "aligned_dialogue",
        "motion_heuristic"
    ] = "visual_tag_match"
    known_limitations: Optional[str] = None
    scoring_breakdown: Optional[ContextualMatchBreakdown] = None
    score: float = Field(ge=0.0, le=100.0)


class BRollSuggestionRequest(BaseModel):
    """Request parameters for generating contextual B-roll placements."""
    max_suggestions: int = Field(default=5, ge=1, le=15)
    min_cutaway_duration: float = Field(default=2.0, ge=1.0, le=6.0)
    max_cutaway_duration: float = Field(default=5.0, ge=2.0, le=12.0)
    target_timeline_range_start: Optional[float] = None
    target_timeline_range_end: Optional[float] = None
    dialogue_topic_filter: Optional[str] = None
    include_user_library: bool = True


class BRollSuggestionResponse(BaseModel):
    """Catalog of contextual cutaways matched to current timeline dialogue."""
    has_suggestions: bool
    message: str
    suggestions: List[BRollSuggestionItem]
    analyzed_dialogue_topics: List[str] = Field(default_factory=list)


class ApplyBRollRequest(BaseModel):
    """Request to insert an accepted B-roll suggestion onto track V2."""
    suggestion_id: str
    scene_id: str
    source_asset_id: Optional[str] = None
    target_timeline_start_seconds: float
    duration_seconds: float
    source_start_seconds: float
    source_end_seconds: float
    track_id: str = "V2"
    pan_x: float = 0.0
    pan_y: float = 0.0
    scale: float = 1.0
    opacity: float = 1.0
    transition_type: Optional[str] = None


class BRollCoverageGap(BaseModel):
    """An identified gap in visual pacing, such as a long uninterrupted talking-head."""
    gap_id: str = Field(default_factory=generate_uuid)
    timeline_start_seconds: float
    timeline_end_seconds: float
    duration_seconds: float
    dialogue_topic: str
    spoken_text: str
    issue_type: Literal[
        "uninterrupted_talking_head",
        "visual_fatigue",
        "unmatched_concept",
        "repetitive_shot"
    ]
    urgency: Literal["high", "medium", "low"]
    suggested_action: str
    recommended_suggestion: Optional[BRollSuggestionItem] = None


class BRollCoverageReport(BaseModel):
    """Actionable analysis of visual variety and B-roll coverage across the timeline."""
    project_id: str
    timeline_duration_seconds: float
    talking_head_duration_seconds: float
    broll_duration_seconds: float
    broll_coverage_percentage: float
    talking_head_longest_stretch_seconds: float
    total_gaps_count: int
    gaps: List[BRollCoverageGap]
    overall_pacing_assessment: str
    visual_diversity_score: float = Field(ge=0.0, le=100.0)


class BRollCoverageAnalysisRequest(BaseModel):
    """Request to analyze visual coverage and discover pacing gaps."""
    max_talking_head_threshold_seconds: float = Field(default=7.5, ge=4.0, le=20.0)
    include_user_library: bool = True


class BatchApplyBRollRequest(BaseModel):
    """Request to apply multiple selected B-roll cutaways in a single atomic timeline update."""
    items: List[ApplyBRollRequest]


class BatchApplyBRollResponse(BaseModel):
    """Result of batch applying multiple B-roll overlays."""
    project_id: str
    applied_count: int
    sequence_id: str
    version_number: int
    edit_plan: Optional[EditPlan] = None


class BRollOperationRequest(BaseModel):
    """Interactive visual operations for B-roll overlays (replace, trim, adjust, remove)."""
    operation: Literal["insert", "replace", "trim", "adjust_transform", "remove"]
    clip_id: Optional[str] = None
    target_track_id: str = "V2"
    replacement_suggestion: Optional[ApplyBRollRequest] = None
    new_timeline_start_seconds: Optional[float] = None
    new_duration_seconds: Optional[float] = None
    pan_x: Optional[float] = None
    pan_y: Optional[float] = None
    scale: Optional[float] = None
    opacity: Optional[float] = None


# ============================================================================
# 5. FFmpeg Workflow Export Schemas
# ============================================================================

class WorkflowExportRequest(BaseModel):
    """Parameters for exporting a workflow timeline directly to an MP4 video file."""
    preset: Literal["9:16_vertical", "1:1_square", "16:9_landscape"] = "9:16_vertical"
    quality: Literal["preview", "final_master"] = "final_master"
    burn_captions: bool = True
    caption_style: str = "bold_yellow"
    fps: int = Field(default=30, ge=24, le=60)


class WorkflowExportResponse(BaseModel):
    """Status details for an asynchronously launched FFmpeg export job."""
    job_id: str
    project_id: str
    status: str
    preset: str
    quality: str
    target_resolution: str
    message: str


# ============================================================================
# 6. Audio Intelligence, Caption Engine & Finishing Schemas (Phase 2J.5)
# ============================================================================

class AudioDiagnosisRequest(BaseModel):
    """Request for acoustic quality analysis and EBU R128 loudness diagnostics."""
    target_platform: Literal["youtube", "apple_podcasts", "broadcast_ebu", "tiktok"] = "youtube"


class AudioDiagnosisResponse(BaseModel):
    """Acoustic health report and measured loudness metrics."""
    project_id: str
    health_status: str
    summary: str
    target_platform: str
    target_platform_name: str
    target_lufs: float
    max_true_peak_dbtp: float
    measured_metrics: Dict[str, Any]
    evidence_disclosure: Dict[str, Any]
    issues: List[str]
    recommendations: List[str]
    compliance_pass: bool


class DialogueEnhanceRequest(BaseModel):
    """Parameters for dialogue audio enhancement."""
    denoise_enabled: bool = True
    denoise_strength_db: float = Field(default=10.0, ge=3.0, le=25.0)
    dehum_enabled: bool = False
    dehum_frequency_hz: int = 60
    highpass_enabled: bool = True
    highpass_cutoff_hz: int = Field(default=80, ge=40, le=160)
    lowpass_enabled: bool = True
    lowpass_cutoff_hz: int = Field(default=12000, ge=8000, le=18000)
    clarity_eq_enabled: bool = True
    clarity_boost_db: float = Field(default=2.5, ge=0.5, le=6.0)
    compressor_enabled: bool = True
    compressor_ratio: float = Field(default=3.0, ge=1.5, le=6.0)
    compressor_threshold_db: float = Field(default=-18.0, ge=-32.0, le=-6.0)
    limiter_enabled: bool = True
    limiter_ceiling_dbtp: float = Field(default=-1.0, ge=-3.0, le=-0.1)
    loudness_norm_enabled: bool = True
    target_lufs: float = Field(default=-14.0, ge=-24.0, le=-10.0)
    preview_only: bool = True


class DialogueEnhanceResponse(BaseModel):
    """Result of non-destructive dialogue audio enhancement."""
    project_id: str
    success: bool
    message: str
    filter_chain: str
    target_lufs: float
    stem_path: Optional[str] = None
    edit_plan: Optional[EditPlan] = None


class MusicDuckingRequest(BaseModel):
    """Parameters for automatic speech-activated music ducking."""
    ducking_enabled: bool = True
    ducking_depth_db: float = Field(default=-14.0, ge=-30.0, le=-3.0)
    ducking_threshold_db: float = Field(default=-22.0, ge=-40.0, le=-10.0)
    attack_ms: int = Field(default=120, ge=20, le=500)
    release_ms: int = Field(default=600, ge=100, le=2000)
    fade_in_sec: float = Field(default=1.2, ge=0.0, le=5.0)
    fade_out_sec: float = Field(default=1.8, ge=0.0, le=8.0)
    master_dialogue_gain_db: float = Field(default=0.0, ge=-12.0, le=6.0)
    master_music_gain_db: float = Field(default=-8.0, ge=-30.0, le=0.0)
    peak_protection: bool = True


class MusicDuckingResponse(BaseModel):
    """Calculated ducking keyframes and filter chain."""
    project_id: str
    ducking_enabled: bool
    speech_intervals_count: int
    keyframes_count: int
    keyframes: List[Dict[str, Any]]
    sidechain_filter: str
    summary: str


class CaptionRefineAndValidateRequest(BaseModel):
    """Parameters for sentence-aware caption grouping and quality validation."""
    max_words_per_group: int = Field(default=4, ge=1, le=10)
    max_line_chars: int = Field(default=34, ge=15, le=60)
    preset: str = "word-highlight"
    max_cps: float = Field(default=22.0, ge=12.0, le=35.0)


class CaptionRefineAndValidateResponse(BaseModel):
    """Result of caption refinement, word-timing synchronization, and quality audit."""
    project_id: str
    total_segments: int
    total_words: int
    duration_seconds: float
    average_cps: float
    max_cps: float
    issues_count: int
    errors_count: int
    warnings_count: int
    passed_audit: bool
    preset: str
    issues: List[Dict[str, Any]]
    segments: List[Dict[str, Any]]


class CaptionAutoFixRequest(BaseModel):
    """Request to automatically fix timing overlaps, short durations, and boundaries."""
    min_duration_sec: float = Field(default=0.75, ge=0.4, le=1.5)


class CaptionAutoFixResponse(BaseModel):
    """Result of automated caption timing and formatting repair."""
    project_id: str
    fixed_count: int
    segments: List[Dict[str, Any]]
    message: str


class ExportQAAuditRequest(BaseModel):
    """Parameters for running pre-delivery or post-render export QA audit."""
    target_platform: Literal["youtube", "apple_podcasts", "broadcast_ebu", "tiktok"] = "youtube"
    expected_resolution: str = "1080x1920"
    expected_aspect_ratio: str = "9:16"
    expected_fps: int = 30
    file_path: Optional[str] = None


class ExportQAAuditResponse(BaseModel):
    """Structured pre-delivery export QA audit report."""
    project_id: str
    export_id: str
    file_path: str
    overall_status: str
    checks_passed_count: int
    checks_warning_count: int
    checks_failed_count: int
    total_checks_count: int
    readiness_percentage: int
    target_platform: str
    is_ready_for_delivery: bool
    checks: List[Dict[str, Any]]
    summary: str

