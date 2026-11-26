"""
FRAMORA V5.3.7 — ASR-Pending Workflow & Own-Model Adapter Tests.

Covers:
1. No transcription provider configured -> job enters 'awaiting_transcription' (NOT 'failed').
2. Upload, metadata, audio extraction, waveform, and video playback work independently.
3. Extracted audio remains accessible via ?kind=audio after backend restart.
4. Cross-user isolation on ?kind=audio (403 Forbidden).
5. Resuming from 'awaiting_transcription' uses persisted extracted audio without repeating Stage 2.
6. FramoraLoRAWhisperProvider remains unavailable unless explicitly enabled & configured,
   and supports remote inference endpoint with model_version and word timestamps.
"""

import os
from pathlib import Path
from unittest.mock import MagicMock, patch

import pytest
from fastapi.testclient import TestClient

from backend.auth.service import AuthService
from backend.db.init_db import init_database
from backend.db.models import MediaProcessingJob, User
from backend.db.session import get_session, transactional_session
from backend.main import (
    UPLOAD_DIR,
    StorageManager,
    TranscriptionUnavailableError as MainTranscriptionUnavailableError,
    app,
    get_current_user,
    jobs_db,
)
from backend.storage_provider import LocalStorageProvider
from backend.transcription import (
    FramoraLoRAWhisperProvider,
    TranscriptionUnavailableError,
    get_transcription_capabilities,
)

SAMPLE_MP4 = Path(__file__).resolve().parent.parent / "static" / "sample_master.mp4"


def _create_user(prefix: str) -> User:
    import uuid
    with transactional_session() as s:
        u = AuthService.register_user(
            s,
            email=f"{prefix}_{uuid.uuid4().hex[:8]}@framora.test",
            password="TestPass!123",
            full_name=prefix,
        )
        s.flush()
        s.expunge(u)
        return u


@pytest.fixture(autouse=True)
def _isolated_storage(tmp_path, monkeypatch):
    init_database()
    store = LocalStorageProvider(base_dir=tmp_path / "storage")
    monkeypatch.setattr(StorageManager, "get_provider", classmethod(lambda cls: store))
    yield
    app.dependency_overrides.clear()


def test_framora_lora_provider_disabled_by_default_and_remote_adapter(tmp_path, monkeypatch):
    """FramoraLoRAWhisperProvider is honest about availability and supports remote endpoint inference."""
    monkeypatch.delenv("FRAMORA_ASR_ENABLED", raising=False)
    monkeypatch.delenv("FRAMORA_ASR_ENDPOINT_URL", raising=False)
    monkeypatch.delenv("FRAMORA_ASR_MODEL_PATH", raising=False)

    caps = get_transcription_capabilities()
    assert "framora_lora" in caps["providers"]
    assert caps["providers"]["framora_lora"]["available"] is False

    provider_off = FramoraLoRAWhisperProvider()
    assert provider_off.is_available() is False
    with pytest.raises(TranscriptionUnavailableError):
        provider_off.transcribe_video(str(SAMPLE_MP4))

    # Enable remote inference endpoint with mocked HTTP response
    monkeypatch.setenv("FRAMORA_ASR_ENABLED", "true")
    monkeypatch.setenv("FRAMORA_ASR_ENDPOINT_URL", "https://asr.framora.internal/transcribe")
    monkeypatch.setenv("FRAMORA_ASR_MODEL_VERSION", "whisper-tiny-lora-v1")

    fake_audio = tmp_path / "sample.mp3"
    fake_audio.write_bytes(b"ID3_FAKE_AUDIO")

    mock_resp = MagicMock()
    mock_resp.status_code = 200
    mock_resp.json.return_value = {
        "text": "Framora speech model works.",
        "segments": [
            {
                "id": 0,
                "start": 0.0,
                "end": 2.4,
                "text": "Framora speech model works.",
                "words": [
                    {"word": "Framora", "start": 0.0, "end": 0.6},
                    {"word": "works.", "start": 1.8, "end": 2.4},
                ],
            }
        ],
    }

    with patch("httpx.Client") as mock_client_cls:
        mock_client_cls.return_value.__enter__.return_value.post.return_value = mock_resp
        provider_on = FramoraLoRAWhisperProvider()
        assert provider_on.is_available() is True
        res = provider_on.transcribe_video(str(fake_audio))

    assert res["engine"] == "FRAMORA-Whisper-LoRA (whisper-tiny-lora-v1)"
    assert res["text"] == "Framora speech model works."
    assert len(res["all_words"]) == 2


