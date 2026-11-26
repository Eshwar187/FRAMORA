"""
FRAMORA ASR — Standalone FastAPI Inference Server for FRAMORA_ASR_ENDPOINT_URL.
Designed to run outside Render's 512 MB web container (e.g. HF Spaces / Colab / dedicated GPU/CPU worker).
"""

import os
import tempfile
import threading
from typing import Optional

from fastapi import Depends, FastAPI, File, Form, Header, HTTPException, UploadFile, status

from infer import AudioValidationError, transcribe_audio_file


app = FastAPI(title="FRAMORA ASR Inference Service", version="1.0.0")

_MAX_CONCURRENCY = max(1, int(os.getenv("FRAMORA_ASR_MAX_CONCURRENCY", "1")))
_SEMAPHORE = threading.BoundedSemaphore(_MAX_CONCURRENCY)
_CHECKPOINT_DIR = os.getenv("FRAMORA_ASR_MODEL_PATH", "framora-ai/checkpoints/framora_asr_v1/adapter")
_BASE_MODEL = os.getenv("FRAMORA_ASR_BASE_MODEL", "openai/whisper-tiny")
_API_KEY = os.getenv("FRAMORA_ASR_API_KEY", "").strip()
_MAX_DURATION_SEC = float(os.getenv("FRAMORA_ASR_MAX_DURATION_SEC", "1800"))
_MAX_BYTES = int(os.getenv("FRAMORA_ASR_MAX_BYTES", str(25 * 1024 * 1024)))


def _verify_auth(authorization: Optional[str] = Header(default=None)) -> None:
    if not _API_KEY:
        return
    if not authorization or not authorization.startswith("Bearer "):
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Missing Bearer token.")
    token = authorization.split(" ", 1)[1].strip()
    if token != _API_KEY:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid ASR API token.")


@app.get("/health")
def health():
    ckpt_exists = os.path.exists(os.path.join(_CHECKPOINT_DIR, "adapter_config.json"))
    return {
        "status": "ready" if ckpt_exists else "checkpoint_missing",
        "checkpoint_exists": ckpt_exists,
        "base_model": _BASE_MODEL,
        "max_concurrency": _MAX_CONCURRENCY,
    }


@app.post("/transcribe")
async def transcribe(
    file: UploadFile = File(...),
    model_version: Optional[str] = Form(default=None),
    timestamps: str = Form(default="word"),
    _: None = Depends(_verify_auth),
):
    if not os.path.exists(os.path.join(_CHECKPOINT_DIR, "adapter_config.json")):
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="FRAMORA Whisper Tiny LoRA checkpoint is not loaded on this worker.",
        )

    acquired = _SEMAPHORE.acquire(timeout=10)
    if not acquired:
        raise HTTPException(
            status_code=status.HTTP_429_TOO_MANY_REQUESTS,
            detail="ASR worker is at maximum concurrency. Please retry shortly.",
        )

    tmp_path = None
    try:
        suffix = os.path.splitext(file.filename or "audio.mp3")[1] or ".mp3"
        raw = await file.read()
        if len(raw) > _MAX_BYTES:
            raise HTTPException(
                status_code=status.HTTP_413_REQUEST_ENTITY_TOO_LARGE,
                detail=f"Audio payload exceeds {_MAX_BYTES} bytes.",
            )
        with tempfile.NamedTemporaryFile(delete=False, suffix=suffix) as tmp:
            tmp.write(raw)
            tmp_path = tmp.name

        result = transcribe_audio_file(
            audio_path=tmp_path,
            checkpoint_dir=_CHECKPOINT_DIR,
            base_model_id=_BASE_MODEL,
            max_duration_sec=_MAX_DURATION_SEC,
            max_bytes=_MAX_BYTES,
        )
        return result
    except AudioValidationError as ave:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(ave))
    finally:
        _SEMAPHORE.release()
        if tmp_path and os.path.exists(tmp_path):
            try:
                os.remove(tmp_path)
            except OSError:
                pass
