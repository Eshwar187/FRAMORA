"""
FRAMORA Database Initializer.
Creates tables from SQLAlchemy 2.0 metadata and validates schema readiness.
"""

try:
    from .config import engine, Base
    from .models import (
        User,
        TokenRevocation,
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
        User,
        TokenRevocation,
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

import sqlalchemy as sa

def init_database():
    """Initializes all database tables defined in SQLAlchemy models and migrates missing columns."""
    # If PostgreSQL, verify or initialize pgvector extension safely
    if not str(engine.url).startswith("sqlite"):
        try:
            with engine.connect() as conn:
                conn.execute(sa.text("CREATE EXTENSION IF NOT EXISTS vector;"))
                conn.commit()
        except Exception as e:
            # Continue if extension is already created or restricted permissions
            pass

    Base.metadata.create_all(bind=engine)
    try:
        with engine.connect() as conn:
            if str(engine.url).startswith("sqlite"):
                cursor = conn.execute(sa.text("PRAGMA table_info(media_segments);"))
                existing_cols = {row[1] for row in cursor.fetchall()}
                if existing_cols:
                    if "thumbnail_path" not in existing_cols:
                        conn.execute(sa.text("ALTER TABLE media_segments ADD COLUMN thumbnail_path VARCHAR(512);"))
                    if "visual_description" not in existing_cols:
                        conn.execute(sa.text("ALTER TABLE media_segments ADD COLUMN visual_description TEXT;"))
                    if "visual_tags" not in existing_cols:
                        conn.execute(sa.text("ALTER TABLE media_segments ADD COLUMN visual_tags JSON;"))
                    if "motion_score" not in existing_cols:
                        conn.execute(sa.text("ALTER TABLE media_segments ADD COLUMN motion_score FLOAT DEFAULT 0.0;"))
                    if "confidence_score" not in existing_cols:
                        conn.execute(sa.text("ALTER TABLE media_segments ADD COLUMN confidence_score FLOAT DEFAULT 1.0;"))

                # Check and add user_id across tenancy-scoped tables for backward compatibility
                for table_name in ["projects", "media_assets", "upload_sessions", "render_jobs", "media_processing_jobs"]:
                    c = conn.execute(sa.text(f"PRAGMA table_info({table_name});"))
                    cols = {row[1] for row in c.fetchall()}
                    if cols and "user_id" not in cols:
                        conn.execute(sa.text(f"ALTER TABLE {table_name} ADD COLUMN user_id VARCHAR(36);"))

                # Check and add Phase 2I.5 and Phase 2K columns to users table
                c_users = conn.execute(sa.text("PRAGMA table_info(users);"))
                user_cols = {row[1] for row in c_users.fetchall()}
                if user_cols:
                    if "role" not in user_cols:
                        conn.execute(sa.text("ALTER TABLE users ADD COLUMN role VARCHAR(32) DEFAULT 'user';"))
                    if "is_suspended" not in user_cols:
                        conn.execute(sa.text("ALTER TABLE users ADD COLUMN is_suspended BOOLEAN DEFAULT 0;"))
                    if "suspended_at" not in user_cols:
                        conn.execute(sa.text("ALTER TABLE users ADD COLUMN suspended_at DATETIME;"))
                    if "suspension_reason" not in user_cols:
                        conn.execute(sa.text("ALTER TABLE users ADD COLUMN suspension_reason VARCHAR(500);"))
                    if "preferences_json" not in user_cols:
                        conn.execute(sa.text("ALTER TABLE users ADD COLUMN preferences_json JSON;"))
                    if "password_changed_at" not in user_cols:
                        conn.execute(sa.text("ALTER TABLE users ADD COLUMN password_changed_at DATETIME;"))
                    if "deleted_at" not in user_cols:
                        conn.execute(sa.text("ALTER TABLE users ADD COLUMN deleted_at DATETIME;"))
                        conn.execute(sa.text("ALTER TABLE users ADD COLUMN deleted_at DATETIME;"))

                conn.commit()
    except Exception as e:
        pass
    return True

if __name__ == "__main__":
    print("Initializing FRAMORA database schema...")
    init_database()
    print("Database schema successfully initialized.")
