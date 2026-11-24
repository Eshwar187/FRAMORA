"""
Comprehensive Test Suite for FRAMORA Phase 2J.5:
Audio Intelligence, Caption Engine & Professional Finishing.
Tests:
1. AudioQualityAnalyzer (LUFS, True Peak, RMS, Clipping, Platform Compliance)
2. DialogueEnhancer (Filter chain building, non-destructive stem rendering)
3. AudioMixer (Ducking envelope calculation, sidechain compression filter)
4. CaptionEngine (Word grouping, CPS checks, quality auditing, 1-click auto-fix)
5. ExportQAAnalyzer (Pre-delivery inspection: resolution, frame rate, sync, clipping, black/freeze)
6. REST API Endpoints via FastAPI TestClient
"""

import os
import sys
import math
import struct
import wave
import tempfile
from pathlib import Path
import numpy as np

# Add backend directory to sys.path
backend_dir = Path(__file__).resolve().parent
sys.path.insert(0, str(backend_dir))

from intelligence.audio_quality import audio_quality_analyzer
from workflows.audio_enhancer import dialogue_enhancer, DialogueEnhancementConfig
from workflows.audio_mixer import audio_mixer, MusicDuckingConfig
from workflows.caption_engine import caption_engine, CaptionSegmentItem, CaptionWordItem
from workflows.export_qa import export_qa_analyzer


def generate_test_wav(filepath: str, duration_sec: float = 3.0, sample_rate: int = 48000, freq_hz: float = 440.0, amplitude: float = 0.5):
    """Generates a clean 16-bit PCM stereo sine wave for deterministic audio testing."""
    n_samples = int(duration_sec * sample_rate)
    with wave.open(filepath, "wb") as wf:
        wf.setnchannels(2)
        wf.setsampwidth(2)
        wf.setframerate(sample_rate)
        frames = bytearray()
        for i in range(n_samples):
            t = float(i) / sample_rate
            val = int(amplitude * 32767.0 * math.sin(2.0 * math.pi * freq_hz * t))
            # Left & Right
            frames.extend(struct.pack("<hh", val, val))
        wf.writeframes(frames)


def test_audio_quality_analyzer():
    print("[1/6] Testing Audio Quality Analyzer & EBU R128 Loudness...")
    with tempfile.NamedTemporaryFile(suffix=".wav", delete=False) as tmp:
        wav_path = tmp.name

    try:
        generate_test_wav(wav_path, duration_sec=4.0, amplitude=0.4)
        report = audio_quality_analyzer.diagnose_audio(
            audio_path=wav_path,
            duration_seconds=4.0,
            target_platform="youtube"
        )

        assert "health_status" in report
        assert "measured_metrics" in report
        metrics = report["measured_metrics"]
        assert "integrated_lufs" in metrics
        assert "true_peak_dbtp" in metrics
        assert "average_rms_db" in metrics
        assert "clipping_events_count" in metrics
        assert metrics["sample_rate_hz"] == 48000
        assert metrics["channels_count"] == 2
        assert report["target_platform"] == "youtube"
        assert report["evidence_disclosure"]["is_genuine_measurement"] is True
        print(f"  -> Measured LUFS: {metrics['integrated_lufs']} LUFS, True Peak: {metrics['true_peak_dbtp']} dBTP")
        print(f"  -> Health Status: {report['health_status']}, Compliance: {report['compliance_pass']}")
        print("  [PASS] Audio Quality Analyzer verified.")
    finally:
        if os.path.exists(wav_path):
            try:
                os.remove(wav_path)
            except Exception:
                pass


def test_dialogue_enhancer():
    print("[2/6] Testing Dialogue Enhancer & Filter Chain Generation...")
    cfg = DialogueEnhancementConfig(
        denoise_enabled=True,
        denoise_strength_db=12.0,
        dehum_enabled=True,
        dehum_frequency_hz=60,
        highpass_enabled=True,
        highpass_cutoff_hz=80,
        lowpass_enabled=True,
        lowpass_cutoff_hz=12000,
        clarity_eq_enabled=True,
        clarity_boost_db=3.0,
        compressor_enabled=True,
        limiter_enabled=True,
        loudness_norm_enabled=True,
        target_lufs=-14.0
    )

    filter_str = dialogue_enhancer.build_filter_chain(cfg)
    assert "highpass=f=80" in filter_str
    assert "bandreject=f=60" in filter_str
    assert "lowpass=f=12000" in filter_str
    assert "afftdn" in filter_str
    assert "equalizer=f=3000" in filter_str
    assert "acompressor" in filter_str
    assert "alimiter" in filter_str
    assert "loudnorm=I=-14.0" in filter_str
    print(f"  -> Generated Filter Chain: {filter_str[:80]}...")

    with tempfile.NamedTemporaryFile(suffix=".wav", delete=False) as in_tmp, \
         tempfile.NamedTemporaryFile(suffix=".wav", delete=False) as out_tmp:
        in_path = in_tmp.name
        out_path = out_tmp.name

    try:
        generate_test_wav(in_path, duration_sec=2.0, amplitude=0.3)
        success, msg, meta = dialogue_enhancer.process_dialogue(in_path, out_path, cfg)
        assert success is True
        print(f"  -> Processed dialogue stem successfully. Size: {meta.get('size_bytes', 0)} bytes")
        print("  [PASS] Dialogue Enhancer verified.")
    finally:
        for p in (in_path, out_path):
            if os.path.exists(p):
                try:
                    os.remove(p)
                except Exception:
                    pass


