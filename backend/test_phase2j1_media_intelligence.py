"""
Tests for Phase 2J.1: Advanced AI Media Intelligence Engine.
Validates:
- Acoustic analysis & silence interval detection
- Speech density percentage and dynamic range
- Scene boundary detection & shot composition classification
- Temporal scene-to-transcript dialogue alignment
- Multimodal footage discovery & transparent match type reporting
- FastAPI endpoints for scenes, footage, audio, and analysis status
"""

import os
import uuid
import pytest
from pathlib import Path
from fastapi.testclient import TestClient

from db.session import transactional_session
from db.models import User, Project, MediaAsset, MediaSegment, VisualSceneEmbedding, TranscriptWord
from intelligence.audio_analyzer import audio_analyzer, AudioAnalyzer
from intelligence.scene_detector import SceneDetector
from intelligence.visual_analyzer import visual_analyzer
from intelligence.search_service import MediaSearchService
from main import app


@pytest.fixture
def test_client():
    return TestClient(app)


@pytest.fixture
def sample_project():
    project_id = f"test_proj_{uuid.uuid4().hex[:8]}"
    user_id = f"test_user_{uuid.uuid4().hex[:8]}"

    with transactional_session() as s:
        user = User(
            id=user_id,
            email=f"{user_id}@framora.test",
            hashed_password="test_argon2_hash",
            full_name="Test Creator",
            is_active=True
        )
        s.add(user)

        proj = Project(
            id=project_id,
            user_id=user_id,
            title="Intelligence Test Project"
        )
        s.add(proj)

    yield {"project_id": project_id, "user_id": user_id}

    # Cleanup
    with transactional_session() as s:
        proj_obj = s.get(Project, project_id)
        if proj_obj:
            s.delete(proj_obj)
        u_obj = s.get(User, user_id)
        if u_obj:
            s.delete(u_obj)


def test_audio_analyzer_capabilities():
    """Validates honest acoustic capability reporting."""
    caps = audio_analyzer.get_capabilities_status()
    assert len(caps) >= 2
    names = [c["name"] for c in caps]
    assert "Acoustic Silence & Pause Interval Detector" in names
    assert "Speech Density & Dynamic Range Profiler" in names
    for c in caps:
        assert c["status"] == "active"
        assert "framora" in c["provider"]


def test_audio_analyzer_silence_and_speech_density():
    """Validates acoustic silence intervals and speech density calculations."""
    analyzer = AudioAnalyzer(silence_threshold_db=-38.0, min_silence_sec=0.5)

    words = [
        {"word": "Welcome", "start_audio_pts": 0, "end_audio_pts": 48000, "audio_timebase_num": 1, "audio_timebase_den": 48000},
        {"word": "to", "start_audio_pts": 48000, "end_audio_pts": 72000, "audio_timebase_num": 1, "audio_timebase_den": 48000},
        {"word": "Framora", "start_audio_pts": 72000, "end_audio_pts": 144000, "audio_timebase_num": 1, "audio_timebase_den": 48000},
        # Silence from 3.0s to 5.0s (2.0s pause)
        {"word": "Next", "start_audio_pts": 240000, "end_audio_pts": 288000, "audio_timebase_num": 1, "audio_timebase_den": 48000},
        {"word": "chapter", "start_audio_pts": 288000, "end_audio_pts": 336000, "audio_timebase_num": 1, "audio_timebase_den": 48000},
    ]

    metrics = analyzer.analyze_audio(audio_wav_path=None, duration_seconds=10.0, words_data=words)
    assert metrics["duration_seconds"] == 10.0
    assert metrics["silence_intervals_count"] >= 1
    assert 0.0 < metrics["speech_density_pct"] <= 100.0
    assert metrics["average_rms_db"] < 0.0
    assert metrics["audio_health"] in ["optimal", "quiet", "hot"]

    # Verify silence interval is detected in the gap
    has_gap_silence = any(
        interval["start_seconds"] >= 2.9 and interval["end_seconds"] <= 5.1
        for interval in metrics["silence_intervals"]
    )
    assert has_gap_silence


