"""
FRAMORA Media Intelligence Schemas (Phase 2E).
Defines typed models for visual scene analysis, semantic search, transcript intelligence,
and model capability reporting.
"""

from datetime import datetime, timezone
from typing import List, Dict, Any, Optional
from pydantic import BaseModel, Field


def utc_now() -> datetime:
    return datetime.now(timezone.utc)


class VisualSceneResult(BaseModel):
    """A detected visual scene with keyframe, timestamps, and semantic understanding."""
    scene_id: str
    asset_id: str
    start_pts: int
    end_pts: int
    start_seconds: float
    end_seconds: float
    duration_seconds: float
    thumbnail_uri: Optional[str] = None
    visual_description: Optional[str] = None
    visual_tags: List[str] = Field(default_factory=list)
    motion_score: float = 0.0
    confidence_score: float = 1.0
    similarity_score: Optional[float] = None
    timebase_num: int = 1
    timebase_den: int = 90000


class TranscriptSearchResultItem(BaseModel):
    """A semantically matched transcript phrase or speaker turn."""
    segment_id: Optional[str] = None
    asset_id: str
    text: str
    start_seconds: float
    end_seconds: float
    duration_seconds: float
    start_pts: int
    end_pts: int
    speaker_id: str = "Speaker 1"
    confidence: float = 1.0
    similarity_score: float = 1.0
    matched_words: List[str] = Field(default_factory=list)


class SceneSearchRequest(BaseModel):
    """Natural-language query for visual scene discovery."""
    query: str = Field(min_length=1, max_length=500, description="e.g. 'person using a laptop', 'close up speaker', 'outdoor view'")
    limit: int = Field(default=10, ge=1, le=50)
    min_score: float = Field(default=0.0, ge=0.0, le=1.0)


class TranscriptSearchRequest(BaseModel):
    """Natural-language query for transcript semantic discovery."""
    query: str = Field(min_length=1, max_length=500, description="e.g. 'discussing pricing', 'project failed', 'next steps'")
    limit: int = Field(default=20, ge=1, le=100)


class SceneSearchResponse(BaseModel):
    query: str
    results_count: int
    results: List[VisualSceneResult]


class TranscriptSearchResponse(BaseModel):
    query: str
    results_count: int
    results: List[TranscriptSearchResultItem]


class CapabilityStatus(BaseModel):
    name: str
    status: str # 'active', 'fallback', 'unavailable'
    provider: str
    description: str
    is_optional: bool = True


class AnalysisStatusResponse(BaseModel):
    project_id: str
    asset_id: Optional[str] = None
    is_analyzed: bool
    scenes_detected: int
    transcript_segments_count: int
    words_count: int
    speakers_detected: List[str] = Field(default_factory=list)
    capabilities: List[CapabilityStatus]
    analyzed_at: Optional[datetime] = None