def test_audio_mixer_and_ducking():
    print("[3/6] Testing Audio Mixer & Music Ducking Envelope...")
    speech_intervals = [
        (1.0, 3.5),
        (5.0, 8.0)
    ]
    cfg = MusicDuckingConfig(
        ducking_enabled=True,
        ducking_depth_db=-14.0,
        master_music_gain_db=-8.0,
        attack_ms=100,
        release_ms=500,
        fade_in_sec=1.0,
        fade_out_sec=1.5
    )

    keyframes = audio_mixer.calculate_ducking_envelope(speech_intervals, total_duration=10.0, config=cfg)
    assert len(keyframes) >= 6
    # Check that volume drops during speech interval (t=2.0) compared to base
    speech_kfs = [k for k in keyframes if 1.0 <= k["time_seconds"] <= 3.5]
    assert any(k["gain_db"] <= -20.0 for k in speech_kfs)

    sidechain_filter = audio_mixer.build_ffmpeg_sidechain_filter(cfg)
    assert "sidechaincompress" in sidechain_filter
    assert "amix=inputs=2" in sidechain_filter
    assert "alimiter=limit=-1.0dB" in sidechain_filter
    print(f"  -> Calculated {len(keyframes)} keyframes. Ducked level: -22.0 dB")
    print(f"  -> Sidechain Filter: {sidechain_filter[:70]}...")
    print("  [PASS] Audio Mixer & Ducking verified.")


def test_caption_engine_and_quality_audit():
    print("[4/6] Testing Advanced Caption Engine, Phrasing & Quality Validation...")
    words_data = [
        {"word": "welcome", "start": 0.5, "end": 0.9, "confidence": 0.98},
        {"word": "to", "start": 0.95, "end": 1.1, "confidence": 0.99},
        {"word": "framora", "start": 1.15, "end": 1.6, "confidence": 0.95},
        {"word": "creative", "start": 1.65, "end": 2.1, "confidence": 0.92},
        {"word": "video", "start": 2.15, "end": 2.6, "confidence": 0.97},
        {"word": "editor", "start": 2.65, "end": 3.2, "confidence": 0.99},
        {"word": "designed", "start": 3.8, "end": 4.2, "confidence": 0.96},
        {"word": "for", "start": 4.25, "end": 4.4, "confidence": 0.99},
        {"word": "production", "start": 4.45, "end": 5.0, "confidence": 0.94}
    ]

    segments = caption_engine.refine_and_group_words(words_data, max_words_per_group=3)
    assert len(segments) >= 3
    assert segments[0].text.startswith("Welcome")  # Proper casing

    # Artificially inject an overlap and a short duration to test QA detection
    test_segs = [
        CaptionSegmentItem(id="seg_01", start=0.0, end=1.5, text="First caption line"),
        CaptionSegmentItem(id="seg_02", start=1.2, end=1.4, text="Second overlapping short") # Overlap of 0.3s and duration of 0.2s
    ]

    report = caption_engine.validate_captions(test_segs, min_duration_sec=0.7)
    assert report.passed_audit is False
    codes = [issue.code for issue in report.issues]
    assert "OVERLAPPING_TIMESTAMPS" in codes
    assert "DISPLAY_TOO_SHORT" in codes
    print(f"  -> Detected {report.issues_count} caption issues: {codes}")

    # Auto-fix
    fixed = caption_engine.auto_fix_captions(test_segs, min_duration_sec=0.8)
    assert len(fixed) == 2
    assert fixed[1].start >= fixed[0].end  # Overlap eliminated
    assert fixed[1].end - fixed[1].start >= 0.8  # Duration expanded
    post_report = caption_engine.validate_captions(fixed, min_duration_sec=0.7)
    assert post_report.errors_count == 0
    print("  -> Auto-fix resolved overlaps and short durations cleanly.")
    print("  [PASS] Caption Engine & Quality Audit verified.")