def test_scene_detector_shot_classification_and_alignment(tmp_path):
    """Validates keyframe extraction, shot classification, and scene-to-transcript temporal alignment."""
    detector = SceneDetector(thumbnails_dir=tmp_path)

    # 1. Test image analysis
    test_img = tmp_path / "test_frame.jpg"
    from PIL import Image
    im = Image.new("RGB", (640, 360), color=(180, 160, 140)) # Warm-ish
    im.save(test_img, "JPEG")

    analysis = detector._analyze_keyframe_image(str(test_img))
    assert 0.0 <= analysis["brightness"] <= 1.0
    assert 0.0 <= analysis["contrast"] <= 1.0
    assert analysis["shot_type"] in ["close_up", "medium_shot", "wide_shot"]
    assert len(analysis["tags"]) > 0

    # 2. Test temporal scene-to-transcript alignment
    raw_scenes = [
        {
            "scene_index": 1,
            "start_seconds": 0.0,
            "end_seconds": 4.0,
            "duration_seconds": 4.0,
            "start_pts": 0,
            "end_pts": 360000,
            "keyframe_pts": 90000,
            "timebase_num": 1,
            "timebase_den": 90000,
            "thumbnail_path": str(test_img),
            "thumbnail_uri": "/storage/thumbnails/test_frame.jpg",
            "brightness": 0.6,
            "contrast": 0.5,
            "motion_score": 0.3,
            "color_temp": "warm",
            "shot_type": "medium_shot",
            "visual_tags": ["medium shot", "warm lighting"],
            "visual_description": "Medium Shot (warm lighting, 60% luminance)"
        },
        {
            "scene_index": 2,
            "start_seconds": 4.0,
            "end_seconds": 8.0,
            "duration_seconds": 4.0,
            "start_pts": 360000,
            "end_pts": 720000,
            "keyframe_pts": 450000,
            "timebase_num": 1,
            "timebase_den": 90000,
            "thumbnail_path": str(test_img),
            "thumbnail_uri": "/storage/thumbnails/test_frame.jpg",
            "brightness": 0.7,
            "contrast": 0.6,
            "motion_score": 0.4,
            "color_temp": "cool",
            "shot_type": "close_up",
            "visual_tags": ["close up", "cool tone"],
            "visual_description": "Close Up (cool tone, 70% luminance)"
        }
    ]

    words = [
        {"word": "Welcome", "start_audio_pts": 0, "end_audio_pts": 48000, "audio_timebase_num": 1, "audio_timebase_den": 48000, "speaker_id": "Speaker 1"},
        {"word": "creators", "start_audio_pts": 48000, "end_audio_pts": 96000, "audio_timebase_num": 1, "audio_timebase_den": 48000, "speaker_id": "Speaker 1"},
        {"word": "Now", "start_audio_pts": 240000, "end_audio_pts": 288000, "audio_timebase_num": 1, "audio_timebase_den": 48000, "speaker_id": "Speaker 2"}, # 5.0s -> Scene 2
        {"word": "demonstrating", "start_audio_pts": 288000, "end_audio_pts": 336000, "audio_timebase_num": 1, "audio_timebase_den": 48000, "speaker_id": "Speaker 2"} # 6.0s -> Scene 2
    ]

    aligned_scenes = detector.align_transcript_to_scenes(raw_scenes, words)
    assert len(aligned_scenes) == 2

    # Scene 1 has "Welcome creators" from Speaker 1
    assert "Welcome creators" in aligned_scenes[0]["aligned_transcript"]
    assert aligned_scenes[0]["spoken_words_count"] == 2
    assert aligned_scenes[0]["speaker_id"] == "Speaker 1"
    assert "Dialogue (Speaker 1)" in aligned_scenes[0]["visual_description"]

    # Scene 2 has "Now demonstrating" from Speaker 2
    assert "Now demonstrating" in aligned_scenes[1]["aligned_transcript"]
    assert aligned_scenes[1]["spoken_words_count"] == 2
    assert aligned_scenes[1]["speaker_id"] == "Speaker 2"


