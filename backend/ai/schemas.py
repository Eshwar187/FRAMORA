"""
FRAMORA AI Edit Planning Schemas (Phase 2D).
Defines typed Pydantic models for natural language edit plans, validation, previews, and safe execution.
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
    project_id: str
    sequence_id: str
    base_version: int
    is_supported: bool = True
    intent_detected: str
    explanation: str
    operations: List[EditOperation] = Field(default_factory=list)
    preview: PlanPreview
    validation: PlanValidationResult
    created_at: datetime = Field(default_factory=utc_now)


class PlanGenerateRequest(BaseModel):
    """User prompt request to generate an AI edit plan."""
    instruction: str = Field(min_length=1, max_length=2000, description="Natural language editing instruction")
    project_id: str
    sequence_id: Optional[str] = None


class PlanApplyRequest(BaseModel):
    """User approval request to atomically execute a proposed edit plan."""
    plan_id: str
    base_version: int = Field(description="Must match the current project version to prevent concurrent conflicts")
    client_mutation_id: Optional[str] = None


class PlanExecutionResult(BaseModel):
    """Result of attempting to apply an approved AI edit plan."""
    status: Literal["applied", "conflict", "rejected", "failed"]
    applied_version: Optional[int] = None
    operations_count: int = 0
    message: str
    sequence_snapshot: Optional[SequenceSnapshot] = None
    conflict_reason: Optional[str] = None


class SupportedIntent(BaseModel):
    """Exposes supported editing capabilities and prompt syntax to the frontend."""
    intent_id: str
    title: str
    description: str
    examples: List[str]
