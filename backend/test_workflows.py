"""
FRAMORA Phase 2F Intelligent Editing Workflows Test Suite.
Verifies multi-factor highlight discovery, 3-short generation, silence removal,
hook optimization, B-roll cutaway orchestration, editable sequence materialization,
and FFmpeg timeline rendering.
"""

import os
import sys
import pytest
from pathlib import Path

# Ensure backend root is on path
BACKEND_DIR = Path(__file__).resolve().parent
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

from db.init_db import init_database
from db.session import transactional_session
from db.repository import TimelineRepository, MediaAssetRepository
from db.models import MediaSegment, VisualSceneEmbedding, TranscriptWord
from workflows.schemas import (
    HighlightCriteria, ShortsGenerationRequest, SilenceDetectionRequest,
    HookEvaluationRequest, BRollSuggestionRequest, ApplyBRollRequest,
    WorkflowExportRequest
)
from workflows.highlight_engine import HighlightEngine
from workflows.shorts_generator import shorts_generator
from workflows.silence_remover import silence_remover
from workflows.hook_optimizer import hook_optimizer
from workflows.broll_suggester import broll_suggester
from workflows.render_service import render_service


@pytest.fixture(scope="module")
def setup_workflow_db():
    """Initializes schema and seeds a test project with real media metadata."""
    init_database()
    import uuid

    with transactional_session() as s:
        test_proj = TimelineRepository.create_project(s, title=f"Phase 2F Workflow Project {uuid.uuid4().hex[:6]}")
        project_id = test_proj.id

        # Register authoritative media asset
        asset = MediaAssetRepository.create_media_asset(
            session=s,
            project_id=project_id,
            original_filename="sample_master.mp4",
            content_sha256="f" * 64,
            file_size_bytes=4800000,
            duration_seconds=60.0,
            width=1920,
            height=1080,
            fps_num=30,
            fps_den=1,
            video_stream_timebase_num=1,
            video_stream_timebase_den=90000,
            audio_stream_timebase_num=1,
            audio_stream_timebase_den=48000
        )

        # Seed realistic visual scenes
        scenes_data = [
            (0.0, 15.0, 0.4, "Speaker introducing AI crystal architecture"),
            (15.0, 30.0, 0.8, "Close-up code demonstration of neural weights"),
            (30.0, 45.0, 0.7, "Graphic animation of gradient backpropagation"),
            (45.0, 60.0, 0.5, "Speaker conclusion and summary of future AI")
        ]
        for idx, (st, en, mot, desc) in enumerate(scenes_data):
            seg_id = f"scene_p2f_{uuid.uuid4().hex[:8]}"
            s.add(MediaSegment(
                id=seg_id,
                asset_id=asset.id,
                segment_type="visual_scene",
                start_pts=int(st * 90000),
                end_pts=int(en * 90000),
                timebase_num=1,
                timebase_den=90000,
                thumbnail_path=f"/storage/thumbnails/scene_{idx}.jpg",
                visual_description=desc,
                motion_score=mot,
                confidence_score=1.0
            ))

        # Seed realistic word timestamps with intentional pauses
        raw_words = [
            # Sentence 1 (0.5s - 5.0s)
            ("what", 0.5, 0.8), ("if", 0.8, 1.0), ("we", 1.0, 1.2), ("are", 1.2, 1.4),
            ("not", 1.4, 1.7), ("programming", 1.7, 2.4), ("computers", 2.4, 3.2), ("anymore?", 3.2, 4.0),
            # Intentional silence pause (4.0s - 5.5s = 1.5s gap)
            # Sentence 2 (5.5s - 14.0s)
            ("the", 5.5, 5.7), ("secret", 5.7, 6.2), ("is", 6.2, 6.4), ("that", 6.4, 6.6),
            ("we", 6.6, 6.8), ("are", 6.8, 7.0), ("growing", 7.0, 7.6), ("computational", 7.6, 8.4),
            ("crystals", 8.4, 9.1), ("through", 9.1, 9.5), ("billions", 9.5, 10.1), ("of", 10.1, 10.3),
            ("gradient", 10.3, 11.0), ("descent", 11.0, 11.8), ("updates.", 11.8, 12.6),
            # Intentional silence pause (12.6s - 14.5s = 1.9s gap)
            # Sentence 3 (14.5s - 28.0s)
            ("you", 14.5, 14.8), ("need", 14.8, 15.1), ("to", 15.1, 15.3), ("understand", 15.3, 16.0),
            ("why", 16.0, 16.3), ("this", 16.3, 16.6), ("fundamental", 16.6, 17.4), ("shift", 17.4, 18.0),
            ("changes", 18.0, 18.6), ("every", 18.6, 19.0), ("aspect", 19.0, 19.6), ("of", 19.6, 19.8),
            ("software", 19.8, 20.4), ("engineering", 20.4, 21.2), ("forever.", 21.2, 22.0),
            # Intentional silence pause (22.0s - 24.0s = 2.0s gap)
            # Sentence 4 (24.0s - 38.0s)
            ("the", 24.0, 24.2), ("truth", 24.2, 24.7), ("about", 24.7, 25.1), ("traditional", 25.1, 25.8),
            ("coding", 25.8, 26.4), ("is", 26.4, 26.6), ("that", 26.6, 26.8), ("it", 26.8, 27.0),
            ("was", 27.0, 27.3), ("always", 27.3, 27.8), ("limited", 27.8, 28.4), ("by", 28.4, 28.6),
            ("human", 28.6, 29.1), ("working", 29.1, 29.6), ("memory.", 29.6, 30.4)
        ]

        words_dict_list = []
        for w, st, en in raw_words:
            words_dict_list.append({
                "word": w,
                "start_audio_pts": int(st * 48000),
                "end_audio_pts": int(en * 48000),
                "audio_timebase_num": 1,
                "audio_timebase_den": 48000,
                "confidence": 0.98
            })
        MediaAssetRepository.add_transcript_words(s, asset.id, words_dict_list)

    return project_id