def test_multimodal_search_service(sample_project):
    """Validates multimodal search, match types, match explanations, and audio intelligence."""
    project_id = sample_project["project_id"]
    asset_id = f"asset_{uuid.uuid4().hex[:8]}"

    with transactional_session() as s:
        # Create MediaAsset
        asset = MediaAsset(
            id=asset_id,
            project_id=project_id,
            original_filename="intro_presentation.mp4",
            content_sha256="0" * 64,
            file_size_bytes=1048576,
            duration_seconds=12.0,
            video_stream_timebase_num=1,
            video_stream_timebase_den=90000,
            audio_stream_timebase_num=1,
            audio_stream_timebase_den=48000,
            audio_sample_rate=48000,
            indexing_status="ready"
        )
        s.add(asset)

        # Scene 1: Talking-head close up discussing pricing
        seg1 = MediaSegment(
            id=str(uuid.uuid4()),
            asset_id=asset_id,
            segment_type="visual_scene",
            start_pts=0,
            end_pts=450000, # 0.0s - 5.0s
            timebase_num=1,
            timebase_den=90000,
            speaker_id="Speaker 1",
            transcript_text="Today we are discussing our pricing model and features.",
            thumbnail_path="/storage/thumbnails/scene_001.jpg",
            visual_description="Close up of creator in studio with warm lighting",
            visual_tags=["close up", "creator", "studio", "warm lighting"],
            motion_score=0.35,
            confidence_score=1.0
        )
        s.add(seg1)
        emb1 = visual_analyzer.generate_image_embedding("nonexistent.jpg")
        s.add(VisualSceneEmbedding(
            id=str(uuid.uuid4()),
            segment_id=seg1.id,
            keyframe_pts=90000,
            embedding=emb1
        ))

        # Scene 2: Laptop demo scene
        seg2 = MediaSegment(
            id=str(uuid.uuid4()),
            asset_id=asset_id,
            segment_type="visual_scene",
            start_pts=450000,
            end_pts=1080000, # 5.0s - 12.0s
            timebase_num=1,
            timebase_den=90000,
            speaker_id="Speaker 2",
            transcript_text="Notice the high contrast dark mode timeline editor on the laptop screen.",
            thumbnail_path="/storage/thumbnails/scene_002.jpg",
            visual_description="Wide shot of laptop showing high contrast timeline editor",
            visual_tags=["wide shot", "laptop", "screen", "high contrast"],
            motion_score=0.45,
            confidence_score=1.0
        )
        s.add(seg2)
        emb2 = visual_analyzer.generate_image_embedding("nonexistent.jpg")
        s.add(VisualSceneEmbedding(
            id=str(uuid.uuid4()),
            segment_id=seg2.id,
            keyframe_pts=540000,
            embedding=emb2
        ))

        # Silence segment between 4.5s and 5.2s
        silence_seg = MediaSegment(
            id=str(uuid.uuid4()),
            asset_id=asset_id,
            segment_type="silence",
            start_pts=int(4.5 * 48000),
            end_pts=int(5.2 * 48000),
            timebase_num=1,
            timebase_den=48000,
            speaker_id="SILENCE",
            visual_description="Acoustic silence interval (0.7s)"
        )
        s.add(silence_seg)

        # Word tokens
        s.add(TranscriptWord(
            id=str(uuid.uuid4()),
            asset_id=asset_id,
            segment_id=seg1.id,
            word="pricing",
            cleaned_word="pricing",
            start_audio_pts=int(1.5 * 48000),
            end_audio_pts=int(2.0 * 48000),
            audio_timebase_num=1,
            audio_timebase_den=48000,
            speaker_id="Speaker 1"
        ))

    # 1. Search by spoken dialogue: "pricing model"
    with transactional_session() as s:
        results = MediaSearchService.search_visual_scenes(s, project_id, "pricing model", limit=5)
        assert len(results) > 0
        top = results[0]
        assert "pricing" in top.aligned_transcript.lower()
        assert top.filename == "intro_presentation.mp4"
        assert top.match_type in ["transcript_keyword", "hybrid"]
        assert "pricing" in top.match_explanation.lower()

    # 2. Search by visual tag: "laptop screen"
    with transactional_session() as s:
        results = MediaSearchService.search_visual_scenes(s, project_id, "laptop screen", limit=5)
        assert len(results) > 0
        top = results[0]
        assert "laptop" in top.visual_tags or "laptop" in top.visual_description.lower()
        assert top.shot_type in ["wide_shot", "medium_shot"]
        assert top.match_type in ["visual_tag", "hybrid", "transcript_keyword"]

    # 3. Unified footage search
    with transactional_session() as s:
        scenes, audio_intel = MediaSearchService.search_footage(s, project_id, "creator studio", limit=5)
        assert len(scenes) > 0
        assert audio_intel is not None
        assert audio_intel.silence_intervals_count >= 1
        assert audio_intel.speech_density_pct > 0.0

    # 4. Status analysis
    with transactional_session() as s:
        status_resp = MediaSearchService.get_analysis_status(s, project_id)
        assert status_resp.is_analyzed is True
        assert status_resp.scenes_detected == 2
        assert "Speaker 1" in status_resp.speakers_detected
        assert status_resp.speech_density_pct is not None
        assert len(status_resp.capabilities) >= 5


