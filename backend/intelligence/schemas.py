"""
FRAMORA Media Intelligence Schemas (Phase 2E / Phase 2J.1).
Defines typed models for visual scene analysis, semantic search, transcript intelligence,
audio characteristics, and model capability reporting.
"""

from datetime import datetime, timezone
from typing import List, Dict, Any, Optional
from pydantic import BaseModel, Field


def utc_now() -> datetime:
    return datetime.now(timezone.utc)


class SilenceInterval(BaseModel):
    """A detected period of silence or pause in the audio stem."""
    start_seconds: float
    end_seconds: float
    duration_seconds: float


class AudioIntelligence(BaseModel):
    """Acoustic metrics including speech density, loudness, and pause regions."""
    duration_seconds: float = 0.0
    speech_density_pct: float = 0.0
    average_rms_db: float = -20.0
    peak_db: float = -6.0
    silence_intervals_count: int = 0
    silence_intervals: List[SilenceInterval] = Field(default_factory=list)
    total_silence_seconds: float = 0.0
    audio_health: str = "optimal" # 'optimal', 'quiet', 'hot'


class VisualSceneResult(BaseModel):
    """A detected visual scene with keyframe, timestamps, aligned dialogue, and semantic understanding."""
    scene_id: str
    asset_id: str
    filename: Optional[str] = None
    scene_index: Optional[int] = None
    start_pts: int
    end_pts: int
    start_seconds: float
    end_seconds: float
    duration_seconds: float
    thumbnail_uri: Optional[str] = None
    visual_description: Optional[str] = None
    visual_tags: List[str] = Field(default_factory=list)
    shot_type: Optional[str] = None # 'close_up', 'medium_shot', 'wide_shot'
    motion_score: float = 0.0
    confidence_score: float = 1.0
    similarity_score: Optional[float] = None
    aligned_transcript: Optional[str] = None
    spoken_words_count: int = 0
    speaker_id: Optional[str] = None
    match_type: Optional[str] = None # 'neural_embedding' | 'transcript_keyword' | 'visual_tag' | 'hybrid'
    match_explanation: Optional[str] = None
    timebase_num: int = 1
    timebase_den: int = 90000


class TranscriptSearchResultItem(BaseModel):
    """A semantically matched transcript phrase or speaker turn."""
    segment_id: Optional[str] = None
    asset_id: str
    filename: Optional[str] = None
    text: str
    start_seconds: float
    end_seconds: float
    duration_seconds: float
    start_pts: int
    end_pts: int
    speaker_id: str = "Speaker 1"
    confidence: float = 1.0
    similarity_score: float = 1.0
    match_type: str = "transcript_keyword"
    match_explanation: Optional[str] = None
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


class FootageSearchRequest(BaseModel):
    """Unified multimodal query across visual scenes, transcripts, and speaker dialogue."""
    query: str = Field(min_length=1, max_length=500, description="e.g. 'creator talking about features', 'close up', 'pricing discussion'")
    limit: int = Field(default=15, ge=1, le=50)
    min_score: float = Field(default=0.0, ge=0.0, le=1.0)
    modality: Optional[str] = Field(default="all", description="'all', 'visual', 'transcript'")


class SceneSearchResponse(BaseModel):
    query: str
    results_count: int
    results: List[VisualSceneResult]


class TranscriptSearchResponse(BaseModel):
    query: str
    results_count: int
    results: List[TranscriptSearchResultItem]


class FootageSearchResponse(BaseModel):
    query: str
    results_count: int
    results: List[VisualSceneResult]
    audio_intelligence: Optional[AudioIntelligence] = None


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
    speech_density_pct: Optional[float] = None
    audio_intelligence: Optional[AudioIntelligence] = None
    analyzed_at: Optional[datetime] = None
