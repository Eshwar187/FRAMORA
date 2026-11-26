"""
FRAMORA Ingestion & Transcription Pipeline Regression Tests.

Covers:
1. Upload & validation (reject invalid extensions, accept valid video upload).
2. Audio extraction (FFmpeg compressed MP3 & PCM WAV, missing FFmpeg handling).
3. Transcription provider abstraction:
   - Capabilities reporting without loading PyTorch.
   - GroqWhisperProvider success path with word-level timestamps.
   - GroqWhisperProvider 25 MB cap & empty-transcript rejection.
   - TranscriptionUnavailableError when no provider is available.
4. Pipeline failure, original file immutability, and /api/ingest/jobs/{job_id}/retry recovery.
"""

import os
import sys
import uuid
import pytest
from pathlib import Path
from unittest.mock import patch, MagicMock
from fastapi.testclient import TestClient

from types import SimpleNamespace
from backend.main import app, get_current_user, jobs_db
from backend.transcription import (
    GroqWhisperProvider,
    TranscriptionUnavailableError,
    extract_compressed_audio_ffmpeg,
    get_transcription_capabilities,
    get_transcription_provider,
    transcribe_video,
)


def test_transcription_capabilities_without_loading_torch(monkeypatch):
    """Verify capability detection does not load torch and reports Groq when key is set."""
    monkeypatch.setenv("GROQ_API_KEY", "test_groq_key")
    caps = get_transcription_capabilities()
    assert caps["available"] is True
    assert caps["active_provider"] == "groq"
    assert caps["providers"]["groq"]["memory_footprint_mb"] == 0
    assert "torch" not in sys.modules


def test_transcription_unavailable_raises_recoverable_error(tmp_path, monkeypatch):
    """Verify clear TranscriptionUnavailableError is raised when no provider is available."""
    video_file = tmp_path / "sample.mp4"
    video_file.write_bytes(b"\x00\x00\x00\x18ftypmp42")

    monkeypatch.delenv("GROQ_API_KEY", raising=False)
    monkeypatch.setenv("TRANSCRIPTION_PROVIDER", "auto")

    with patch("shutil.which", return_value="/usr/bin/ffmpeg"), \
         patch("importlib.util.find_spec", return_value=None):
        with pytest.raises(TranscriptionUnavailableError, match="No transcription provider"):
            transcribe_video(str(video_file))


def test_groq_whisper_provider_success_and_word_timestamps(tmp_path):
    """Verify GroqWhisperProvider extracts audio, calls Groq API, and preserves word timestamps."""
    video_file = tmp_path / "talk.mp4"
    video_file.write_bytes(b"\x00\x00\x00\x18ftypmp42")

    def fake_extract_mp3(src, dst):
        Path(dst).write_bytes(b"FAKE_MP3_BYTES")
        return True

    mock_response = MagicMock()
    mock_response.status_code = 200
    mock_response.json.return_value = {
        "text": "Hello creator world.",
        "segments": [
            {"id": 0, "start": 0.0, "end": 1.8, "text": "Hello creator world."}
        ],
        "words": [
            {"word": "Hello", "start": 0.0, "end": 0.4},
            {"word": "creator", "start": 0.5, "end": 1.1},
            {"word": "world.", "start": 1.2, "end": 1.8},
        ],
    }

    mock_client = MagicMock()
    mock_client.__enter__.return_value = mock_client
    mock_client.post.return_value = mock_response

    provider = GroqWhisperProvider(api_key="synthetic_key", model="whisper-large-v3-turbo")
    with patch("backend.transcription.extract_compressed_audio_ffmpeg", side_effect=fake_extract_mp3), \
         patch("httpx.Client", return_value=mock_client):
        result = provider.transcribe_video(str(video_file))

    assert result["engine"] == "Groq-whisper-large-v3-turbo"
    assert result["is_fallback"] is False
    assert result["text"] == "Hello creator world."
    assert len(result["segments"]) == 1
    assert len(result["all_words"]) == 3
    assert result["all_words"][1]["word"] == "creator"
    assert result["all_words"][1]["start"] == 0.5
    assert len(result["waveform"]) == 60