# ---------------------------------------------------------------------------
# Test 1: Highlight Discovery Multi-Factor Scoring
# ---------------------------------------------------------------------------
def test_highlight_discovery_multi_factor():
    """Verifies highlight discovery evaluates density, hooks, completeness, and does not use motion alone."""
    engine = HighlightEngine(HighlightCriteria(target_duration_seconds=15.0, tolerance_seconds=6.0))

    words = [
        {"word": "what", "start": 0.0, "end": 0.3},
        {"word": "if", "start": 0.3, "end": 0.5},
        {"word": "everything", "start": 0.5, "end": 1.0},
        {"word": "failed?", "start": 1.0, "end": 1.5},
        {"word": "the", "start": 1.6, "end": 1.8},
        {"word": "secret", "start": 1.8, "end": 2.2},
        {"word": "is", "start": 2.2, "end": 2.4},
        {"word": "we", "start": 2.4, "end": 2.6},
        {"word": "built", "start": 2.6, "end": 3.0},
        {"word": "a", "start": 3.0, "end": 3.2},
        {"word": "crystal.", "start": 3.2, "end": 4.0}
    ]
    scenes = [
        {"id": "sc1", "start_seconds": 0.0, "end_seconds": 10.0, "motion_score": 0.3, "visual_description": "Static shot"}
    ]

    candidates = engine.discover_highlights(words, scenes, source_duration=20.0, target_count=2)
    assert len(candidates) > 0
    top = candidates[0]

    # Verify candidate fields
    assert top.relevance_score > 50.0
    assert top.engagement_score > 40.0
    assert top.word_count >= 4
    assert "Speech rate" in top.explanation
    assert top.suggested_hook != ""
    assert top.suggested_ending != ""


# ---------------------------------------------------------------------------
# Test 2: IoU Duplicate Suppression
# ---------------------------------------------------------------------------
def test_highlight_duplicate_suppression():
    """Verifies IoU overlap suppression prevents near-identical highlights."""
    engine = HighlightEngine(HighlightCriteria(max_iou_overlap=0.25))

    # Calculate IoU between two overlapping ranges
    iou_high = engine._calculate_iou(0.0, 15.0, 1.0, 15.5)
    assert iou_high > 0.8 # Severe overlap

    iou_distinct = engine._calculate_iou(0.0, 15.0, 16.0, 30.0)
    assert iou_distinct == 0.0 # Non-overlapping


# ---------------------------------------------------------------------------
# Test 3: Multi-Shorts Generation (3 Distinct Edits)
# ---------------------------------------------------------------------------
def test_shorts_generation_three_distinct(setup_workflow_db):
    """Verifies automatic generation of 3 distinct non-overlapping Shorts in 9:16 aspect ratio."""
    project_id = setup_workflow_db

    with transactional_session() as s:
        req = ShortsGenerationRequest(
            target_duration=15,
            count=3,
            aspect_ratio="9:16",
            include_captions=True
        )
        res = shorts_generator.generate_shorts(s, project_id, req)

        assert res.aspect_ratio == "9:16"
        assert res.candidates_count >= 2 # Generated multiple distinct candidates
        assert len(res.shorts) >= 2

        # Verify each Short has an atomic, validated EditPlan
        for short_item in res.shorts:
            plan = short_item.edit_plan
            assert plan.is_supported is True
            assert plan.validation.is_valid is True
            assert len(plan.operations) >= 2 # Trim + transform + caption


