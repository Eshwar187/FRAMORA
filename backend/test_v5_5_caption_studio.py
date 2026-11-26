import os
import sys
import json
import uuid
import shutil
import subprocess
from pathlib import Path
import pytest
from fastapi.testclient import TestClient

ROOT = Path(__file__).resolve().parent.parent
BACKEND_DIR = ROOT / "backend"
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))
if str(ROOT / "framora-ai" / "asr") not in sys.path:
    sys.path.insert(0, str(ROOT / "framora-ai" / "asr"))

from workflows.caption_engine import caption_engine
from subtitle_service import (
    validate_caption_segments_payload,
    generate_srt_from_segments,
    generate_vtt_from_segments,
    generate_ass_from_segments,
    validate_subtitle_content,
    validate_rendered_video_ffprobe,
)
from render_engine import execute_ffmpeg_render
from evaluate_asr import compute_wer, compute_cer, evaluate_predictions
from export_checkpoint import export_manifest


def test_caption_segmentation_and_proportional_fallback():
    transcript_words = {
        "all_words": [
            {"word": "Hello", "start": 0.0, "end": 0.4},
            {"word": "world.", "start": 0.42, "end": 0.9},
            {"word": "This", "start": 1.6, "end": 1.9},
            {"word": "is", "start": 1.92, "end": 2.1},
            {"word": "FRAMORA.", "start": 2.12, "end": 2.8},
        ]
    }
    segs, mode = caption_engine.segment_transcript(transcript_words, max_words_per_group=4, max_line_chars=30, max_lines=2)
    assert mode == "word"
    assert len(segs) == 2
    assert segs[0].end < segs[1].start

    # Segment-level fallback (no word timestamps)
    transcript_segs = {
        "segments": [
            {"id": 0, "start": 0.0, "end": 3.0, "text": "Testing proportional fallback timing without fabrication."}
        ]
    }
    segs_fb, mode_fb = caption_engine.segment_transcript(transcript_segs, max_words_per_group=4)
    assert mode_fb == "segment_proportional_fallback"
    assert len(segs_fb) >= 1
    assert segs_fb[0].start >= 0.0
    assert segs_fb[-1].end <= 3.1


def test_subtitle_export_formats_and_validation():
    raw_segs = [
        {"id": "c1", "start": 0.0, "end": 1.8, "text": "First caption line", "words": [{"word": "First", "start": 0.0, "end": 0.6}, {"word": "caption", "start": 0.6, "end": 1.2}, {"word": "line", "start": 1.2, "end": 1.8}]},
        {"id": "c2", "start": 2.0, "end": 4.2, "text": "Second caption & unicode — café", "words": []},
    ]
    norm = validate_caption_segments_payload(raw_segs)
    style = {
        "fontFamily": "'Inter', sans-serif",
        "fontSize": 32,
        "fontWeight": 700,
        "color": "#FFFFFF",
        "highlightColor": "#D4FF00",
        "strokeColor": "#000000",
        "strokeWidth": 2,
        "boxBackground": "#000000",
        "backgroundOpacity": 0.75,
        "textAlign": "center",
        "positionY": 82,
        "letterSpacing": "0.02em",
    }

    for fmt, gen in [("srt", generate_srt_from_segments), ("vtt", generate_vtt_from_segments), ("ass", generate_ass_from_segments)]:
        content = gen(norm, style)
        val = validate_subtitle_content(content, fmt)
        assert val["valid"] is True
        assert val["cue_count"] == 2

    with pytest.raises(ValueError, match="overlaps"):
        validate_caption_segments_payload([
            {"id": "a", "start": 0.0, "end": 2.5, "text": "One"},
            {"id": "b", "start": 2.0, "end": 3.0, "text": "Two"},
        ])


def test_ffmpeg_ass_burn_in_and_ffprobe(tmp_path):
    if not shutil.which("ffmpeg") or not shutil.which("ffprobe"):
        pytest.skip("FFmpeg/FFprobe not installed")

    src_mp4 = str(tmp_path / "src.mp4")
    out_mp4 = str(tmp_path / "burned.mp4")
    ass_file = str(tmp_path / "subs.ass")

    subprocess.run([
        "ffmpeg", "-y",
        "-f", "lavfi", "-i", "testsrc=duration=2:size=320x240:rate=24",
        "-f", "lavfi", "-i", "sine=frequency=440:duration=2",
        "-c:v", "libx264", "-pix_fmt", "yuv420p", "-c:a", "aac", "-shortest", src_mp4
    ], check=True, stdout=subprocess.PIPE, stderr=subprocess.PIPE)

    ass_txt = generate_ass_from_segments(
        [{"id": "c1", "start": 0.2, "end": 1.8, "text": "Burn-in Verified"}],
        {"fontFamily": "Arial", "fontSize": 24, "color": "#FFFFFF", "positionY": 80},
        play_res_x=320,
        play_res_y=240,
    )
    Path(ass_file).write_text(ass_txt, encoding="utf-8")

    ok, msg = execute_ffmpeg_render(
        input_video=src_mp4,
        output_path=out_mp4,
        start_time=0.0,
        end_time=2.0,
        aspect_ratio="16:9",
        resolution="640x360",
        fps=24,
        ass_subtitle_path=ass_file,
    )
    assert ok is True, msg
    probe = validate_rendered_video_ffprobe(out_mp4, require_audio=True)
    assert probe["validated"] is True
    assert probe["has_audio"] is True
    assert probe["width"] == 640 and probe["height"] == 360


