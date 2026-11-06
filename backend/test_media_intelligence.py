"""
FRAMORA Media Intelligence Tests (Phase 2E).
Tests scene boundary detection, PTS timebase mapping, visual embeddings,
speaker diarization, semantic search APIs, capability reporting,
and AI planner media intelligence integration.
"""

import os
import uuid
import pytest
from pathlib import Path
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

from db.models import (
    Base, Project, Sequence, Track, Clip, MediaAsset, MediaSegment,
    VisualSceneEmbedding, TranscriptWord
)
from db.repository import TimelineRepository, MediaAssetRepository
from intelligence.schemas import (
    SceneSearchRequest, TranscriptSearchRequest, AnalysisStatusResponse
)
from intelligence.scene_detector import SceneDetector
from intelligence.visual_analyzer import VisualAnalyzer, visual_analyzer
from intelligence.diarization import SpeakerDiarizer, speaker_diarizer
from intelligence.search_service import MediaSearchService
from ai.context_builder import build_project_context
from ai.planner import RuleBasedPlanGenerator, AIPlannerService

TEST_DB_URL = "sqlite:///:memory:"


@pytest.fixture
def db_session(tmp_path):
    """Sets up an in-memory SQLite database with sample media intelligence records."""
    engine = create_engine(TEST_DB_URL, echo=False)
    Base.metadata.create_all(engine)
    SessionLocal = sessionmaker(bind=engine)
    session = SessionLocal()

    # 1. Project & Sequence
    proj = TimelineRepository.create_project(
        session=session,
        title="Intelligence Test Project",
        fps_numerator=30,
        fps_denominator=1,
        width=1080,
        height=1920
    )
    session.commit()

    seq = session.query(Sequence).filter_by(project_id=proj.id).one()
    seq.duration_frames = 900
    session.commit()

    v1 = session.query(Track).filter_by(sequence_id=seq.id, track_identifier="V1").one()
    a1 = session.query(Track).filter_by(sequence_id=seq.id, track_identifier="A1").one()

    # 2. Source Media Asset
    asset = MediaAssetRepository.create_media_asset(
        session=session,
        project_id=proj.id,
        original_filename="keynote_demo.mp4",
        content_sha256="intelsha256" * 5 + "1234",
        file_size_bytes=5242880,
        duration_seconds=30.0,
        width=1920,
        height=1080,
        fps_num=30,
        fps_den=1,
        video_stream_timebase_num=1,
        video_stream_timebase_den=90000,
        audio_stream_timebase_num=1,
        audio_stream_timebase_den=48000
    )
    session.commit()

    # 3. Clips
    clip1 = Clip(
        id=str(uuid.uuid4()),
        track_id=v1.id,
        asset_id=asset.id,
        name="Keynote Shot",
        timeline_start_frame=0,
        timeline_duration_frames=900,
        source_in_pts=0,
        source_out_pts=2700000,
        source_stream_timebase_num=1,
        source_stream_timebase_den=90000,
        volume_db=0.0
    )
    session.add(clip1)
    session.commit()

    # 4. Visual Scene Segments (Phase 2E)
    # Scene 1: Presentation with laptop
    scene1_id = str(uuid.uuid4())
    s1 = MediaSegment(
        id=scene1_id,
        asset_id=asset.id,
        segment_type="visual_scene",
        start_pts=0,
        end_pts=900000,  # 0.0s to 10.0s
        timebase_num=1,
        timebase_den=90000,
        thumbnail_path="/storage/thumbnails/scene_001.jpg",
        visual_description="Presenter at desk demonstrating coding workflow on a modern laptop computer.",
        visual_tags=["laptop", "computer", "desk", "indoor", "screen", "coding"],
        motion_score=0.45,
        confidence_score=0.98
    )
    v1_emb = VisualSceneEmbedding(
        id=str(uuid.uuid4()),
        segment_id=scene1_id,
        keyframe_pts=225000,
        embedding=visual_analyzer.generate_text_embedding("laptop desk coding screen computer")
    )

    # Scene 2: High motion dynamic product demo
    scene2_id = str(uuid.uuid4())
    s2 = MediaSegment(
        id=scene2_id,
        asset_id=asset.id,
        segment_type="visual_scene",
        start_pts=900000,
        end_pts=2700000,  # 10.0s to 30.0s
        timebase_num=1,
        timebase_den=90000,
        thumbnail_path="/storage/thumbnails/scene_002.jpg",
        visual_description="Dynamic high-contrast close-up with intense lighting and rapid screen motion.",
        visual_tags=["dynamic", "high motion", "vibrant", "close-up", "bright"],
        motion_score=0.88,
        confidence_score=0.95
    )
    v2_emb = VisualSceneEmbedding(
        id=str(uuid.uuid4()),
        segment_id=scene2_id,
        keyframe_pts=1350000,
        embedding=visual_analyzer.generate_text_embedding("dynamic motion bright vibrant energetic")
    )

    # 5. Speaker Turns (Phase 2E Diarization)
    turn1_id = str(uuid.uuid4())
    turn1 = MediaSegment(
        id=turn1_id,
        asset_id=asset.id,
        segment_type="speaker_turn",
        start_pts=0,
        end_pts=480000,  # 0s - 10s (48kHz audio)
        timebase_num=1,
        timebase_den=48000,
        speaker_id="Speaker 1",
        transcript_text="Today we are discussing our product pricing and business strategy."
    )

    turn2_id = str(uuid.uuid4())
    turn2 = MediaSegment(
        id=turn2_id,
        asset_id=asset.id,
        segment_type="speaker_turn",
        start_pts=480000,
        end_pts=1440000,  # 10s - 30s
        timebase_num=1,
        timebase_den=48000,
        speaker_id="Speaker 2",
        transcript_text="Unfortunately the previous experimental architecture project failed before launch."
    )

    session.add_all([s1, v1_emb, s2, v2_emb, turn1, turn2])
    session.commit()

    # 6. Transcript Words
    words = [
        TranscriptWord(
            id=str(uuid.uuid4()),
            asset_id=asset.id,
            word="discussing",
            cleaned_word="discussing",
            start_audio_pts=96000,
            end_audio_pts=120000,
            audio_timebase_num=1,
            audio_timebase_den=48000,
            confidence=0.99
        ),
        TranscriptWord(
            id=str(uuid.uuid4()),
            asset_id=asset.id,
            word="pricing",
            cleaned_word="pricing",
            start_audio_pts=144000,
            end_audio_pts=170000,
            audio_timebase_num=1,
            audio_timebase_den=48000,
            confidence=0.98
        ),
        TranscriptWord(
            id=str(uuid.uuid4()),
            asset_id=asset.id,
            word="failed",
            cleaned_word="failed",
            start_audio_pts=720000,
            end_audio_pts=750000,
            audio_timebase_num=1,
            audio_timebase_den=48000,
            confidence=0.97
        )
    ]
    session.add_all(words)
    session.commit()

    yield session

    session.close()
    Base.metadata.drop_all(engine)


