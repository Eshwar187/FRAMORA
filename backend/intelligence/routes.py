"""
FRAMORA Media Intelligence REST Endpoints (Phase 2E).
Provides semantic scene search, transcript search, scene inspection,
and model capability status verification.
"""

from typing import List, Optional
from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session

try:
    from db.session import get_session
    from db.models import Project
    from intelligence.schemas import (
        SceneSearchRequest, SceneSearchResponse,
        TranscriptSearchRequest, TranscriptSearchResponse,
        VisualSceneResult, AnalysisStatusResponse
    )
    from intelligence.search_service import MediaSearchService
except ImportError:
    from ..db.session import get_session
    from ..db.models import Project
    from .schemas import (
        SceneSearchRequest, SceneSearchResponse,
        TranscriptSearchRequest, TranscriptSearchResponse,
        VisualSceneResult, AnalysisStatusResponse
    )
    from .search_service import MediaSearchService


router = APIRouter(
    prefix="/api/v2/projects/{project_id}",
    tags=["Phase 2E: Multimodal Media Intelligence"]
)


@router.post("/search/scenes", response_model=SceneSearchResponse)
def search_scenes(
    project_id: str,
    request: SceneSearchRequest,
    session: Session = Depends(get_session)
):
    """
    Performs natural-language visual scene search across uploaded project footage.
    Returns matched scenes, thumbnails, timestamps, and similarity scores.
    """
    proj = session.get(Project, project_id)
    if not proj:
        raise HTTPException(status_code=404, detail="Project not found")

    results = MediaSearchService.search_visual_scenes(
        session=session,
        project_id=project_id,
        query=request.query,
        limit=request.limit,
        min_score=request.min_score
    )

    return SceneSearchResponse(
        query=request.query,
        results_count=len(results),
        results=results
    )


@router.post("/search/transcript", response_model=TranscriptSearchResponse)
def search_transcript(
    project_id: str,
    request: TranscriptSearchRequest,
    session: Session = Depends(get_session)
):
    """
    Semantically searches spoken transcripts, speaker turns, and word tokens.
    Returns matching timestamps, speaker labels, and confidence metrics.
    """
    proj = session.get(Project, project_id)
    if not proj:
        raise HTTPException(status_code=404, detail="Project not found")

    results = MediaSearchService.search_transcript(
        session=session,
        project_id=project_id,
        query=request.query,
        limit=request.limit
    )

    return TranscriptSearchResponse(
        query=request.query,
        results_count=len(results),
        results=results
    )


@router.get("/analysis/scenes", response_model=List[VisualSceneResult])
def get_project_scenes(
    project_id: str,
    session: Session = Depends(get_session)
):
    """
    Retrieves all detected visual scenes, keyframe poster thumbnails,
    and visual tags for the project.
    """
    proj = session.get(Project, project_id)
    if not proj:
        raise HTTPException(status_code=404, detail="Project not found")

    return MediaSearchService.get_project_scenes(session, project_id)


@router.get("/analysis/status", response_model=AnalysisStatusResponse)
def get_analysis_status(
    project_id: str,
    session: Session = Depends(get_session)
):
    """
    Retrieves media intelligence analysis status, statistics, and honest
    reports on active versus optional AI models.
    """
    proj = session.get(Project, project_id)
    if not proj:
        raise HTTPException(status_code=404, detail="Project not found")

    return MediaSearchService.get_analysis_status(session, project_id)