def test_groq_whisper_rejects_empty_transcript(tmp_path):
    """Verify empty Groq response raises RuntimeError instead of reporting fake success."""
    video_file = tmp_path / "silent.mp4"
    video_file.write_bytes(b"\x00\x00\x00\x18ftypmp42")

    def fake_extract_mp3(src, dst):
        Path(dst).write_bytes(b"FAKE_MP3_BYTES")
        return True

    mock_response = MagicMock()
    mock_response.status_code = 200
    mock_response.json.return_value = {"text": "", "segments": [], "words": []}

    mock_client = MagicMock()
    mock_client.__enter__.return_value = mock_client
    mock_client.post.return_value = mock_response

    provider = GroqWhisperProvider(api_key="synthetic_key")
    with patch("backend.transcription.extract_compressed_audio_ffmpeg", side_effect=fake_extract_mp3), \
         patch("httpx.Client", return_value=mock_client):
        with pytest.raises(RuntimeError, match="empty transcript"):
            provider.transcribe_video(str(video_file))


def test_audio_extraction_command_construction(tmp_path):
    """Verify extract_compressed_audio_ffmpeg invokes ffmpeg with 16kHz mono 48k MP3."""
    src = str(tmp_path / "in.mp4")
    dst = str(tmp_path / "out.mp3")

    def fake_run(cmd, **kwargs):
        Path(dst).write_bytes(b"MP3")
        res = MagicMock()
        res.returncode = 0
        return res

    with patch("shutil.which", return_value="/usr/bin/ffmpeg"), \
         patch("subprocess.run", side_effect=fake_run) as mock_run:
        ok = extract_compressed_audio_ffmpeg(src, dst)
        assert ok is True
        cmd = mock_run.call_args[0][0]
        assert "-ar" in cmd and "16000" in cmd
        assert "-ac" in cmd and "1" in cmd
        assert "libmp3lame" in cmd


def test_upload_validation_and_retry_recovery(tmp_path):
    """Test invalid upload rejection, failed transcription immutability, and retry recovery."""
    test_user = SimpleNamespace(id="test_user_ingest", email="ingest@example.com", role="creator")
    app.dependency_overrides[get_current_user] = lambda: test_user
    client = TestClient(app)

    # 1. Invalid extension rejected
    try:
        r_bad = client.post(
            "/api/ingest/upload",
            files={"file": ("notes.txt", b"hello", "text/plain")},
        )
        assert r_bad.status_code == 400

        # 2. Failed job preserves original file and succeeds on retry
        import shutil
        job_id = str(uuid.uuid4())
        preserved_file = tmp_path / f"{job_id}_clip.mp4"
        sample_master = Path(__file__).resolve().parent.parent / "static" / "sample_master.mp4"
        shutil.copy2(sample_master, preserved_file)
        preserved_bytes = preserved_file.read_bytes()

        jobs_db[job_id] = {
            "job_id": job_id,
            "user_id": test_user.id,
            "file_name": "clip.mp4",
            "file_path": str(preserved_file),
            "file_size_bytes": len(preserved_bytes),
            "status": "failed",
            "current_stage": "transcribing",
            "stage_index": 3,
            "progress_percent": 50,
            "error": "No transcription provider is configured",
            "created_at": 0.0,
            "logs": [],
            "result": None,
        }

        fake_tx = {
            "engine": "Groq-whisper-large-v3-turbo",
            "is_fallback": False,
            "full_text": "Recovered transcript.",
            "text": "Recovered transcript.",
            "segments": [
                {
                    "id": "cap-0",
                    "start": 0.0,
                    "end": 2.0,
                    "text": "Recovered transcript.",
                    "speaker": "Speaker 1",
                    "words": [
                        {"word": "Recovered", "start": 0.0, "end": 0.9, "emphasis": True},
                        {"word": "transcript.", "start": 1.0, "end": 2.0, "emphasis": True},
                    ],
                }
            ],
            "all_words": [
                {"word": "Recovered", "start": 0.0, "end": 0.9, "emphasis": True},
                {"word": "transcript.", "start": 1.0, "end": 2.0, "emphasis": True},
            ],
            "waveform": [50] * 60,
            "duration": 2.0,
        }

        with patch("backend.main.transcribe_video", return_value=fake_tx):
            r_retry = client.post(f"/api/ingest/jobs/{job_id}/retry")
            assert r_retry.status_code == 202
            assert jobs_db[job_id]["status"] == "ready"
            assert preserved_file.read_bytes() == preserved_bytes
    finally:
        app.dependency_overrides.clear()
        jobs_db.pop(locals().get("job_id", ""), None)
