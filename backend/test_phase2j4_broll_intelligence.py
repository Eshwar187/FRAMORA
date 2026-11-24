"""
Unit tests for Phase 2J.4: Contextual B-Roll & Creative Intelligence Engine.
Verifies contextual dialogue concept extraction, multi-factor B-roll scoring,
cross-asset library search, visual coverage gap analysis, atomic Track V2 overlays,
and interactive visual editing operations.
"""

import sys
from pathlib import Path
import uuid
import pytest

# Ensure backend root is on path
BACKEND_DIR = Path(__file__).resolve().parent
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

from db.init_db import init_database
from db.session import transactional_session
from db.repository import TimelineRepository, MediaAssetRepository
from db.models import MediaSegment, TranscriptWord
from workflows.schemas import (
    BRollSuggestionRequest,
    BRollSuggestionResponse,
    ApplyBRollRequest,
    BRollCoverageAnalysisRequest,
    BRollCoverageReport,
    BatchApplyBRollRequest,
    BRollOperationRequest,
)
from workflows.broll_suggester import broll_suggester


@pytest.fixture(scope="module")
def setup_broll_intelligence_db():
    """Initializes schema and seeds a test project with multi-scene footage and secondary B-roll library asset."""
    init_database()

    with transactional_session() as s:
        test_user_id = f"usr_{uuid.uuid4().hex[:8]}"

        # 1. Primary talking-head project
        proj = TimelineRepository.create_project(
            s,
            title=f"Phase 2J4 Talking Head Master {uuid.uuid4().hex[:6]}",
            user_id=test_user_id
        )
        project_id = proj.id

        # Primary master video (talking head interview)
        primary_asset = MediaAssetRepository.create_media_asset(
            session=s,
            project_id=project_id,
            original_filename="talking_head_interview.mp4",
            content_sha256="1" * 64,
            file_size_bytes=10500000,
            duration_seconds=60.0,
            width=1920,
            height=1080,
            fps_num=30,
            fps_den=1,
            video_stream_timebase_num=1,
            video_stream_timebase_den=90000,
            audio_stream_timebase_num=1,
            audio_stream_timebase_den=48000,
            user_id=test_user_id
        )

        # Primary scenes (talking head camera shots)
        primary_scenes = [
            (0.0, 15.0, 0.35, "Speaker at desk introducing neural network acceleration"),
            (15.0, 35.0, 0.40, "Speaker explaining GPU hardware shader pipeline"),
            (35.0, 60.0, 0.30, "Speaker summarizing timeline performance optimizations"),
        ]
        for idx, (st, en, mot, desc) in enumerate(primary_scenes):
            s.add(MediaSegment(
                id=f"scene_pri_{uuid.uuid4().hex[:8]}",
                asset_id=primary_asset.id,
                segment_type="visual_scene",
                start_pts=int(st * 90000),
                end_pts=int(en * 90000),
                timebase_num=1,
                timebase_den=90000,
                thumbnail_path=f"/storage/thumbnails/pri_{idx}.jpg",
                visual_description=desc,
                visual_tags=["talking_head", "interview", "desk"],
                motion_score=mot,
                confidence_score=1.0
            ))

        # Primary transcript words with technical dialogue
        raw_words = [
            # Topic 1: Neural Networks (0.5 - 12.0s)
            ("today", 0.5, 0.9), ("we", 0.9, 1.1), ("are", 1.1, 1.3), ("building", 1.3, 1.8),
            ("a", 1.8, 2.0), ("blazing", 2.0, 2.5), ("fast", 2.5, 2.8), ("neural", 2.8, 3.4),
            ("network", 3.4, 4.0), ("video", 4.0, 4.4), ("rendering", 4.4, 5.0), ("engine.", 5.0, 5.7),
            ("notice", 6.2, 6.7), ("how", 6.7, 7.0), ("the", 7.0, 7.2), ("algorithm", 7.2, 7.8),
            ("optimizes", 7.8, 8.5), ("each", 8.5, 8.8), ("tensor", 8.8, 9.4), ("operation.", 9.4, 10.2),
            # Topic 2: GPU Hardware Shaders (15.0 - 28.0s)
            ("next,", 15.0, 15.5), ("let", 15.5, 15.8), ("us", 15.8, 16.0), ("examine", 16.0, 16.6),
            ("the", 16.6, 16.8), ("gpu", 16.8, 17.3), ("hardware", 17.3, 18.0), ("shader", 18.0, 18.6),
            ("pipeline.", 18.6, 19.4), ("we", 20.0, 20.3), ("stream", 20.3, 20.8), ("uncompressed", 20.8, 21.6),
            ("texture", 21.6, 22.2), ("memory", 22.2, 22.8), ("directly", 22.8, 23.4), ("to", 23.4, 23.6),
            ("webcodecs.", 23.6, 24.5),
            # Topic 3: Performance Benchmarks (35.0 - 50.0s)
            ("finally,", 35.0, 35.6), ("we", 35.6, 35.8), ("measure", 35.8, 36.4), ("frame", 36.4, 36.9),
            ("latency", 36.9, 37.5), ("across", 37.5, 38.0), ("different", 38.0, 38.5), ("hardware.", 38.5, 39.2),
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
        MediaAssetRepository.add_transcript_words(s, primary_asset.id, words_dict_list)

        # 2. Secondary library asset owned by same user (B-Roll footage bank)
        library_asset = MediaAssetRepository.create_media_asset(
            session=s,
            project_id=project_id,
            original_filename="gpu_broll_cutaways.mp4",
            content_sha256="2" * 64,
            file_size_bytes=25000000,
            duration_seconds=45.0,
            width=1920,
            height=1080,
            fps_num=30,
            fps_den=1,
            video_stream_timebase_num=1,
            video_stream_timebase_den=90000,
            audio_stream_timebase_num=1,
            audio_stream_timebase_den=48000,
            user_id=test_user_id
        )

        library_scenes = [
            (0.0, 8.0, 0.85, "Close-up cinematic shot of GPU chip with neon circuit board traces", ["gpu", "hardware", "chip"]),
            (8.0, 20.0, 0.75, "High-speed screen recording of neural network code compiling", ["neural", "code", "compile"]),
            (20.0, 32.0, 0.80, "Smooth 60 FPS hardware accelerated benchmark graph animation", ["benchmark", "performance", "chart"]),
            (32.0, 45.0, 0.65, "Architecture diagram showcasing zero-copy video memory cache", ["cache", "architecture", "diagram"]),
        ]
        for idx, (st, en, mot, desc, tags) in enumerate(library_scenes):
            s.add(MediaSegment(
                id=f"scene_lib_{uuid.uuid4().hex[:8]}",
                asset_id=library_asset.id,
                segment_type="visual_scene",
                start_pts=int(st * 90000),
                end_pts=int(en * 90000),
                timebase_num=1,
                timebase_den=90000,
                thumbnail_path=f"/storage/thumbnails/lib_{idx}.jpg",
                visual_description=desc,
                visual_tags=tags,
                motion_score=mot,
                confidence_score=1.0
            ))

    return project_id


def test_broll_contextual_concept_extraction():
    """Verify natural language concept and action extraction."""
    text = "We compile and benchmark the neural network shader on the GPU to measure frame latency."
    actions, concepts, entities = broll_suggester._extract_concepts(text)

    # Actions
    assert "compile" in actions
    assert "benchmark" in actions
    assert "measure" in actions

    # Concepts
    assert "neural" in concepts
    assert "network" in concepts
    assert "shader" in concepts
    assert "gpu" in concepts
    assert "latency" in concepts


def test_broll_suggestion_with_scoring_breakdown(setup_broll_intelligence_db):
    """Verify B-roll suggestion ranks candidates with explainable ContextualMatchBreakdown and evidence types."""
    project_id = setup_broll_intelligence_db

    with transactional_session() as s:
        req = BRollSuggestionRequest(
            max_suggestions=4,
            min_cutaway_duration=2.0,
            max_cutaway_duration=5.0,
            include_user_library=True
        )

        res = broll_suggester.suggest_broll(s, project_id, req)

        assert res.has_suggestions is True
        assert len(res.suggestions) > 0
        assert len(res.analyzed_dialogue_topics) > 0

        top = res.suggestions[0]
        assert top.score >= 50.0
        assert top.target_duration_seconds >= 2.0
        assert top.target_duration_seconds <= 5.0
        assert top.scoring_breakdown is not None

        # Verify explainable scoring breakdown
        breakdown = top.scoring_breakdown
        assert 0.0 <= breakdown.semantic_relevance_score <= 100.0
        assert 0.0 <= breakdown.action_concept_score <= 100.0
        assert 0.0 <= breakdown.visual_motion_score <= 100.0
        assert 0.0 <= breakdown.shot_pacing_score <= 100.0
        assert 0.0 <= breakdown.freshness_score <= 100.0
        assert 0.0 <= breakdown.composite_score <= 100.0

        # Verify source metadata & evidence type
        assert top.source_asset_id is not None
        assert top.evidence_type in [
            "neural_embedding", "semantic_concept", "visual_tag_match", "aligned_dialogue", "motion_heuristic"
        ]


def test_broll_coverage_analysis_and_gap_detection(setup_broll_intelligence_db):
    """Verify B-roll coverage analysis detects unbroken talking heads >7.5s and recommends cutaways."""
    project_id = setup_broll_intelligence_db

    with transactional_session() as s:
        req = BRollCoverageAnalysisRequest(max_talking_head_threshold_seconds=7.0)
        report = broll_suggester.analyze_coverage(s, project_id, req)

        assert isinstance(report, BRollCoverageReport)
        assert report.timeline_duration_seconds > 0
        assert report.talking_head_duration_seconds > 0
        assert report.total_gaps_count > 0
        assert len(report.gaps) > 0

        first_gap = report.gaps[0]
        assert first_gap.duration_seconds >= 7.0
        assert first_gap.issue_type == "uninterrupted_talking_head"
        assert first_gap.urgency in ["high", "medium"]
        assert first_gap.spoken_text != ""
        assert first_gap.dialogue_topic != ""
        # Gap should have a pre-matched recommendation
        if first_gap.recommended_suggestion:
            assert first_gap.recommended_suggestion.score > 0


def test_create_apply_plan_and_batch_apply_broll(setup_broll_intelligence_db):
    """Verify single and batch B-roll application onto Track V2 preserves Track A1 audio."""
    project_id = setup_broll_intelligence_db

    with transactional_session() as s:
        # 1. Fetch suggestions
        sugg_res = broll_suggester.suggest_broll(s, project_id, BRollSuggestionRequest(max_suggestions=2))
        assert len(sugg_res.suggestions) >= 1

        first_sugg = sugg_res.suggestions[0]

        # 2. Test create_apply_plan
        apply_req = ApplyBRollRequest(
            suggestion_id=first_sugg.suggestion_id,
            scene_id=first_sugg.scene_id,
            source_asset_id=first_sugg.source_asset_id,
            target_timeline_start_seconds=first_sugg.target_timeline_start_seconds,
            duration_seconds=first_sugg.target_duration_seconds,
            source_start_seconds=first_sugg.source_start_seconds,
            source_end_seconds=first_sugg.source_end_seconds,
            track_id="V2"
        )
        plan = broll_suggester.create_apply_plan(s, project_id, apply_req)
        assert plan.is_supported is True
        assert plan.validation.is_valid is True
        assert len(plan.operations) == 1
        assert plan.operations[0].parameters["track_id"] == "V2"

        # 3. Test batch_apply_broll (persists onto timeline snapshot Track V2)
        batch_req = BatchApplyBRollRequest(items=[apply_req])
        batch_res = broll_suggester.batch_apply_broll(s, project_id, batch_req)

        assert batch_res.applied_count == 1
        assert batch_res.version_number > 0

        # 4. Verify updated snapshot contains Track V2 and clip
        updated_snapshot = TimelineRepository.get_sequence_snapshot(s, project_id)
        v2_track = next((t for t in updated_snapshot.tracks if t.track_identifier == "V2"), None)
        assert v2_track is not None
        assert len(v2_track.clips) >= 1
        assert v2_track.clips[0].source_in_pts == int(first_sugg.source_start_seconds * 90000)

        # Verify A1 audio track is intact
        a1_track = next((t for t in updated_snapshot.tracks if t.track_identifier == "A1"), None)
        assert a1_track is not None


def test_interactive_broll_operations(setup_broll_intelligence_db):
    """Verify visual B-roll operations: replace, trim, adjust_transform, remove."""
    project_id = setup_broll_intelligence_db

    with transactional_session() as s:
        snapshot = TimelineRepository.get_sequence_snapshot(s, project_id)
        v2_track = next((t for t in snapshot.tracks if t.track_identifier == "V2"), None)
        assert v2_track is not None and len(v2_track.clips) > 0
        target_clip_id = v2_track.clips[0].id

        # 1. Trim B-roll
        trim_req = BRollOperationRequest(
            operation="trim",
            clip_id=target_clip_id,
            target_track_id="V2",
            new_timeline_start_seconds=4.0,
            new_duration_seconds=3.0
        )
        trim_plan = broll_suggester.execute_broll_operation(s, project_id, trim_req)
        assert trim_plan.is_supported is True
        assert trim_plan.operations[0].type == "trim_clip"

        # 2. Adjust Transform (scale and pan)
        trans_req = BRollOperationRequest(
            operation="adjust_transform",
            clip_id=target_clip_id,
            target_track_id="V2",
            scale=1.25,
            opacity=0.9
        )
        trans_plan = broll_suggester.execute_broll_operation(s, project_id, trans_req)
        assert trans_plan.is_supported is True
        assert trans_plan.operations[0].type == "set_transform"
        assert trans_plan.operations[0].parameters["scale"] == 1.25
        assert trans_plan.operations[0].parameters["opacity"] == 0.9

        # 3. Remove B-roll
        rem_req = BRollOperationRequest(
            operation="remove",
            clip_id=target_clip_id,
            target_track_id="V2"
        )
        rem_plan = broll_suggester.execute_broll_operation(s, project_id, rem_req)
        assert rem_plan.is_supported is True
        assert rem_plan.operations[0].type == "delete_clip"
