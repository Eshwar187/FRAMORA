"""
FRAMORA AI Edit Agent Unit & Integration Tests (Phase 2J.2).
Validates natural-language editing instructions, multi-step compound planning,
silence removal, repeated take reduction, hook generation, aspect ratio conversion,
zero-fabrication unsupported request rejection, atomic plan execution,
conversational refinement, and instant checkpoint undo.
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
from ai.schemas import (
    PlanGenerateRequest, PlanApplyRequest, PlanReviseRequest,
    PlanUndoRequest, EditPlan, PlanExecutionResult, PlanUndoResult
)
from ai.context_builder import build_project_context, ProjectContext
from ai.validator import TimelineValidator
from ai.planner import RuleBasedPlanGenerator, AIPlannerService, ai_planner_service


TEST_DB_URL = "sqlite:///:memory:"


@pytest.fixture
def db_session():
    """Sets up an isolated in-memory SQLite database with rich multimodal media metadata."""
    engine = create_engine(TEST_DB_URL, echo=False)
    Base.metadata.create_all(engine)
    SessionLocal = sessionmaker(bind=engine)
    session = SessionLocal()

    # 1. Create Project
    proj = TimelineRepository.create_project(
        session=session,
        title="Phase 2J2 AI Edit Agent Test Project",
        fps_numerator=30,
        fps_denominator=1,
        width=1920,
        height=1080
    )
    session.commit()

    seq = session.query(Sequence).filter_by(project_id=proj.id).one()
    seq.duration_frames = 900  # 30 seconds
    session.commit()

    v1 = session.query(Track).filter_by(sequence_id=seq.id, track_identifier="V1").one()
    a1 = session.query(Track).filter_by(sequence_id=seq.id, track_identifier="A1").one()

    # 2. Create Source Media Asset
    asset = MediaAssetRepository.create_media_asset(
        session=session,
        project_id=proj.id,
        original_filename="interview_take.mp4",
        content_sha256="fa43210987654321fa43210987654321fa43210987654321fa43210987654321",
        file_size_bytes=5242880,
        duration_seconds=30.0,
        width=1920,
        height=1080,
        fps_num=30,
        fps_den=1
    )
    session.commit()

    # 3. Create Timeline Clips
    clip1 = Clip(
        id=str(uuid.uuid4()),
        track_id=v1.id,
        asset_id=asset.id,
        name="Intro Take 1",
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
        name="Body Take 2",
        timeline_start_frame=300,
        timeline_duration_frames=600,  # 20s
        source_in_pts=900000,
        source_out_pts=2700000,
        source_stream_timebase_num=1,
        source_stream_timebase_den=90000,
        volume_db=0.0
    )
    audio_clip = Clip(
        id=str(uuid.uuid4()),
        track_id=a1.id,
        asset_id=asset.id,
        name="Dialogue Track",
        timeline_start_frame=0,
        timeline_duration_frames=900,  # 30s
        source_in_pts=0,
        source_out_pts=2700000,
        source_stream_timebase_num=1,
        source_stream_timebase_den=90000,
        volume_db=0.0
    )
    session.add_all([clip1, clip2, audio_clip])
    session.commit()

    # 4. Create Transcript Segments (Speech phrases with false starts)
    seg1 = MediaSegment(
        id=str(uuid.uuid4()),
        asset_id=asset.id,
        segment_type="speech_phrase",
        start_pts=0,
        end_pts=144000,
        timebase_num=1,
        timebase_den=48000,
        speaker_id="SPEAKER_00",
        transcript_text="So today we will um talk about AI. Let me start over.",
        confidence_score=0.92
    )
    seg2 = MediaSegment(
        id=str(uuid.uuid4()),
        asset_id=asset.id,
        segment_type="speech_phrase",
        start_pts=240000,  # Silence from 3.0s (144000) to 5.0s (240000)
        end_pts=480000,
        timebase_num=1,
        timebase_den=48000,
        speaker_id="SPEAKER_00",
        transcript_text="So today we will actually talk about deep learning.",
        confidence_score=0.95
    )
    # Visual hook scene
    hook_seg = MediaSegment(
        id=str(uuid.uuid4()),
        asset_id=asset.id,
        segment_type="visual_scene",
        start_pts=576000,
        end_pts=768000,
        timebase_num=1,
        timebase_den=48000,
        visual_description="Cinematic dynamic product reveal",
        motion_score=0.85,
        confidence_score=0.98
    )
    session.add_all([seg1, seg2, hook_seg])
    session.commit()

    # 5. Create Transcript Words
    words_data = [
        ("So", 0.6, 0.9, seg1.id),
        ("today", 1.0, 1.4, seg1.id),
        ("we", 1.5, 1.7, seg1.id),
        ("will", 1.3, 1.5, seg1.id),
        ("um", 1.6, 1.9, seg1.id),      # Filler word
        ("talk", 2.0, 2.3, seg1.id),
        ("about", 2.3, 2.6, seg1.id),
        ("AI", 2.6, 2.9, seg1.id),
        ("So", 5.0, 5.4, seg2.id),      # Repeated take
        ("today", 5.5, 5.7, seg2.id),
        ("we", 5.8, 6.0, seg2.id),
        ("will", 6.1, 6.4, seg2.id),
        ("actually", 6.5, 6.9, seg2.id), # Filler word
        ("talk", 7.0, 7.3, seg2.id),
        ("about", 7.4, 7.6, seg2.id),
        ("deep", 7.7, 8.0, seg2.id),
        ("learning", 8.1, 8.6, seg2.id)
    ]
    for w_text, s_sec, e_sec, sid in words_data:
        w = TranscriptWord(
            id=str(uuid.uuid4()),
            asset_id=asset.id,
            segment_id=sid,
            word=w_text,
            cleaned_word=w_text.lower().strip(".,!?"),
            start_audio_pts=int(s_sec * 48000),
            end_audio_pts=int(e_sec * 48000),
            audio_timebase_num=1,
            audio_timebase_den=48000,
            confidence=0.95
        )
        session.add(w)
    session.commit()

    yield session
    session.close()
    Base.metadata.drop_all(engine)


def test_plan_silence_removal(db_session):
    """Verifies that silence removal identifies speech gaps and proposes valid ripple trim operations."""
    proj = db_session.query(Project).first()
    context = build_project_context(db_session, proj.id)
    assert context is not None

    plan = ai_planner_service.create_edit_plan(
        instruction="Remove silences longer than 0.6 seconds",
        context=context
    )

    assert plan.is_supported is True
    assert plan.intent_detected in ("silence_removal", "remove_silence")
    assert len(plan.operations) > 0
    assert plan.validation.is_valid is True
    assert plan.preview.net_duration_change_seconds < 0


def test_plan_repeated_takes(db_session):
    """Verifies detection of false starts/repeated takes in speech transcript."""
    proj = db_session.query(Project).first()
    context = build_project_context(db_session, proj.id)

    plan = ai_planner_service.create_edit_plan(
        instruction="Remove repeated takes",
        context=context
    )

    assert plan.is_supported is True
    assert plan.intent_detected == "remove_repeated_takes"
    assert len(plan.operations) > 0
    assert plan.confidence_score >= 0.8
    assert "repeated take" in plan.explanation.lower()


def test_plan_tighten_intro_and_opening_hook(db_session):
    """Verifies tightening the intro trims dead air before speech, and opening hook plans insert hook."""
    proj = db_session.query(Project).first()
    context = build_project_context(db_session, proj.id)

    # Tighten intro
    plan_intro = ai_planner_service.create_edit_plan(
        instruction="Tighten the introduction",
        context=context
    )
    assert plan_intro.is_supported is True
    assert plan_intro.intent_detected == "tighten_intro"

    # Stronger opening hook
    plan_hook = ai_planner_service.create_edit_plan(
        instruction="Create a stronger opening hook from the best statement",
        context=context
    )
    assert plan_hook.is_supported is True
    assert plan_hook.intent_detected == "create_opening_hook"


def test_plan_filler_words_removal(db_session):
    """Verifies filler words ('um', 'uh', 'actually') are detected and targeted for trimming."""
    proj = db_session.query(Project).first()
    context = build_project_context(db_session, proj.id)

    plan = ai_planner_service.create_edit_plan(
        instruction="Remove filler words like um and uh",
        context=context
    )

    assert plan.is_supported is True
    assert plan.intent_detected == "remove_filler_words"
    assert len(plan.operations) > 0
    assert "filler" in plan.explanation.lower()


def test_plan_aspect_ratio_punchin(db_session):
    """Verifies converting to 9:16 vertical adds set_transform operations to center speaker."""
    proj = db_session.query(Project).first()
    context = build_project_context(db_session, proj.id)

    plan = ai_planner_service.create_edit_plan(
        instruction="Convert to vertical 9:16 aspect ratio",
        context=context
    )

    assert plan.is_supported is True
    assert plan.intent_detected == "convert_aspect_ratio"
    assert any(op.type == "set_transform" for op in plan.operations)


def test_plan_compound_multi_step_instruction(db_session):
    """Verifies handling compound instructions joined by 'and'."""
    proj = db_session.query(Project).first()
    context = build_project_context(db_session, proj.id)

    plan = ai_planner_service.create_edit_plan(
        instruction="Trim the first clip to 8 seconds and set volume to -6dB",
        context=context
    )

    assert plan.is_supported is True
    assert plan.intent_detected == "multi_step_compound_edit"
    assert len(plan.operations) >= 2


def test_plan_unsupported_request_rejection(db_session):
    """Zero-Fabrication test: explicitly rejects capabilities not supported by local engine."""
    proj = db_session.query(Project).first()
    context = build_project_context(db_session, proj.id)

    plan = ai_planner_service.create_edit_plan(
        instruction="Synthesize a deepfake avatar of someone",
        context=context
    )

    assert plan.is_supported is False
    assert plan.intent_detected == "unsupported_instruction"
    assert len(plan.operations) == 0
    assert len(plan.unsupported_actions) > 0
    assert "not currently recognized" in plan.explanation.lower() or "unsupported" in plan.explanation.lower()


def test_conversational_plan_revision(db_session):
    """Verifies revising a plan conversationally refines the proposed operations."""
    proj = db_session.query(Project).first()
    context = build_project_context(db_session, proj.id)

    # Initial plan: trim first clip to 10s
    plan1 = ai_planner_service.create_edit_plan(
        instruction="Trim the first clip to 10 seconds",
        context=context
    )
    assert plan1.is_supported is True

    # Revise plan: change trim target to 6 seconds
    revised_plan = ai_planner_service.revise_plan(
        plan_id=plan1.plan_id,
        feedback="Actually trim the first clip to 6 seconds instead",
        context=context,
        conversation_history=[
            {"role": "user", "content": "Trim the first clip to 10 seconds"},
            {"role": "assistant", "content": plan1.explanation, "plan_id": plan1.plan_id}
        ]
    )

    assert revised_plan is not None
    assert revised_plan.conversation_turn == 3
    assert revised_plan.is_supported is True
    # Initial timeline duration 30.0s - 4.0s (trimmed from 10s to 6s) = 26.0s
    assert revised_plan.preview.proposed_duration_seconds == 26.0
    assert revised_plan.preview.net_duration_change_seconds == -4.0


def test_plan_atomic_application_and_undo(db_session):
    """Verifies atomic plan application to database, optimistic concurrency check, and instant undo."""
    proj = db_session.query(Project).first()
    context = build_project_context(db_session, proj.id)
    initial_version = context.version_number

    plan = ai_planner_service.create_edit_plan(
        instruction="Set volume to -6dB",
        context=context
    )
    assert plan.is_supported is True
    assert len(plan.operations) > 0

    # 1. Apply plan
    result = ai_planner_service.apply_plan(
        session=db_session,
        plan_id=plan.plan_id,
        base_version=initial_version
    )
    assert result.status == "applied"
    assert result.applied_version == initial_version + 1
    assert result.operations_count == len(plan.operations)

    # 2. Generate a new plan to test optimistic concurrency conflict on stale base version
    stale_plan = ai_planner_service.create_edit_plan(
        instruction="Set volume to -3dB",
        context=context
    )
    stale_result = ai_planner_service.apply_plan(
        session=db_session,
        plan_id=stale_plan.plan_id,
        base_version=initial_version  # Stale! Project is now at initial_version + 1
    )
    assert stale_result.status == "conflict"

    # 3. Undo applied plan
    undo_result = ai_planner_service.undo_plan(
        session=db_session,
        project_id=proj.id,
        target_version=initial_version
    )
    assert undo_result.status == "restored"
    assert undo_result.restored_version == initial_version + 2  # New checkpoint created by restore