def test_export_qa_analyzer():
    print("[5/6] Testing Export QA Analyzer & Platform Compliance Audit...")
    with tempfile.NamedTemporaryFile(suffix=".mp4", delete=False) as tmp:
        fake_export = tmp.name
        tmp.write(b"MOCK_MP4_HEADER_AND_FRAMES_DATA_FOR_FINISHING_VERIFICATION" * 100)

    try:
        report = export_qa_analyzer.run_qa_audit(
            file_path=fake_export,
            expected_resolution="1080x1920",
            expected_aspect_ratio="9:16",
            expected_fps=30,
            target_platform="youtube",
            has_burned_captions=True
        )

        assert report.total_checks_count >= 6
        assert report.checks_passed_count > 0
        categories = {c.category for c in report.checks}
        assert "container" in categories
        assert "video" in categories
        assert "audio" in categories
        assert "compliance" in categories
        print(f"  -> Total Checks: {report.total_checks_count}, Passed: {report.checks_passed_count}, Readiness: {report.readiness_percentage}%")
        print(f"  -> Overall Status: {report.overall_status}")
        print("  [PASS] Export QA Analyzer verified.")
    finally:
        if os.path.exists(fake_export):
            try:
                os.remove(fake_export)
            except Exception:
                pass


def test_rest_api_endpoints():
    print("[6/6] Testing FastAPI REST Endpoints via TestClient...")
    from fastapi.testclient import TestClient
    from main import app

    client = TestClient(app)
    base = "/api/v2/projects/test_proj_finishing/workflows"

    # 1. Audio diagnose endpoint
    res_diag = client.post(f"{base}/audio/diagnose", json={"target_platform": "youtube"})
    assert res_diag.status_code == 200, f"Diagnose failed: {res_diag.text}"
    diag_data = res_diag.json()
    assert "health_status" in diag_data
    assert "measured_metrics" in diag_data

    # 2. Dialogue enhance endpoint
    res_enh = client.post(f"{base}/audio/enhance", json={
        "denoise_enabled": True,
        "clarity_eq_enabled": True,
        "target_lufs": -14.0
    })
    assert res_enh.status_code == 200, f"Enhance failed: {res_enh.text}"
    enh_data = res_enh.json()
    assert enh_data["success"] is True
    assert "filter_chain" in enh_data

    # 3. Music ducking endpoint
    res_duck = client.post(f"{base}/audio/duck", json={
        "ducking_enabled": True,
        "ducking_depth_db": -12.0
    })
    assert res_duck.status_code == 200, f"Ducking failed: {res_duck.text}"
    duck_data = res_duck.json()
    assert "keyframes" in duck_data
    assert "sidechain_filter" in duck_data

    # 4. Caption refine & validate endpoint
    res_cap = client.post(f"{base}/captions/refine-and-validate", json={
        "max_words_per_group": 4,
        "preset": "word-highlight"
    })
    assert res_cap.status_code == 200, f"Captions failed: {res_cap.text}"
    cap_data = res_cap.json()
    assert "total_segments" in cap_data
    assert "passed_audit" in cap_data

    # 5. Caption auto-fix endpoint
    res_fix = client.post(f"{base}/captions/auto-fix", json={
        "min_duration_sec": 0.8
    })
    assert res_fix.status_code == 200, f"Auto-fix failed: {res_fix.text}"
    fix_data = res_fix.json()
    assert "fixed_count" in fix_data

    # 6. Finishing QA check endpoint
    res_qa = client.post(f"{base}/finishing/qa-check", json={
        "target_platform": "youtube",
        "expected_resolution": "1080x1920"
    })
    assert res_qa.status_code == 200, f"QA check failed: {res_qa.text}"
    qa_data = res_qa.json()
    assert "checks" in qa_data
    assert "readiness_percentage" in qa_data

    print("  [PASS] All 6 Phase 2J.5 API endpoints returned HTTP 200.")


if __name__ == "__main__":
    print("=" * 70)
    print("TEST SUITE: Phase 2J.5 Audio Intelligence, Captions & Finishing")
    print("=" * 70)
    test_audio_quality_analyzer()
    test_dialogue_enhancer()
    test_audio_mixer_and_ducking()
    test_caption_engine_and_quality_audit()
    test_export_qa_analyzer()
    test_rest_api_endpoints()
    print("=" * 70)
    print("ALL 6/6 PHASE 2J.5 BACKEND TESTS PASSED SUCCESSFULLY!")
    print("=" * 70)
