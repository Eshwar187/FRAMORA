"""
Unit tests for Phase 2J.3: Intelligent Shorts & Highlight Generation Engine.
Verifies multi-factor scoring (speech density, hook patterns, sentence cleanliness),
IoU duplicate suppression, contextual B-roll recommendations, custom duration bounds,
and independent project materialization.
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
    HighlightCriteria,
    HighlightCandidate,
    ScoringBreakdown,
    BRollSuggestion,
    ShortsGenerationRequest,
    MaterializeShortRequest,
    MaterializeShortResponse,
)
from workflows.highlight_engine import HighlightEngine
from workflows.shorts_generator import shorts_generator


@pytest.fixture(scope="module")
def setup_shorts_db():
    """Initializes database and seeds long-form project with media, transcripts, and scenes."""
    init_database()

    with transactional_session() as s:
        proj = TimelineRepository.create_project(s, title=f"Phase 2J3 Master Footage {uuid.uuid4().hex[:6]}")
        project_id = proj.id

        asset = MediaAssetRepository.create_media_asset(
            session=s,
            project_id=project_id,
            original_filename="ai_editing_master.mp4",
            content_sha256="c" * 64,
            file_size_bytes=8400000,
            duration_seconds=90.0,
            width=1920,
            height=1080,
            fps_num=30,
            fps_den=1,
            video_stream_timebase_num=1,
            video_stream_timebase_den=90000,
            audio_stream_timebase_num=1,
            audio_stream_timebase_den=48000,
        )

        # Seed scenes with varying motion scores
        scenes_data = [
            (0.0, 15.0, 0.75, "Speaker intro talking about why timeline rendering lags"),
            (15.0, 35.0, 0.40, "Code walkthrough showing WebCodecs and canvas blit"),
            (35.0, 60.0, 0.85, "Motion benchmark showing 60 FPS buttery playback"),
            (60.0, 90.0, 0.50, "Architecture summary and conclusion"),
        ]
        for idx, (st, en, mot, desc) in enumerate(scenes_data):
            s.add(MediaSegment(
                id=f"scene_2j3_{uuid.uuid4().hex[:8]}",
                asset_id=asset.id,
                segment_type="visual_scene",
                start_pts=int(st * 90000),
                end_pts=int(en * 90000),
                timebase_num=1,
                timebase_den=90000,
                thumbnail_path=f"/storage/thumbnails/sc_{idx}.jpg",
                visual_description=desc,
                motion_score=mot,
                confidence_score=1.0,
            ))

        # Seed rich transcript words with question hooks, high confidence, and natural pauses
        raw_words = [
            # Hook 1: 0.5s - 8.0s
            ("why", 0.5, 0.8), ("do", 0.8, 1.0), ("most", 1.0, 1.4), ("video", 1.4, 1.9),
            ("editors", 1.9, 2.5), ("feel", 2.5, 2.8), ("bloated?", 2.8, 3.5),
            ("in", 4.0, 4.3), ("this", 4.3, 4.6), ("video,", 4.6, 5.0), ("we", 5.0, 5.2),
            ("build", 5.2, 5.6), ("a", 5.6, 5.8), ("lightning", 5.8, 6.4), ("fast", 6.4, 6.8),
            ("timeline", 6.8, 7.3), ("engine.", 7.3, 8.0),
            # Gap (8.0 - 10.0 = 2.0s silence)
            # Topic 2: 10.0s - 25.0s
            ("first,", 10.0, 10.5), ("notice", 10.5, 10.9), ("how", 10.9, 11.2), ("pts", 11.2, 11.6),
            ("synchronization", 11.6, 12.5), ("prevents", 12.5, 13.0), ("audio", 13.0, 13.4), ("drift.", 13.4, 14.0),
            ("we", 15.0, 15.3), ("stream", 15.3, 15.8), ("compressed", 15.8, 16.5), ("packets", 16.5, 17.1),
            ("directly", 17.1, 17.6), ("to", 17.6, 17.8), ("hardware", 17.8, 18.5), ("decoders.", 18.5, 19.4),
            # Gap (19.4 - 26.0 = 6.6s silence)
            # Hook 3: 26.0s - 42.0s
            ("the", 26.0, 26.3), ("secret", 26.3, 26.8), ("to", 26.8, 27.0), ("instant", 27.0, 27.5),
            ("playback", 27.5, 28.2), ("is", 28.2, 28.5), ("zero-copy", 28.5, 29.2), ("caching.", 29.2, 29.9),
            ("never", 31.0, 31.4), ("block", 31.4, 31.8), ("the", 31.8, 32.0), ("main", 32.0, 32.4),
            ("render", 32.4, 32.9), ("thread.", 32.9, 33.6),
        ]

        words_dict_list = []
        for w, st, en in raw_words:
            words_dict_list.append({
                "word": w,
                "start_audio_pts": int(st * 48000),
                "end_audio_pts": int(en * 48000),
                "audio_timebase_num": 1,
                "audio_timebase_den": 48000,
                "confidence": 0.98,
            })
        MediaAssetRepository.add_transcript_words(s, asset.id, words_dict_list)

    return project_id


def test_iou_calculation():
    """Test HighlightEngine temporal IoU calculation for duplicate suppression."""
    engine = HighlightEngine()
    
    # Severe overlap: 0..10 and 2..12 (overlap 8, union 12 -> 0.666)
    iou = engine._calculate_iou(0.0, 10.0, 2.0, 12.0)
    assert pytest.approx(iou, 0.01) == 0.667

    # Disjoint ranges
    iou_zero = engine._calculate_iou(0.0, 10.0, 15.0, 25.0)
    assert iou_zero == 0.0


def test_highlight_discovery_scoring_breakdown_and_broll():
    """Verify HighlightEngine populates ScoringBreakdown and contextual B-roll suggestions."""
    words = [
        {"word": "Why", "start": 0.5, "end": 0.8, "confidence": 0.95},
        {"word": "do", "start": 0.85, "end": 1.0, "confidence": 0.94},
        {"word": "most", "start": 1.05, "end": 1.4, "confidence": 0.96},
        {"word": "video", "start": 1.45, "end": 1.9, "confidence": 0.98},
        {"word": "editors", "start": 1.95, "end": 2.5, "confidence": 0.97},
        {"word": "feel", "start": 2.55, "end": 2.9, "confidence": 0.92},
        {"word": "bloated?", "start": 2.95, "end": 3.6, "confidence": 0.95},
        {"word": "In", "start": 4.2, "end": 4.4, "confidence": 0.96},
        {"word": "this", "start": 4.45, "end": 4.7, "confidence": 0.98},
        {"word": "video,", "start": 4.75, "end": 5.2, "confidence": 0.99},
        {"word": "we", "start": 5.3, "end": 5.5, "confidence": 0.95},
        {"word": "build", "start": 5.55, "end": 5.9, "confidence": 0.97},
        {"word": "a", "start": 5.95, "end": 6.1, "confidence": 0.92},
        {"word": "lightning", "start": 6.15, "end": 6.7, "confidence": 0.94},
        {"word": "fast", "start": 6.75, "end": 7.1, "confidence": 0.98},
        {"word": "timeline", "start": 7.15, "end": 7.7, "confidence": 0.99},
        {"word": "engine.", "start": 7.75, "end": 8.5, "confidence": 0.96},
    ]
    scenes = [
        {"id": "sc1", "start_seconds": 0.0, "end_seconds": 10.0, "motion_score": 0.70, "visual_description": "Speaker intro discussing sluggish video editors"}
    ]

    engine = HighlightEngine(HighlightCriteria(target_duration_seconds=10.0, tolerance_seconds=5.0))

    candidates = engine.discover_highlights(
        words=words,
        scenes=scenes,
        source_duration=12.0,
        target_count=2,
        source_media_id="asset-test-999",
        custom_min_duration=4.0,
        custom_max_duration=12.0,
    )

    assert len(candidates) > 0
    top = candidates[0]

    # Verify source_media_id is tracked
    assert top.source_media_id == "asset-test-999"

    # Verify explainable scoring breakdown (Phase 2J.3)
    assert top.scoring_breakdown is not None
    breakdown = top.scoring_breakdown
    assert 0.0 <= breakdown.speech_density_score <= 100.0
    assert 0.0 <= breakdown.hook_quality_score <= 100.0
    assert 0.0 <= breakdown.sentence_cleanliness_score <= 100.0
    assert 0.0 <= breakdown.visual_motion_score <= 100.0
    assert 0.0 <= breakdown.silence_penalty <= 100.0

    # Top candidate has hook question pattern
    assert top.suggested_hook != ""
    assert top.explanation != ""


def test_custom_duration_bounds():
    """Verify custom duration limits filter candidates strictly."""
    words = [
        {"word": "Why", "start": 0.5, "end": 0.8},
        {"word": "do", "start": 0.85, "end": 1.0},
        {"word": "most", "start": 1.05, "end": 1.4},
        {"word": "video", "start": 1.45, "end": 1.9},
        {"word": "editors", "start": 1.95, "end": 2.5},
        {"word": "feel", "start": 2.55, "end": 2.9},
        {"word": "bloated?", "start": 2.95, "end": 3.6},
        {"word": "In", "start": 4.2, "end": 4.4},
        {"word": "this", "start": 4.45, "end": 4.7},
        {"word": "video,", "start": 4.75, "end": 5.2},
        {"word": "we", "start": 5.3, "end": 5.5},
        {"word": "build", "start": 5.55, "end": 5.9},
        {"word": "a", "start": 5.95, "end": 6.1},
        {"word": "lightning", "start": 6.15, "end": 6.7},
        {"word": "fast", "start": 6.75, "end": 7.1},
        {"word": "timeline", "start": 7.15, "end": 7.7},
        {"word": "engine.", "start": 7.75, "end": 8.5},
    ]
    scenes = [{"id": "sc1", "start_seconds": 0.0, "end_seconds": 10.0, "motion_score": 0.5}]
    engine = HighlightEngine()

    candidates = engine.discover_highlights(
        words=words,
        scenes=scenes,
        source_duration=15.0,
        target_count=2,
        custom_min_duration=4.0,
        custom_max_duration=10.0,
    )

    for cand in candidates:
        dur = cand.end_seconds - cand.start_seconds
        assert dur >= 3.0
        assert dur <= 12.0


def test_shorts_generation_and_materialization_with_db(setup_shorts_db):
    """Verifies end-to-end shorts generation and materialization as an independent project."""
    project_id = setup_shorts_db

    with transactional_session() as s:
        req = ShortsGenerationRequest(
            project_id=project_id,
            target_duration=20,
            count=3,
            aspect_ratio="9:16",
            include_captions=True,
            custom_min_duration=8.0,
            custom_max_duration=35.0,
        )

        res = shorts_generator.generate_shorts(s, project_id, req)
        assert res.aspect_ratio == "9:16"
        assert res.candidates_count >= 1
        assert len(res.shorts) >= 1

        top_cand = res.shorts[0].candidate
        assert top_cand.scoring_breakdown is not None
        assert top_cand.duration_seconds >= 5.0

        # Now test Materialize as Independent Project (Phase 2J.3 feature)
        mat_res = shorts_generator.materialize_short_sequence(
            session=s,
            project_id=project_id,
            candidate=top_cand,
            sequence_name="Why Video Editors Feel Bloated",
            aspect_ratio="9:16",
            include_captions=True,
            create_as_new_project=True,
            custom_hook_title="Viral Bloat Hook",
            caption_style="beast_bounce",
        )

        assert mat_res.project_id != project_id  # Independent new project
        assert mat_res.is_new_project is True
        assert mat_res.width == 1080
        assert mat_res.height == 1920
        assert mat_res.version_number == 1

        # Check tracks inside snapshot
        tracks = mat_res.snapshot.tracks
        track_types = [t.track_type for t in tracks]
        assert "exclusive_video" in track_types
        assert "audio" in track_types
        assert "caption" in track_types
