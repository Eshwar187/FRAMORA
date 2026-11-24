"""
FRAMORA Intelligent Editing Workflows REST API (Phase 2F).
Endpoints for automatic Shorts generation, silence removal, hook optimization,
B-roll cutaway suggestion, and timeline FFmpeg exporting.
"""

from typing import List, Optional
from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session
from sqlalchemy import select

try:
    from db.session import get_session, transactional_session
    from db.models import RenderJob
    from .schemas import (
        HighlightCriteria, HighlightCandidate, ShortsGenerationRequest,
        ShortsGenerationResponse, MaterializeShortRequest, MaterializeShortResponse,
        SilenceDetectionRequest, SilenceDetectionResponse,
        HookEvaluationRequest, HookEvaluationResponse,
        BRollSuggestionRequest, BRollSuggestionResponse, ApplyBRollRequest,
        BRollCoverageAnalysisRequest, BRollCoverageReport,
        BatchApplyBRollRequest, BatchApplyBRollResponse, BRollOperationRequest,
        WorkflowExportRequest, WorkflowExportResponse
    )
    from .highlight_engine import highlight_engine
    from .shorts_generator import shorts_generator
    from .silence_remover import silence_remover
    from .hook_optimizer import hook_optimizer
    from .broll_suggester import broll_suggester
    from .render_service import render_service
except ImportError:
    from ..db.session import get_session, transactional_session
    from ..db.models import RenderJob
    from .schemas import (
        HighlightCriteria, HighlightCandidate, ShortsGenerationRequest,
        ShortsGenerationResponse, MaterializeShortRequest, MaterializeShortResponse,
        SilenceDetectionRequest, SilenceDetectionResponse,
        HookEvaluationRequest, HookEvaluationResponse,
        BRollSuggestionRequest, BRollSuggestionResponse, ApplyBRollRequest,
        BRollCoverageAnalysisRequest, BRollCoverageReport,
        BatchApplyBRollRequest, BatchApplyBRollResponse, BRollOperationRequest,
        WorkflowExportRequest, WorkflowExportResponse
    )
    from .highlight_engine import highlight_engine
    from .shorts_generator import shorts_generator
    from .silence_remover import silence_remover
    from .hook_optimizer import hook_optimizer
    from .broll_suggester import broll_suggester
    from .render_service import render_service


router = APIRouter(
    prefix="/api/v2/projects/{project_id}/workflows",
    tags=["Phase 2F: Intelligent Editing Workflows"]
)


@router.post("/shorts/generate", response_model=ShortsGenerationResponse)
def generate_shorts(
    project_id: str,
    request: ShortsGenerationRequest,
    session: Session = Depends(get_session)
):
    """
    Discovers multi-factor highlight candidates and crafts 3 distinct,
    editable Short timeline plans (9:16 vertical, 1:1 square, or 16:9 landscape).
    """
    try:
        return shorts_generator.generate_shorts(session, project_id, request)
    except ValueError as e:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(e))


@router.post("/shorts/materialize", response_model=MaterializeShortResponse)
def materialize_short_sequence(
    project_id: str,
    request: MaterializeShortRequest,
    session: Session = Depends(get_session)
):
    """
    Atomically saves an approved Short as an independent, editable Project or Sequence in PostgreSQL.
    Leaves the original long-form project completely immutable.
    """
    with transactional_session() as s:
        # Fetch highlight from shorts generation run
        res = shorts_generator.generate_shorts(
            s, project_id, ShortsGenerationRequest(aspect_ratio=request.aspect_ratio)
        )
        cand = next((s.candidate for s in res.shorts if s.candidate.candidate_id == request.candidate_id), None)
        if not cand and res.shorts:
            cand = res.shorts[0].candidate
        if not cand:
            raise HTTPException(status_code=404, detail="Candidate highlight not found")

        return shorts_generator.materialize_short_sequence(
            session=s,
            project_id=project_id,
            candidate=cand,
            sequence_name=request.sequence_name,
            aspect_ratio=request.aspect_ratio,
            include_captions=request.include_captions,
            caption_style=request.caption_style,
            create_as_new_project=request.create_as_new_project,
            adjusted_start_seconds=request.adjusted_start_seconds,
            adjusted_end_seconds=request.adjusted_end_seconds,
            custom_hook_title=request.custom_hook_title
        )


