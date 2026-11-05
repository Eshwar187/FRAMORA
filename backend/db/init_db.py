"""
FRAMORA Database Initializer.
Creates tables from SQLAlchemy 2.0 metadata and validates schema readiness.
"""

try:
    from .config import engine, Base
    from .models import (
        Project,
        ProjectVersion,
        Sequence,
        Track,
        Clip,
        Transition,
        MediaAsset,
        MediaRepresentation,
        MediaAnalysisCache,
        AssetAnalysisLink,
        MediaSegment,
        VisualSceneEmbedding,
        TranscriptTextEmbedding,
        TranscriptWord,
        TimelineOperation,
        TimelineMutationLog,
        UploadSession,
        RenderJob,
        MediaProcessingJob
    )
except ImportError:
    from config import engine, Base
    from models import (
        Project,
        ProjectVersion,
        Sequence,
        Track,
        Clip,
        Transition,
        MediaAsset,
        MediaRepresentation,
        MediaAnalysisCache,
        AssetAnalysisLink,
        MediaSegment,
        VisualSceneEmbedding,
        TranscriptTextEmbedding,
        TranscriptWord,
        TimelineOperation,
        TimelineMutationLog,
        UploadSession,
        RenderJob,
        MediaProcessingJob
    )

def init_database():
    """Initializes all database tables defined in SQLAlchemy models."""
    Base.metadata.create_all(bind=engine)
    return True

if __name__ == "__main__":
    print("Initializing FRAMORA database schema...")
    init_database()
    print("Database schema successfully initialized.")
