"""
FRAMORA AI Edit Planner REST Routes (Phase 2J.2).
Provides endpoints to submit natural language instructions, retrieve proposed edit plans,
revise plans conversationally, inspect supported capabilities, atomically apply approved plans
to the persistent timeline, and instantly undo applied plans.
"""

from typing import List, Optional
from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session

try:
    from db.session import get_session, transactional_session
    from ai.schemas import (
        EditPlan, PlanGenerateRequest, PlanApplyRequest,
        PlanExecutionResult, SupportedIntent, PlanReviseRequest,
        PlanUndoRequest, PlanUndoResult
    )
    from ai.context_builder import build_project_context
    from ai.planner import ai_planner_service
except ImportError:
    from ..db.session import get_session, transactional_session
    from .schemas import (
        EditPlan, PlanGenerateRequest, PlanApplyRequest,
        PlanExecutionResult, SupportedIntent, PlanReviseRequest,
        PlanUndoRequest, PlanUndoResult
    )
    from .context_builder import build_project_context
    from .planner import ai_planner_service


router = APIRouter(
    prefix="/api/v2/projects/{project_id}/ai",
    tags=["Phase 2J.2: AI Edit Planner"]
)


@router.get("/supported-intents", response_model=List[SupportedIntent])
def get_supported_intents(project_id: str):
    """
    Returns the catalog of supported natural-language editing capabilities,
    intents, and actionable prompt suggestions.
    """
    return ai_planner_service.get_supported_intents()


@router.post("/plan", response_model=EditPlan)
def generate_edit_plan(
    project_id: str,
    request: PlanGenerateRequest,
    session: Session = Depends(get_session)
):
    """
    Accepts a natural language editing instruction and builds a validated,
    structured timeline EditPlan with before/after previews without mutating state.
    """
    if request.project_id != project_id:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Route project_id does not match request body project_id"
        )

    context = build_project_context(session, project_id)
    if not context:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Project '{project_id}' or its active sequence was not found"
        )

    plan = ai_planner_service.create_edit_plan(
        instruction=request.instruction,
        context=context,
        conversation_history=request.conversation_history,
        model_provider=request.model_provider
    )
    return plan


@router.post("/plan/{plan_id}/revise", response_model=EditPlan)
def revise_edit_plan(
    project_id: str,
    plan_id: str,
    request: PlanReviseRequest,
    session: Session = Depends(get_session)
):
    """
    Conversationally refines or modifies an existing EditPlan with feedback/instructions.
    Re-validates all proposed operations against the active timeline state.
    """
    if request.plan_id != plan_id:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Route plan_id does not match request body plan_id"
        )

    context = build_project_context(session, project_id)
    if not context:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Project '{project_id}' or its active sequence was not found"
        )

    revised_plan = ai_planner_service.revise_plan(
        plan_id=plan_id,
        feedback=request.feedback,
        context=context,
        conversation_history=request.conversation_history
    )
    if not revised_plan:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Original plan '{plan_id}' not found or could not be revised"
        )

    return revised_plan


@router.post("/plan/{plan_id}/apply", response_model=PlanExecutionResult)
def apply_edit_plan(
    project_id: str,
    plan_id: str,
    request: PlanApplyRequest,
    session: Session = Depends(get_session)
):
    """
    Atomically applies an approved AI EditPlan to the persistent PostgreSQL timeline.
    Checks base_version for optimistic concurrency (returns 409 Conflict if modified).
    Creates an immutable version checkpoint on success.
    """
    if request.plan_id != plan_id:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Route plan_id does not match request body plan_id"
        )

    result = ai_planner_service.apply_plan(
        session=session,
        plan_id=plan_id,
        base_version=request.base_version,
        client_mutation_id=request.client_mutation_id
    )

    if result.status == "rejected":
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=result.message
        )
    elif result.status == "conflict":
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=result.conflict_reason or result.message
        )

    return result


@router.post("/undo", response_model=PlanUndoResult)
def undo_applied_plan(
    project_id: str,
    request: PlanUndoRequest,
    session: Session = Depends(get_session)
):
    """
    Undoes a previously applied AI EditPlan by restoring the sequence to the pre-plan checkpoint
    version. Creates an immutable version record representing the reversion.
    """
    if request.project_id != project_id:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Route project_id does not match request body project_id"
        )

    result = ai_planner_service.undo_plan(
        session=session,
        project_id=project_id,
        plan_id=request.plan_id,
        target_version=request.target_version
    )

    if not result.success:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=result.message
        )

    return result


@router.get("/models/status")
def get_hybrid_ai_models_status(project_id: str):
    """Returns availability and registry metrics for FRAMORA's hybrid AI models without loading PyTorch."""
    try:
        from ai.hybrid_inference import get_hybrid_models_status
    except ImportError:
        from .hybrid_inference import get_hybrid_models_status
    return get_hybrid_models_status()