@router.post("/silence/detect", response_model=SilenceDetectionResponse)
def detect_silence(
    project_id: str,
    request: SilenceDetectionRequest,
    session: Session = Depends(get_session)
):
    """
    Detects dead air and conversational pauses. Returns list of safe cut intervals
    and an editable non-destructive ripple-trim EditPlan.
    """
    try:
        return silence_remover.detect_silence(session, project_id, request)
    except ValueError as e:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(e))


@router.post("/hooks/evaluate", response_model=HookEvaluationResponse)
def evaluate_hooks(
    project_id: str,
    request: HookEvaluationRequest,
    session: Session = Depends(get_session)
):
    """
    Evaluates opening dialogue against retention metrics and synthesizes
    3 alternative hook timeline structures (Cold Open, Question Lead, Direct Problem).
    """
    try:
        return hook_optimizer.evaluate_hooks(session, project_id, request)
    except ValueError as e:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(e))


@router.post("/broll/suggest", response_model=BRollSuggestionResponse)
def suggest_broll(
    project_id: str,
    request: BRollSuggestionRequest,
    session: Session = Depends(get_session)
):
    """
    Matches project footage visual scenes with spoken transcript phrases
    to suggest relevant B-roll cutaway inserts.
    """
    try:
        return broll_suggester.suggest_broll(session, project_id, request)
    except ValueError as e:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(e))


@router.post("/broll/apply")
def apply_broll(
    project_id: str,
    request: ApplyBRollRequest,
    session: Session = Depends(get_session)
):
    """
    Generates an atomic EditPlan inserting the chosen B-roll scene onto Track V2.
    """
    try:
        return broll_suggester.create_apply_plan(session, project_id, request)
    except ValueError as e:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(e))


@router.post("/broll/coverage", response_model=BRollCoverageReport)
def analyze_broll_coverage(
    project_id: str,
    request: BRollCoverageAnalysisRequest,
    session: Session = Depends(get_session)
):
    """
    Scans sequence timeline tracks to detect uninterrupted talking heads and coverage gaps.
    Returns actionable recommendations with pre-matched candidate B-roll.
    """
    try:
        return broll_suggester.analyze_coverage(session, project_id, request)
    except ValueError as e:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(e))


@router.post("/broll/batch-apply", response_model=BatchApplyBRollResponse)
def batch_apply_broll(
    project_id: str,
    request: BatchApplyBRollRequest,
    session: Session = Depends(get_session)
):
    """
    Applies multiple accepted B-roll recommendations in a single atomic update.
    """
    try:
        return broll_suggester.batch_apply_broll(session, project_id, request)
    except ValueError as e:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(e))


@router.post("/broll/operate")
def operate_broll(
    project_id: str,
    request: BRollOperationRequest,
    session: Session = Depends(get_session)
):
    """
    Executes visual B-roll operations: insert, replace, trim, adjust_transform, remove.
    """
    try:
        return broll_suggester.execute_broll_operation(session, project_id, request)
    except ValueError as e:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(e))


@router.post("/export", response_model=WorkflowExportResponse)
def export_timeline(
    project_id: str,
    request: WorkflowExportRequest,
    session: Session = Depends(get_session)
):
    """
    Renders approved timeline to deliverable MP4 via FFmpeg with preset dimensions,
    audio sync, and optional ASS subtitle burn-in.
    """
    try:
        return render_service.initiate_export(session, project_id, request)
    except ValueError as e:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(e))


@router.get("/export/{job_id}")
def get_export_status(
    project_id: str,
    job_id: str,
    session: Session = Depends(get_session)
):
    """Retrieves status and download URI for a render job."""
    job = session.execute(
        select(RenderJob).where(RenderJob.id == job_id)
    ).scalar_one_or_none()
    if not job:
        raise HTTPException(status_code=404, detail="Render job not found")
    return {
        "job_id": job.id,
        "project_id": job.project_id,
        "status": job.status,
        "progress_percent": job.progress_percent,
        "current_stage": job.current_stage,
        "output_uri": job.output_uri,
        "actual_size_bytes": job.actual_size_bytes,
        "error_message": job.error_message
    }