def test_asr_eval_and_manifest(tmp_path):
    assert round(compute_wer("hello world", "hello world"), 4) == 0.0
    assert round(compute_cer("abc", "axc"), 4) == round(1 / 3, 4)
    rep = evaluate_predictions([
        {"reference": "Hello world.", "hypothesis": "Hello world.", "condition": "clean", "words": [{"start": 0.0, "end": 0.5}, {"start": 0.5, "end": 1.0}]}
    ])
    assert rep["wer"] == 0.0
    assert rep["timestamp_monotonic_rate"] == 1.0

    ckpt = tmp_path / "adapter"
    ckpt.mkdir()
    (ckpt / "adapter_config.json").write_text('{"r": 16}', encoding="utf-8")
    manifest = export_manifest(str(ckpt), model_version="1.0.0")
    assert len(manifest["checkpoint_hash"]) == 64


def test_caption_endpoints_auth_persistence_and_export(monkeypatch):
    monkeypatch.setenv("FRAMORA_ASR_ENABLED", "false")
    monkeypatch.delenv("GROQ_API_KEY", raising=False)

    from main import app
    client = TestClient(app)

    email_a = f"cap_a_{uuid.uuid4().hex[:8]}@framora.ai"
    email_b = f"cap_b_{uuid.uuid4().hex[:8]}@framora.ai"
    pw = "StrongPass!123"

    r1 = client.post("/api/auth/register", json={"email": email_a, "password": pw, "full_name": "Cap User A"})
    assert r1.status_code in (200, 201), r1.text
    l1 = client.post("/api/auth/login", json={"email": email_a, "password": pw})
    assert l1.status_code == 200, l1.text
    tok_a = l1.json()["access_token"]

    r2 = client.post("/api/auth/register", json={"email": email_b, "password": pw, "full_name": "Cap User B"})
    assert r2.status_code in (200, 201), r2.text
    l2 = client.post("/api/auth/login", json={"email": email_b, "password": pw})
    assert l2.status_code == 200, l2.text
    tok_b = l2.json()["access_token"]

    proj_resp = client.post("/api/v2/projects", json={"title": "Caption Studio E2E"}, headers={"Authorization": f"Bearer {tok_a}"})
    assert proj_resp.status_code in (200, 201), proj_resp.text
    pid = proj_resp.json()["id"]

    # Unauthenticated -> 401
    assert client.get(f"/api/v2/projects/{pid}/captions").status_code == 401

    # Cross-user -> 403
    assert client.get(f"/api/v2/projects/{pid}/captions", headers={"Authorization": f"Bearer {tok_b}"}).status_code == 403

    # Save edited captions
    save_resp = client.put(
        f"/api/v2/projects/{pid}/captions",
        headers={"Authorization": f"Bearer {tok_a}"},
        json={
            "captionSegments": [
                {"id": "cap-1", "start": 0.0, "end": 1.5, "text": "Edited caption one"},
                {"id": "cap-2", "start": 1.6, "end": 3.2, "text": "Edited caption two"},
            ],
            "captionStyle": {"fontSize": 40, "color": "#FFFFFF"},
        },
    )
    assert save_resp.status_code == 200, save_resp.text
    assert save_resp.json()["version_number"] >= 2

    # Reload persisted captions
    get_resp = client.get(f"/api/v2/projects/{pid}/captions", headers={"Authorization": f"Bearer {tok_a}"})
    assert get_resp.status_code == 200
    assert len(get_resp.json()["captionSegments"]) == 2
    assert get_resp.json()["captionSegments"][0]["text"] == "Edited caption one"

    # Export SRT/VTT/ASS and verify cross-user download is 403
    for fmt in ("srt", "vtt", "ass"):
        exp = client.post(
            f"/api/v2/projects/{pid}/captions/export",
            headers={"Authorization": f"Bearer {tok_a}"},
            json={"format": fmt},
        )
        assert exp.status_code == 200, exp.text
        dl_url = exp.json()["download_url"]
        assert exp.json()["validated"] is True

        dl_ok = client.get(dl_url, headers={"Authorization": f"Bearer {tok_a}"})
        assert dl_ok.status_code == 200
        assert "Edited caption one" in dl_ok.text

        dl_forbidden = client.get(dl_url, headers={"Authorization": f"Bearer {tok_b}"})
        assert dl_forbidden.status_code == 403