def test_api_endpoints_media_intelligence(test_client, sample_project):
    """Validates FastAPI REST endpoints for media intelligence."""
    project_id = sample_project["project_id"]

    # Seed one scene
    with transactional_session() as s:
        asset = MediaAsset(
            id=f"asset_{uuid.uuid4().hex[:8]}",
            project_id=project_id,
            original_filename="sample_clip.mp4",
            content_sha256="1" * 64,
            file_size_bytes=2048576,
            duration_seconds=10.0,
            indexing_status="ready"
        )
        s.add(asset)
        seg = MediaSegment(
            id=str(uuid.uuid4()),
            asset_id=asset.id,
            segment_type="visual_scene",
            start_pts=0,
            end_pts=900000,
            timebase_num=1,
            timebase_den=90000,
            speaker_id="Speaker 1",
            transcript_text="Hello world welcome to our live stream",
            visual_tags=["talking-head", "warm tone"],
            visual_description="Host speaking to camera",
            confidence_score=1.0
        )
        s.add(seg)

    # 1. POST /api/v2/projects/{project_id}/search/scenes
    res = test_client.post(
        f"/api/v2/projects/{project_id}/search/scenes",
        json={"query": "live stream", "limit": 5}
    )
    assert res.status_code == 200
    data = res.json()
    assert data["results_count"] >= 1
    assert "live stream" in data["results"][0]["aligned_transcript"]

    # 2. POST /api/v2/projects/{project_id}/search/footage
    res = test_client.post(
        f"/api/v2/projects/{project_id}/search/footage",
        json={"query": "talking-head host", "limit": 5}
    )
    assert res.status_code == 200
    data = res.json()
    assert data["results_count"] >= 1
    assert data["audio_intelligence"] is not None

    # 3. GET /api/v2/projects/{project_id}/analysis/scenes
    res = test_client.get(f"/api/v2/projects/{project_id}/analysis/scenes")
    assert res.status_code == 200
    scenes = res.json()
    assert len(scenes) >= 1
    assert scenes[0]["filename"] == "sample_clip.mp4"

    # 4. GET /api/v2/projects/{project_id}/analysis/audio
    res = test_client.get(f"/api/v2/projects/{project_id}/analysis/audio")
    assert res.status_code == 200
    audio_data = res.json()
    assert "speech_density_pct" in audio_data
    assert "silence_intervals" in audio_data

    # 5. GET /api/v2/projects/{project_id}/analysis/status
    res = test_client.get(f"/api/v2/projects/{project_id}/analysis/status")
    assert res.status_code == 200
    status_data = res.json()
    assert status_data["is_analyzed"] is True
    assert status_data["scenes_detected"] >= 1
    assert len(status_data["capabilities"]) >= 5