class TestMediaIntelligenceEngine:
    """Verifies scene detection, visual embeddings, diarization, search, and planner grounding."""

    def test_visual_embeddings_normalization_and_similarity(self):
        analyzer = VisualAnalyzer()
        vec_laptop = analyzer.generate_text_embedding("modern laptop on desk")
        vec_computer = analyzer.generate_text_embedding("computer workstation screen")
        vec_nature = analyzer.generate_text_embedding("forest trees mountain sunset")

        assert len(vec_laptop) == 512
        assert len(vec_computer) == 512

        # Laptop and computer should have higher similarity than laptop and mountain
        sim_tech = analyzer.compute_cosine_similarity(vec_laptop, vec_computer)
        sim_nature = analyzer.compute_cosine_similarity(vec_laptop, vec_nature)

        assert sim_tech > sim_nature
        assert 0.0 <= sim_tech <= 1.0

    def test_speaker_diarization_clustering(self):
        diarizer = SpeakerDiarizer()
        sample_words = [
            {"word": "Hello", "start_audio_pts": 0, "end_audio_pts": 10000, "audio_timebase_num": 1, "audio_timebase_den": 48000},
            {"word": "world", "start_audio_pts": 11000, "end_audio_pts": 20000, "audio_timebase_num": 1, "audio_timebase_den": 48000},
            # Pause > 2.0s to simulate speaker turn
            {"word": "Hi", "start_audio_pts": 150000, "end_audio_pts": 160000, "audio_timebase_num": 1, "audio_timebase_den": 48000},
            {"word": "there", "start_audio_pts": 165000, "end_audio_pts": 175000, "audio_timebase_num": 1, "audio_timebase_den": 48000}
        ]
        turns, updated = diarizer.segment_speakers(sample_words, min_pause_gap_seconds=0.8)
        assert len(turns) >= 2
        assert turns[0]["speaker_id"] == "Speaker 1"
        assert len(updated) == 4

    def test_search_visual_scenes(self, db_session):
        proj = db_session.query(Project).first()
        results = MediaSearchService.search_visual_scenes(db_session, proj.id, "laptop computer", limit=5)
        assert len(results) > 0
        top = results[0]
        assert "laptop" in [t.lower() for t in top.visual_tags]
        assert top.start_seconds == 0.0
        assert top.end_seconds == 10.0
        assert top.similarity_score > 0.0

    def test_search_transcript(self, db_session):
        proj = db_session.query(Project).first()
        results = MediaSearchService.search_transcript(db_session, proj.id, "pricing", limit=5)
        assert len(results) > 0
        match = results[0]
        assert "pricing" in match.text.lower()
        assert match.speaker_id == "Speaker 1"
        assert match.start_seconds == 0.0

    def test_get_analysis_status_transparency(self, db_session):
        proj = db_session.query(Project).first()
        status = MediaSearchService.get_analysis_status(db_session, proj.id)
        assert status.is_analyzed is True
        assert status.scenes_detected == 2
        assert len(status.capabilities) >= 4
        # Verify honest reporting of optional models
        cap_names = [c.name for c in status.capabilities]
        assert "OpenCLIP Visual Foundation Model" in cap_names
        assert "FFmpeg Scene Transition Detector" in cap_names

    def test_planner_grounded_visual_scene_instruction(self, db_session):
        proj = db_session.query(Project).first()
        ctx = build_project_context(db_session, proj.id)

        planner = RuleBasedPlanGenerator()
        is_supported, intent, explanation, ops = planner.generate("Find scenes containing a laptop", ctx)
        assert is_supported is True
        assert intent == "visual_scene_search"
        assert len(ops) == 1
        op = ops[0]
        assert op.type == "trim_clip"
        assert op.parameters["new_source_in_pts"] == 0
        assert op.parameters["new_source_out_pts"] == 900000

    def test_planner_grounded_transcript_topic_instruction(self, db_session):
        proj = db_session.query(Project).first()
        ctx = build_project_context(db_session, proj.id)

        planner = RuleBasedPlanGenerator()
        is_supported, intent, explanation, ops = planner.generate("Find the section where the speaker discusses pricing", ctx)
        assert is_supported is True
        assert intent == "transcript_topic_search"
        assert len(ops) == 1
        assert "pricing" in explanation.lower()

    def test_planner_visually_interesting_highlight_instruction(self, db_session):
        proj = db_session.query(Project).first()
        ctx = build_project_context(db_session, proj.id)

        planner = RuleBasedPlanGenerator()
        is_supported, intent, explanation, ops = planner.generate("Create a highlight from the most visually interesting scenes", ctx)
        assert is_supported is True
        assert intent == "visually_interesting_highlight"
        assert len(ops) == 1
        # High motion scene 2 starts at 900000 PTS
        assert ops[0].parameters["new_source_in_pts"] == 900000
