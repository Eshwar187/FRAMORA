"""
FRAMORA AI Edit Planner Unit & Integration Tests (Phase 2D).
Tests natural language parsing, validation invariants, sequential simulation,
unsupported prompt rejection, base version locking, and persistent execution.
"""

import os
import uuid
import pytest
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

from db.models import (
    Base, Project, Sequence, Track, Clip, MediaAsset, MediaSegment, TranscriptWord
)
from db.repository import TimelineRepository, MediaAssetRepository
from db.schemas import ProjectCreateRequest, TimelineSaveRequest
from ai.schemas import (
    PlanGenerateRequest, PlanApplyRequest, EditPlan, PlanExecutionResult
)
from ai.context_builder import build_project_context, ProjectContext
from ai.validator import TimelineValidator
from ai.planner import RuleBasedPlanGenerator, AIPlannerService, ai_planner_service


TEST_DB_URL = "sqlite:///:memory:"


@pytest.fixture
def db_session():
    """Sets up an isolated in-memory SQLite database populated with standard test timeline."""
    engine = create_engine(TEST_DB_URL, echo=False)
    Base.metadata.create_all(engine)
    SessionLocal = sessionmaker(bind=engine)
    session = SessionLocal()

    # 1. Create Project (automatically creates sequence and default V1, A1, CC1, G1 tracks)
    proj = TimelineRepository.create_project(
        session=session,
        title="AI Planner Test Project",
        fps_numerator=30,
        fps_denominator=1,
        width=1080,
        height=1920
    )
    session.commit()

    seq = session.query(Sequence).filter_by(project_id=proj.id).one()
    seq.duration_frames = 900  # 30 seconds
    session.commit()

    v1 = session.query(Track).filter_by(sequence_id=seq.id, track_identifier="V1").one()
    a1 = session.query(Track).filter_by(sequence_id=seq.id, track_identifier="A1").one()
    cc1 = session.query(Track).filter_by(sequence_id=seq.id, track_identifier="CC1").one()

    # 2. Create Source Media Asset
    asset = MediaAssetRepository.create_media_asset(
        session=session,
        project_id=proj.id,
        original_filename="sample_clip.mp4",
        content_sha256="abc1234567890123456789012345678901234567890123456789012345678901",
        file_size_bytes=1048576,
        duration_seconds=30.0,
        width=1080,
        height=1920,
        fps_num=30,
        fps_den=1
    )
    session.commit()

    # 3. Create Clips on V1 and A1
    clip1 = Clip(
        id=str(uuid.uuid4()),
        track_id=v1.id,
        asset_id=asset.id,
        name="Opening Clip",
        timeline_start_frame=0,
        timeline_duration_frames=300,  # 10s
        source_in_pts=0,
        source_out_pts=900000,
        source_stream_timebase_num=1,
        source_stream_timebase_den=90000,
        volume_db=0.0
    )
    clip2 = Clip(
        id=str(uuid.uuid4()),
        track_id=v1.id,
        asset_id=asset.id,
        name="Second Clip",
        timeline_start_frame=300,
        timeline_duration_frames=450,  # 15s
        source_in_pts=900000,
        source_out_pts=2250000,
        source_stream_timebase_num=1,
        source_stream_timebase_den=90000,
        volume_db=0.0
    )
    audio_clip = Clip(
        id=str(uuid.uuid4()),
        track_id=a1.id,
        asset_id=asset.id,
        name="Voice Track",
        timeline_start_frame=0,
        timeline_duration_frames=750,
        source_in_pts=0,
        source_out_pts=750000,
        source_stream_timebase_num=1,
        source_stream_timebase_den=30000,
        volume_db=-1.5
    )
    session.add_all([clip1, clip2, audio_clip])
    session.commit()

    # 4. Add Transcript Words with a leading silence
    words = [
        TranscriptWord(
            id=str(uuid.uuid4()),
            asset_id=asset.id,
            word="Welcome",
            cleaned_word="welcome",
            start_audio_pts=15000,  # 0.5s pause before speech starts
            end_audio_pts=25000,
            audio_timebase_num=1,
            audio_timebase_den=30000,
            confidence=0.98
        ),
        TranscriptWord(
            id=str(uuid.uuid4()),
            asset_id=asset.id,
            word="everyone",
            cleaned_word="everyone",
            start_audio_pts=26000,
            end_audio_pts=35000,
            audio_timebase_num=1,
            audio_timebase_den=30000,
            confidence=0.95
        ),
        TranscriptWord(
            id=str(uuid.uuid4()),
            asset_id=asset.id,
            word="today",
            cleaned_word="today",
            start_audio_pts=36000,
            end_audio_pts=45000,
            audio_timebase_num=1,
            audio_timebase_den=30000,
            confidence=0.99
        )
    ]
    session.add_all(words)
    session.commit()

    yield session

    session.close()
    Base.metadata.drop_all(engine)


