"""
FRAMORA AI Edit Planning Schemas (Phase 2D / Phase 2J.2).
Defines typed Pydantic models for natural language edit plans, conversational editing,
validation, previews, and safe atomic execution.
"""

import uuid
from datetime import datetime, timezone
from typing import List, Dict, Any, Optional, Literal
from pydantic import BaseModel, Field

try:
    from db.schemas import SequenceSnapshot, TimelineOperationSchema
except ImportError:
    from ..db.schemas import SequenceSnapshot, TimelineOperationSchema


def generate_uuid() -> str:
    return str(uuid.uuid4())


def utc_now() -> datetime:
    return datetime.now(timezone.utc)


class EditOperation(BaseModel):
    """
    A single proposed timeline primitive operation inside an AI Edit Plan.
    Strictly maps to operations supported by the backend TimelineRepository.
    """
    operation_id: str = Field(default_factory=generate_uuid)
    type: Literal[
        "split_clip", "trim_clip", "move_clip", "delete_clip",
        "insert_clip", "set_transform", "set_audio_volume", "ripple_trim"
    ]
    target_entity_id: str
    parameters: Dict[str, Any]
    inverse_parameters: Dict[str, Any] = Field(default_factory=dict)
    description: str
    affected_clip_ids: List[str] = Field(default_factory=list)
    affected_track_ids: List[str] = Field(default_factory=list)
    preconditions: List[str] = Field(default_factory=list)
    validation_result: Optional[str] = None
    expected_timeline_effect: str = ""
    source_media_id: Optional[str] = None
    source_in_pts: Optional[int] = None
    source_out_pts: Optional[int] = None
    timeline_frame_start: Optional[int] = None
    timeline_frame_duration: Optional[int] = None

    def to_timeline_operation_schema(self) -> TimelineOperationSchema:
        """Converts into the canonical timeline repository operation schema."""
        return TimelineOperationSchema(
            operation_id=self.operation_id,
            type=self.type,
            target_entity_id=self.target_entity_id,
            parameters=self.parameters,
            inverse_parameters=self.inverse_parameters,
            origin="ai_orchestrator"
        )


class PlanValidationResult(BaseModel):
    """Integrity check results ensuring all proposed operations preserve non-destructive timeline geometry."""
    is_valid: bool
    errors: List[str] = Field(default_factory=list)
    warnings: List[str] = Field(default_factory=list)


class BeforeAfterDetail(BaseModel):
    """Human-readable comparison of entity state before and after plan execution."""
    entity_id: str
    entity_type: Literal["clip", "track", "sequence"]
    name: str
    before_summary: str
    after_summary: str


class PlanPreview(BaseModel):
    """Synthesized projection of timeline changes prior to execution."""
    summary: str
    affected_clip_ids: List[str] = Field(default_factory=list)
    affected_track_ids: List[str] = Field(default_factory=list)
    initial_duration_frames: int
    proposed_duration_frames: int
    initial_duration_seconds: float
    proposed_duration_seconds: float
    net_duration_change_seconds: float
    operations_count: int
    before_after_descriptions: List[BeforeAfterDetail] = Field(default_factory=list)


class EditPlan(BaseModel):
    """
    Complete, validated, editable plan proposing structured operations on the persistent timeline.
    The timeline is the source of truth; this plan cannot mutate the database without explicit user approval.
    """
    plan_id: str = Field(default_factory=generate_uuid)
    instruction: str
    user_instruction: Optional[str] = None
    project_id: str
    sequence_id: str
    base_version: int
    is_supported: bool = True
    intent_detected: str
    interpreted_goal: Optional[str] = None
    explanation: str
    operations: List[EditOperation] = Field(default_factory=list)
    source_media_references: List[str] = Field(default_factory=list)
    track_targets: List[str] = Field(default_factory=list)
    operation_dependencies: List[str] = Field(default_factory=list)
    warnings: List[str] = Field(default_factory=list)
    unsupported_actions: List[str] = Field(default_factory=list)
    confidence_score: float = 1.0
    evidence_summary: Optional[str] = None
    preview: PlanPreview
    validation: PlanValidationResult
    conversation_turn: int = 1
    created_at: datetime = Field(default_factory=utc_now)

    def model_post_init(self, __context: Any) -> None:
        if not self.user_instruction:
            self.user_instruction = self.instruction
        if not self.interpreted_goal:
            self.interpreted_goal = self.intent_detected


class ChatMessage(BaseModel):
    """A conversational exchange in the iterative AI editing session."""
    role: Literal["user", "assistant", "system"]
    content: str
    plan_id: Optional[str] = None
    timestamp: datetime = Field(default_factory=utc_now)


class PlanGenerateRequest(BaseModel):
    """User prompt request to generate an AI edit plan."""
    instruction: str = Field(min_length=1, max_length=2000, description="Natural language editing instruction")
    project_id: str
    sequence_id: Optional[str] = None
    conversation_history: List[ChatMessage] = Field(default_factory=list)
    model_provider: Optional[str] = "deterministic" # 'deterministic', 'llm_local', 'llm_remote'


class PlanReviseRequest(BaseModel):
    """Request to iteratively revise an existing plan based on follow-up user feedback."""
    plan_id: str
    revision_instruction: str = Field(min_length=1, max_length=2000)
    project_id: str
    conversation_history: List[ChatMessage] = Field(default_factory=list)


class PlanApplyRequest(BaseModel):
    """User approval request to atomically execute a proposed edit plan."""
    plan_id: str
    base_version: int = Field(description="Must match the current project version to prevent concurrent conflicts")
    client_mutation_id: Optional[str] = None


class PlanUndoRequest(BaseModel):
    """Request to roll back the timeline after applying an AI edit plan."""
    project_id: str
    target_version: Optional[int] = None # Defaults to project.current_version_number - 1


class PlanExecutionResult(BaseModel):
    """Result of attempting to apply an approved AI edit plan."""
    status: Literal["applied", "conflict", "rejected", "failed"]
    applied_version: Optional[int] = None
    operations_count: int = 0
    message: str
    sequence_snapshot: Optional[SequenceSnapshot] = None
    conflict_reason: Optional[str] = None


class PlanUndoResult(BaseModel):
    """Result of rolling back timeline to a prior version checkpoint."""
    status: Literal["restored", "failed"]
    restored_version: int
    message: str
    sequence_snapshot: Optional[SequenceSnapshot] = None


class SupportedIntent(BaseModel):
    """Exposes supported editing capabilities and prompt syntax to the frontend."""
    intent_id: str
    title: str
    description: str
    examples: List[str]
    is_automated: bool = True