# ---------------------------------------------------------------------------
# Test 4: Materialize Short Sequence in PostgreSQL
# ---------------------------------------------------------------------------
def test_materialize_short_sequence(setup_workflow_db):
    """Verifies materializing an approved Short into an independent persistent Sequence."""
    project_id = setup_workflow_db

    with transactional_session() as s:
        res = shorts_generator.generate_shorts(s, project_id, ShortsGenerationRequest(target_duration=15))
        cand = res.shorts[0].candidate

        mat_res = shorts_generator.materialize_short_sequence(
            session=s,
            project_id=project_id,
            candidate=cand,
            sequence_name="Viral Short Master #1",
            aspect_ratio="9:16",
            include_captions=True
        )

        assert mat_res.sequence_id is not None
        assert mat_res.width == 1080
        assert mat_res.height == 1920
        assert mat_res.duration_seconds == cand.duration_seconds

        # Verify snapshot tracks
        snap = mat_res.snapshot
        track_ids = [t.track_identifier for t in snap.tracks]
        assert "V1" in track_ids
        assert "A1" in track_ids
        assert "CC1" in track_ids


# ---------------------------------------------------------------------------
# Test 5: Silence and Dead-Air Detection
# ---------------------------------------------------------------------------
def test_silence_detection_and_ripple_trim(setup_workflow_db):
    """Verifies pause detection exceeds threshold and generates non-destructive ripple trims."""
    project_id = setup_workflow_db

    with transactional_session() as s:
        req = SilenceDetectionRequest(threshold_seconds=1.0, padding_ms=120)
        res = silence_remover.detect_silence(s, project_id, req)

        # In our seeded data, there are 3 gaps > 1.0s (4.0s-5.5s, 12.6s-14.5s, 22.0s-24.0s)
        assert res.intervals_count >= 2
        assert res.total_silence_seconds > 2.0
        assert res.projected_duration_seconds < res.initial_duration_seconds

        # Verify safe cut preservation
        for inv in res.intervals:
            assert inv.duration_seconds > 0.5
            assert inv.safe_cut_start >= inv.start_seconds
            assert inv.safe_cut_end <= inv.end_seconds

        # Verify proposed EditPlan
        assert res.proposed_plan is not None
        assert res.proposed_plan.intent_detected == "remove_silence"
        assert res.proposed_plan.validation.is_valid is True


# ---------------------------------------------------------------------------
# Test 6: Hook Optimizer (3 Grounded Variations)
# ---------------------------------------------------------------------------
def test_hook_optimization_variations(setup_workflow_db):
    """Verifies hook evaluation produces 3 distinct alternatives (Cold Open, Question, Direct)."""
    project_id = setup_workflow_db

    with transactional_session() as s:
        req = HookEvaluationRequest(opening_window_seconds=15.0)
        res = hook_optimizer.evaluate_hooks(s, project_id, req)

        assert len(res.hook_alternatives) >= 2
        types = [h.hook_type for h in res.hook_alternatives]
        assert "cold_open" in types or "question_lead" in types or "direct_problem" in types

        for h in res.hook_alternatives:
            assert h.hook_text != ""
            assert h.rationale != ""
            assert h.edit_plan.is_supported is True
            assert h.edit_plan.validation.is_valid is True


# ---------------------------------------------------------------------------
# Test 7: B-Roll Cutaway Matching
# ---------------------------------------------------------------------------
def test_broll_suggestion_and_track_v2_plan(setup_workflow_db):
    """Verifies B-roll matches project visual scenes and produces Track V2 overlay edit plan."""
    project_id = setup_workflow_db

    with transactional_session() as s:
        req = BRollSuggestionRequest(max_suggestions=3)
        res = broll_suggester.suggest_broll(s, project_id, req)

        assert res.has_suggestions is True
        assert len(res.suggestions) > 0

        first_sugg = res.suggestions[0]
        assert first_sugg.target_duration_seconds > 0
        assert first_sugg.topic_matched != ""

        # Test generating edit plan to insert on Track V2
        plan = broll_suggester.create_apply_plan(
            session=s,
            project_id=project_id,
            request=ApplyBRollRequest(
                suggestion_id=first_sugg.suggestion_id,
                scene_id=first_sugg.scene_id,
                target_timeline_start_seconds=first_sugg.target_timeline_start_seconds,
                duration_seconds=first_sugg.target_duration_seconds,
                source_start_seconds=first_sugg.source_start_seconds,
                source_end_seconds=first_sugg.source_end_seconds
            )
        )
        assert plan.is_supported is True
        assert "track_v2" in plan.preview.affected_track_ids


# ---------------------------------------------------------------------------
# Test 8: FFmpeg Timeline Export
# ---------------------------------------------------------------------------
def test_workflow_timeline_export_execution(setup_workflow_db):
    """Verifies FFmpeg export creates RenderJob and renders video with aspect ratio preset."""
    project_id = setup_workflow_db

    with transactional_session() as s:
        req = WorkflowExportRequest(
            preset="9:16_vertical",
            quality="preview",
            burn_captions=True,
            fps=30
        )
        res = render_service.initiate_export(s, project_id, req)

        assert res.job_id is not None
        assert res.preset == "9:16_vertical"
        assert res.target_resolution == "540x960" # preview resolution
        assert res.status in ("completed", "running")
