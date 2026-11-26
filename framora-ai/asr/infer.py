"""
FRAMORA ASR — Standalone Whisper Tiny LoRA Inference Engine.
Features:
- Thread-safe singleton model cache (avoids repeated weight loads)
- Chunked inference for long audio (>30s)
- Silence & corrupt audio detection via wave/FFprobe
- Max duration & file size enforcement
- Returns segments, word-level timestamps (or segment fallback flag), model_version, and checkpoint_hash
"""

import json
import math
import os
import struct
import subprocess
import threading
import wave
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple


_MODEL_LOCK = threading.Lock()
_CACHED_ENGINE: Dict[str, Any] = {}


class AudioValidationError(ValueError):
    """Raised when input audio is missing, corrupt, empty, silent, or exceeds limits."""


def probe_audio_info(audio_path: str) -> Dict[str, Any]:
    if not os.path.exists(audio_path):
        raise AudioValidationError(f"Audio file not found: {audio_path}")
    size_bytes = os.path.getsize(audio_path)
    if size_bytes == 0:
        raise AudioValidationError("Audio file is empty (0 bytes).")

    cmd = [
        "ffprobe",
        "-v", "error",
        "-show_entries", "format=duration:stream=codec_type,sample_rate,channels",
        "-of", "json",
        audio_path,
    ]
    try:
        res = subprocess.run(cmd, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True, timeout=20)
        if res.returncode != 0:
            raise AudioValidationError(f"Corrupt or unreadable audio: {res.stderr.strip()[:200]}")
        data = json.loads(res.stdout or "{}")
    except AudioValidationError:
        raise
    except Exception as exc:
        raise AudioValidationError(f"Failed to probe audio: {exc}") from exc

    streams = data.get("streams") or []
    audio_stream = next((s for s in streams if s.get("codec_type") == "audio"), None)
    if not audio_stream:
        raise AudioValidationError("No audio stream found in media file.")

    duration = float((data.get("format") or {}).get("duration") or 0.0)
    if duration <= 0.05:
        raise AudioValidationError(f"Audio duration too short ({duration:.3f}s).")

    return {
        "duration_seconds": duration,
        "size_bytes": size_bytes,
        "sample_rate": int(audio_stream.get("sample_rate") or 0),
        "channels": int(audio_stream.get("channels") or 0),
    }


def detect_wav_silence(wav_path: str, rms_threshold: float = 0.0015) -> Tuple[bool, float]:
    """Checks 16-bit PCM WAV RMS amplitude to detect pure silence."""
    if not wav_path.lower().endswith(".wav") or not os.path.exists(wav_path):
        return False, 1.0
    try:
        with wave.open(wav_path, "rb") as wf:
            n_frames = wf.getnframes()
            if n_frames == 0:
                return True, 0.0
            sample_width = wf.getsampwidth()
            if sample_width != 2:
                return False, 1.0
            raw = wf.readframes(min(n_frames, 16000 * 60))
            count = len(raw) // 2
            if count == 0:
                return True, 0.0
            samples = struct.unpack(f"<{count}h", raw[: count * 2])
            mean_sq = sum((s / 32768.0) ** 2 for s in samples) / count
            rms = math.sqrt(mean_sq)
            return rms < rms_threshold, round(rms, 6)
    except Exception:
        return False, 1.0