def test_awaiting_transcription_audio_persistence_and_resume_without_reextraction(monkeypatch):
    """
    1. Upload with no ASR provider -> completes Stage 2, enters 'awaiting_transcription' (error=None).
    2. After simulated restart, ?kind=audio returns extracted audio (200) and blocks User B (403).
    3. Resuming via /retry when ASR becomes available does NOT re-run probe_media_metadata or extract_ingest_audio.
    """
    owner = _create_user("v537_owner")
    other = _create_user("v537_other")

    app.dependency_overrides[get_current_user] = lambda: owner
    client = TestClient(app)

    with patch(
        "backend.main.transcribe_video",
        side_effect=MainTranscriptionUnavailableError("Media processed successfully. Transcription is awaiting FRAMORA's AI speech model."),
    ):
        with open(SAMPLE_MP4, "rb") as f:
            r_up = client.post("/api/ingest/upload", files={"file": ("sample_master.mp4", f, "video/mp4")})
    assert r_up.status_code == 202
    job_id = r_up.json()["job_id"]

    # Verify awaiting_transcription state & non-fabricated result
    r_st = client.get(f"/api/ingest/jobs/{job_id}")
    assert r_st.status_code == 200
    st = r_st.json()
    assert st["status"] == "awaiting_transcription"
    assert st["error"] is None
    assert st["result"] is not None
    assert st["result"]["captions"] == []
    assert st["result"]["highlights"] == []
    assert len(st["result"]["waveform"]) == 40

    # Simulate backend restart
    jobs_db.pop(job_id, None)
    upload_disk = os.path.join(UPLOAD_DIR, f"{job_id}_sample_master.mp4")
    if os.path.exists(upload_disk):
        os.remove(upload_disk)

    # Extracted audio remains accessible after restart
    r_aud = client.get(f"/api/ingest/media/{job_id}?kind=audio")
    assert r_aud.status_code == 200
    assert len(r_aud.content) > 0

    # Cross-user isolation on extracted audio
    app.dependency_overrides[get_current_user] = lambda: other
    assert client.get(f"/api/ingest/media/{job_id}?kind=audio").status_code == 403

    # Resume when ASR becomes available — verify Stage 2 extraction is NOT repeated
    app.dependency_overrides[get_current_user] = lambda: owner
    fake_tx = {
        "engine": "FRAMORA-Whisper-LoRA (whisper-tiny-lora-v1)",
        "is_fallback": False,
        "full_text": "Resumed directly from persisted audio.",
        "text": "Resumed directly from persisted audio.",
        "segments": [
            {
                "id": "cap-0",
                "start": 0.0,
                "end": 13.0,
                "text": "Resumed directly from persisted audio.",
                "speaker": "Speaker 1",
                "words": [
                    {"word": "Resumed", "start": 0.0, "end": 0.6, "emphasis": True},
                    {"word": "audio.", "start": 12.2, "end": 13.0, "emphasis": True},
                ],
            }
        ],
        "all_words": [
            {"word": "Resumed", "start": 0.0, "end": 0.6, "emphasis": True},
            {"word": "audio.", "start": 12.2, "end": 13.0, "emphasis": True},
        ],
        "waveform": [45] * 40,
        "duration": 13.0,
    }

    with patch("backend.main.probe_media_metadata", side_effect=AssertionError("Should not re-probe")) as _, \
         patch("backend.main.extract_ingest_audio", side_effect=AssertionError("Should not re-extract")) as _, \
         patch("backend.main.transcribe_video", return_value=fake_tx):
        r_res = client.post(f"/api/ingest/jobs/{job_id}/retry")
        assert r_res.status_code == 202

    r_done = client.get(f"/api/ingest/jobs/{job_id}")
    assert r_done.status_code == 200
    done = r_done.json()
    assert done["status"] == "ready"
    assert len(done["result"]["captions"]) == 1
    assert len(done["result"]["highlights"]) >= 1