class TestAIEditPlanner:
    """Validates NLP intent parsing, validation checks, and execution behavior."""

    def test_context_builder(self, db_session):
        proj = db_session.query(Project).first()
        ctx = build_project_context(db_session, proj.id)
        assert ctx is not None
        assert ctx.project.id == proj.id
        assert len(ctx.tracks) >= 3
        assert len(ctx.clips) == 3
        assert len(ctx.words) == 3
        assert ctx.duration_seconds == 30.0

        v1_clips = ctx.get_track_clips(ctx.find_track("V1").id)
        assert len(v1_clips) == 2
        assert v1_clips[0].name == "Opening Clip"

    def test_trim_clip_intent(self, db_session):
        proj = db_session.query(Project).first()
        ctx = build_project_context(db_session, proj.id)

        generator = RuleBasedPlanGenerator()
        is_supported, intent, explanation, ops, warnings, unsupported = generator.generate("Trim the first clip to 5 seconds", ctx)
        assert is_supported is True
        assert intent == "trim_clip"
        assert len(ops) == 1
        op = ops[0]
        assert op.type == "trim_clip"
        assert op.parameters["new_duration_frames"] == 150  # 5s * 30fps

    def test_silence_removal_intent(self, db_session):
        proj = db_session.query(Project).first()
        ctx = build_project_context(db_session, proj.id)

        generator = RuleBasedPlanGenerator()
        is_supported, intent, explanation, ops, warnings, unsupported = generator.generate("Remove the silence from the first 10 seconds", ctx)
        assert is_supported is True
        assert intent == "silence_removal"
        assert len(ops) == 1
        assert ops[0].type == "trim_clip"

    def test_move_clip_intent(self, db_session):
        proj = db_session.query(Project).first()
        ctx = build_project_context(db_session, proj.id)

        generator = RuleBasedPlanGenerator()
        is_supported, intent, explanation, ops, warnings, unsupported = generator.generate("Move this clip after the second clip", ctx)
        assert is_supported is True
        assert intent == "move_clip"
        assert len(ops) == 1
        assert ops[0].parameters["new_start_frame"] == 750  # Clip 2 ends at frame 750

    def test_highlight_intent(self, db_session):
        proj = db_session.query(Project).first()
        ctx = build_project_context(db_session, proj.id)

        generator = RuleBasedPlanGenerator()
        is_supported, intent, explanation, ops, warnings, unsupported = generator.generate("Create a 30-second highlight from the most interesting section", ctx)
        assert is_supported is True
        assert intent == "highlight_creation"
        assert len(ops) == 1
        assert ops[0].type == "trim_clip"

    def test_generate_captions_intent(self, db_session):
        proj = db_session.query(Project).first()
        ctx = build_project_context(db_session, proj.id)

        generator = RuleBasedPlanGenerator()
        is_supported, intent, explanation, ops, warnings, unsupported = generator.generate("Add a caption track and generate captions from the transcript", ctx)
        assert is_supported is True
        assert intent == "generate_captions"
        assert len(ops) >= 1
        assert ops[0].type == "insert_clip"
        assert "Caption:" in ops[0].parameters["name"]

    def test_audio_volume_intent(self, db_session):
        proj = db_session.query(Project).first()
        ctx = build_project_context(db_session, proj.id)

        generator = RuleBasedPlanGenerator()
        is_supported, intent, explanation, ops, warnings, unsupported = generator.generate("Set volume to -6dB", ctx)
        assert is_supported is True
        assert intent == "set_audio_volume"
        assert len(ops) == 1
        assert ops[0].parameters["volume_db"] == -6.0

    def test_split_clip_intent(self, db_session):
        proj = db_session.query(Project).first()
        ctx = build_project_context(db_session, proj.id)

        generator = RuleBasedPlanGenerator()
        is_supported, intent, explanation, ops, warnings, unsupported = generator.generate("Split first clip at 4 seconds", ctx)
        assert is_supported is True
        assert intent == "split_clip"
        assert len(ops) == 1
        assert ops[0].parameters["split_frame"] == 120  # 4s * 30fps

    def test_unsupported_intent_rejection(self, db_session):
        proj = db_session.query(Project).first()
        ctx = build_project_context(db_session, proj.id)

        generator = RuleBasedPlanGenerator()
        is_supported, intent, explanation, ops, warnings, unsupported = generator.generate("Render a 3D animated dragon breathing fire", ctx)
        assert is_supported is False
        assert intent == "unsupported_instruction"
        assert len(ops) == 0
        assert "not currently recognized" in explanation

    def test_plan_validation_and_preview(self, db_session):
        proj = db_session.query(Project).first()
        ctx = build_project_context(db_session, proj.id)

        planner = AIPlannerService()
        plan = planner.create_edit_plan("Trim first clip to 5 seconds", ctx)

        assert plan.is_supported is True
        assert plan.validation.is_valid is True
        assert len(plan.validation.errors) == 0
        assert plan.preview.initial_duration_frames == 900
        assert plan.preview.operations_count == 1
        assert len(plan.preview.before_after_descriptions) == 1
        assert plan.preview.before_after_descriptions[0].entity_type == "clip"

    def test_apply_plan_success(self, db_session):
        proj = db_session.query(Project).first()
        ctx = build_project_context(db_session, proj.id)

        planner = AIPlannerService()
        plan = planner.create_edit_plan("Trim first clip to 5 seconds", ctx)

        result = planner.apply_plan(
            session=db_session,
            plan_id=plan.plan_id,
            base_version=proj.current_version_number
        )

        assert result.status == "applied"
        assert result.applied_version == 2
        assert result.operations_count == 1

        # Verify database was mutated
        updated_proj = db_session.query(Project).filter_by(id=proj.id).first()
        assert updated_proj.current_version_number == 2

    def test_apply_plan_version_conflict_409(self, db_session):
        proj = db_session.query(Project).first()
        ctx = build_project_context(db_session, proj.id)

        planner = AIPlannerService()
        plan = planner.create_edit_plan("Trim first clip to 5 seconds", ctx)

        # Deliberately supply an outdated base_version
        result = planner.apply_plan(
            session=db_session,
            plan_id=plan.plan_id,
            base_version=999
        )

        assert result.status == "conflict"
        assert result.applied_version is None
        assert "modified" in result.message.lower()