def load_framora_asr_pipeline(
    checkpoint_dir: str,
    base_model_id: str = "openai/whisper-tiny",
) -> Dict[str, Any]:
    ckpt_path = Path(checkpoint_dir)
    if not ckpt_path.exists():
        raise FileNotFoundError(f"FRAMORA ASR checkpoint directory not found: {checkpoint_dir}")

    manifest_path = ckpt_path / "version_manifest.json"
    manifest: Dict[str, Any] = {}
    if manifest_path.exists():
        with open(manifest_path, "r", encoding="utf-8") as f:
            manifest = json.load(f)

    cache_key = f"{ckpt_path.resolve()}::{base_model_id}"
    with _MODEL_LOCK:
        if cache_key in _CACHED_ENGINE:
            return _CACHED_ENGINE[cache_key]

        import torch
        from peft import PeftModel
        from transformers import WhisperForConditionalGeneration, WhisperProcessor, pipeline as hf_pipeline

        processor = WhisperProcessor.from_pretrained(
            str(ckpt_path) if (ckpt_path / "preprocessor_config.json").exists() else base_model_id
        )
        base_model = WhisperForConditionalGeneration.from_pretrained(base_model_id)
        model = PeftModel.from_pretrained(base_model, str(ckpt_path))
        model.eval()
        device = 0 if torch.cuda.is_available() else -1

        asr_pipe = hf_pipeline(
            "automatic-speech-recognition",
            model=model,
            tokenizer=processor.tokenizer,
            feature_extractor=processor.feature_extractor,
            chunk_length_s=30,
            stride_length_s=(5, 5),
            device=device,
        )

        bundle = {
            "pipe": asr_pipe,
            "model_version": manifest.get("model_version", os.getenv("FRAMORA_ASR_MODEL_VERSION", "1.0.0")),
            "checkpoint_hash": manifest.get("checkpoint_hash", "unverified"),
        }
        _CACHED_ENGINE[cache_key] = bundle
        return bundle


def transcribe_audio_file(
    audio_path: str,
    checkpoint_dir: str,
    base_model_id: str = "openai/whisper-tiny",
    max_duration_sec: float = 1800.0,
    max_bytes: int = 26_214_400,
) -> Dict[str, Any]:
    info = probe_audio_info(audio_path)
    if info["size_bytes"] > max_bytes:
        raise AudioValidationError(f"Audio size {info['size_bytes']} exceeds limit of {max_bytes} bytes.")
    if info["duration_seconds"] > max_duration_sec:
        raise AudioValidationError(
            f"Audio duration {info['duration_seconds']:.1f}s exceeds limit of {max_duration_sec:.1f}s."
        )

    is_silent, rms = detect_wav_silence(audio_path)
    bundle = load_framora_asr_pipeline(checkpoint_dir, base_model_id=base_model_id)
    if is_silent:
        return {
            "model_version": bundle["model_version"],
            "checkpoint_hash": bundle["checkpoint_hash"],
            "language": "en",
            "duration_seconds": info["duration_seconds"],
            "is_silent": True,
            "rms": rms,
            "text": "",
            "segments": [],
            "timestamp_granularity": "none",
        }

    granularity = "word"
    try:
        out = bundle["pipe"](audio_path, return_timestamps="word")
    except Exception:
        granularity = "segment"
        out = bundle["pipe"](audio_path, return_timestamps=True)

    full_text = (out.get("text") or "").strip()
    chunks = out.get("chunks") or []

    words: List[Dict[str, Any]] = []
    segments: List[Dict[str, Any]] = []

    if granularity == "word":
        for c in chunks:
            word_text = str(c.get("text", "")).strip()
            if not word_text:
                continue
            ts = c.get("timestamp") or (0.0, 0.0)
            st = float(ts[0] or 0.0)
            en = float(ts[1] if ts[1] is not None else st + 0.25)
            if en <= st:
                en = st + 0.15
            words.append({"word": word_text, "start": round(st, 3), "end": round(en, 3)})
        if full_text:
            segments.append(
                {
                    "id": 0,
                    "start": words[0]["start"] if words else 0.0,
                    "end": words[-1]["end"] if words else round(info["duration_seconds"], 3),
                    "text": full_text,
                    "words": words,
                }
            )
    else:
        for idx, c in enumerate(chunks):
            seg_text = str(c.get("text", "")).strip()
            if not seg_text:
                continue
            ts = c.get("timestamp") or (0.0, info["duration_seconds"])
            st = float(ts[0] or 0.0)
            en = float(ts[1] if ts[1] is not None else info["duration_seconds"])
            if en <= st:
                en = st + 0.5
            segments.append({"id": idx, "start": round(st, 3), "end": round(en, 3), "text": seg_text, "words": []})

    return {
        "model_version": bundle["model_version"],
        "checkpoint_hash": bundle["checkpoint_hash"],
        "language": "en",
        "duration_seconds": info["duration_seconds"],
        "is_silent": False,
        "rms": rms,
        "text": full_text,
        "segments": segments,
        "timestamp_granularity": granularity if chunks else "none",
    }
