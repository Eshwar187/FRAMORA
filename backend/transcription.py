"""
FRAMORA Transcription Service & Pluggable Provider Abstraction.
Supports:
1. GroqWhisperProvider: Zero-local-RAM cloud Whisper API (free tier, no credit card, word timestamps).
2. FasterWhisperProvider: Lightweight CTranslate2 local inference (no PyTorch required).
3. LocalWhisperProvider: Local OpenAI Whisper + PyTorch inference.

Preserves word-level timestamps, never fabricates transcripts, and raises a clear
recoverable TranscriptionUnavailableError when no provider is configured/installed.
"""

import os
import json
import shutil
import subprocess
import tempfile
import threading
import importlib.util
from typing import Dict, Any, List, Optional, Tuple


def ensure_ffmpeg_on_path():
    """Ensures FFmpeg is discoverable on PATH."""
    if not shutil.which("ffmpeg") or not shutil.which("ffprobe"):
        candidates = [
            os.path.join(os.environ.get("LOCALAPPDATA", ""), "Microsoft", "WinGet", "Links"),
            os.path.join(os.environ.get("LOCALAPPDATA", ""), "Programs", "Kdenlive", "bin"),
            r"C:\ffmpeg\bin",
            os.path.join(os.environ.get("PROGRAMFILES", ""), "ffmpeg", "bin")
        ]
        for c in candidates:
            if c and os.path.exists(os.path.join(c, "ffmpeg.exe")):
                os.environ["PATH"] = c + os.pathsep + os.environ["PATH"]
                break


ensure_ffmpeg_on_path()

COLAB_PIPELINE_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), "colab_pipeline")

# In-memory model cache to avoid re-reading gigabytes of weights on every upload
_LOADED_WHISPER_CACHE: Dict[str, Any] = {}
WORD_TIMESTAMPS_PATH = os.path.join(COLAB_PIPELINE_DIR, "word_timestamps.json")

GROQ_API_URL = "https://api.groq.com/openai/v1/audio/transcriptions"
GROQ_MAX_FILE_BYTES = 25 * 1024 * 1024  # 25 MB free-tier request cap
FRAMORA_ASR_MAX_BYTES = int(os.getenv("FRAMORA_ASR_MAX_BYTES", str(25 * 1024 * 1024)))
FRAMORA_ASR_MAX_DURATION_SEC = float(os.getenv("FRAMORA_ASR_MAX_DURATION_SEC", "1800"))
_FRAMORA_ASR_CONCURRENCY = max(1, int(os.getenv("FRAMORA_ASR_MAX_CONCURRENCY", "2")))
_FRAMORA_ASR_SEMAPHORE = threading.BoundedSemaphore(_FRAMORA_ASR_CONCURRENCY)


class TranscriptionUnavailableError(RuntimeError):
    """Raised when no transcription provider is available or configured."""


def _is_framora_lora_configured() -> bool:
    """Checks whether the custom FRAMORA Whisper-Tiny LoRA adapter is explicitly enabled and backed by an endpoint or checkpoint."""
    enabled = os.getenv("FRAMORA_ASR_ENABLED", "false").strip().lower() in ("1", "true", "yes")
    if not enabled:
        return False
    endpoint = os.getenv("FRAMORA_ASR_ENDPOINT_URL", "").strip()
    if endpoint:
        return True
    model_path = os.getenv("FRAMORA_ASR_MODEL_PATH", "").strip()
    if model_path and os.path.exists(model_path):
        return (
            importlib.util.find_spec("transformers") is not None
            and importlib.util.find_spec("peft") is not None
            and importlib.util.find_spec("torch") is not None
        )
    return False


def is_whisper_available() -> Tuple[bool, str]:
    """Check if any transcription provider (FRAMORA LoRA, Groq API, faster-whisper, or local whisper) is available."""
    if _is_framora_lora_configured():
        return True, "framora_lora"

    if os.getenv("GROQ_API_KEY", "").strip():
        return True, "groq"

    if importlib.util.find_spec("faster_whisper") is not None:
        return True, "faster_whisper"

    if importlib.util.find_spec("whisper") is not None and importlib.util.find_spec("torch") is not None:
        return True, "whisper"

    return False, "none"


def get_transcription_capabilities() -> Dict[str, Any]:
    """Reports honest availability of configured transcription providers without loading heavy weights."""
    framora_available = _is_framora_lora_configured()
    framora_version = os.getenv("FRAMORA_ASR_MODEL_VERSION", "whisper-tiny-lora-unconfigured").strip()
    groq_configured = bool(os.getenv("GROQ_API_KEY", "").strip())
    faster_installed = importlib.util.find_spec("faster_whisper") is not None
    whisper_installed = (
        importlib.util.find_spec("whisper") is not None
        and importlib.util.find_spec("torch") is not None
    )
    available, active_provider = is_whisper_available()
    return {
        "available": available,
        "active_provider": active_provider,
        "providers": {
            "framora_lora": {
                "available": framora_available,
                "model_version": framora_version,
                "memory_footprint_mb": 0 if os.getenv("FRAMORA_ASR_ENDPOINT_URL", "").strip() else "~250-350",
            },
            "groq": {"available": groq_configured, "memory_footprint_mb": 0},
            "faster_whisper": {"available": faster_installed, "memory_footprint_mb": "~300-500"},
            "local_whisper": {"available": whisper_installed, "memory_footprint_mb": "~400-650+"},
        },
    }


def extract_audio_ffmpeg(video_path: str, output_wav_path: str) -> bool:
    """Extracts 16kHz mono 16-bit PCM WAV from video via FFmpeg."""
    ensure_ffmpeg_on_path()
    ffmpeg_cmd = shutil.which("ffmpeg")
    if not ffmpeg_cmd:
        return False

    cmd = [
        ffmpeg_cmd, "-y",
        "-i", video_path,
        "-vn",
        "-acodec", "pcm_s16le",
        "-ar", "16000",
        "-ac", "1",
        output_wav_path
    ]
    try:
        res = subprocess.run(cmd, stdout=subprocess.PIPE, stderr=subprocess.PIPE, timeout=60)
        return res.returncode == 0 and os.path.exists(output_wav_path)
    except Exception:
        return False


def extract_compressed_audio_ffmpeg(video_path: str, output_mp3_path: str) -> bool:
    """Extracts lightweight 16kHz mono MP3 (48 kbps) for cloud transcription APIs."""
    ensure_ffmpeg_on_path()
    ffmpeg_cmd = shutil.which("ffmpeg")
    if not ffmpeg_cmd:
        return False

    cmd = [
        ffmpeg_cmd, "-y",
        "-i", video_path,
        "-vn",
        "-acodec", "libmp3lame",
        "-ar", "16000",
        "-ac", "1",
        "-b:a", "48k",
        output_mp3_path
    ]
    try:
        res = subprocess.run(cmd, stdout=subprocess.PIPE, stderr=subprocess.PIPE, timeout=90)
        return res.returncode == 0 and os.path.exists(output_mp3_path) and os.path.getsize(output_mp3_path) > 0
    except Exception:
        return False


class BaseTranscriptionProvider:
    """Abstract interface for speech-to-text transcription providers."""

    name: str = "base"

    def is_available(self) -> bool:
        return False

    def transcribe_video(self, file_path: str) -> Dict[str, Any]:
        raise NotImplementedError


class GroqWhisperProvider(BaseTranscriptionProvider):
    """
    Zero-local-RAM transcription using Groq's OpenAI-compatible Whisper API.
    Free tier requires no credit card and supports word-level timestamps.
    """

    name = "groq"

    def __init__(self, api_key: Optional[str] = None, model: Optional[str] = None):
        self.api_key = (api_key if api_key is not None else os.getenv("GROQ_API_KEY", "")).strip()
        self.model = (model or os.getenv("GROQ_WHISPER_MODEL", "whisper-large-v3-turbo")).strip()

    def is_available(self) -> bool:
        return bool(self.api_key)

    def transcribe_video(self, file_path: str) -> Dict[str, Any]:
        if not self.is_available():
            raise TranscriptionUnavailableError("GROQ_API_KEY is not configured.")

        import httpx

        lower_ext = os.path.splitext(file_path)[1].lower()
        created_temp = False
        if lower_ext in (".mp3", ".wav") and os.path.exists(file_path) and os.path.getsize(file_path) > 0:
            temp_audio_path = file_path
            mime_type = "audio/mpeg" if lower_ext == ".mp3" else "audio/wav"
        else:
            # Prefer compact 16kHz mono MP3 to stay well under Groq's 25 MB limit; fall back to WAV if needed.
            with tempfile.NamedTemporaryFile(suffix=".mp3", delete=False) as tmp_mp3:
                temp_audio_path = tmp_mp3.name
            mime_type = "audio/mpeg"
            created_temp = True

        try:
            if created_temp and not extract_compressed_audio_ffmpeg(file_path, temp_audio_path):
                # Fallback to WAV if libmp3lame is unavailable in FFmpeg build
                try:
                    os.remove(temp_audio_path)
                except OSError:
                    pass
                with tempfile.NamedTemporaryFile(suffix=".wav", delete=False) as tmp_wav:
                    temp_audio_path = tmp_wav.name
                mime_type = "audio/wav"
                if not extract_audio_ffmpeg(file_path, temp_audio_path) or os.path.getsize(temp_audio_path) == 0:
                    raise RuntimeError(f"FFmpeg failed to extract audio from '{os.path.basename(file_path)}'.")

            audio_size = os.path.getsize(temp_audio_path)
            if audio_size > GROQ_MAX_FILE_BYTES:
                raise RuntimeError(
                    f"Extracted audio ({audio_size / (1024 * 1024):.1f} MB) exceeds Groq free-tier 25 MB per-request limit."
                )

            headers = {"Authorization": f"Bearer {self.api_key}"}
            data = [
                ("model", self.model),
                ("response_format", "verbose_json"),
                ("timestamp_granularities[]", "word"),
                ("timestamp_granularities[]", "segment"),
            ]

            with open(temp_audio_path, "rb") as audio_file:
                files = {"file": (os.path.basename(temp_audio_path), audio_file, mime_type)}
                with httpx.Client(timeout=120.0) as client:
                    response = client.post(GROQ_API_URL, headers=headers, data=data, files=files)

            if response.status_code == 401:
                raise TranscriptionUnavailableError("Groq transcription authentication failed (invalid GROQ_API_KEY).")
            if response.status_code == 429:
                raise RuntimeError("Groq transcription rate limit reached. Please retry shortly.")
            if response.status_code >= 400:
                raise RuntimeError(f"Groq transcription API error ({response.status_code}): {response.text[:300]}")

            payload = response.json()
            raw_segments = payload.get("segments") or []
            top_words = payload.get("words") or []
            full_text = (payload.get("text") or "").strip()

            # Groq/OpenAI verbose_json may return words at top-level rather than nested inside segments.
            if top_words and raw_segments and not any(seg.get("words") for seg in raw_segments):
                for seg in raw_segments:
                    s_start = float(seg.get("start", 0.0))
                    s_end = float(seg.get("end", s_start + 1.0))
                    seg["words"] = [
                        w for w in top_words
                        if s_start - 0.05 <= float(w.get("start", 0.0)) <= s_end + 0.05
                    ]
            elif top_words and not raw_segments:
                raw_segments = [{
                    "id": 0,
                    "start": float(top_words[0].get("start", 0.0)),
                    "end": float(top_words[-1].get("end", 1.0)),
                    "text": full_text,
                    "words": top_words,
                }]

            if not full_text and not raw_segments:
                raise RuntimeError("Transcription provider returned an empty transcript.")

            return _format_transcript_result(
                raw_segments,
                full_text,
                f"Groq-{self.model}",
                is_fallback=False,
            )
        finally:
            if created_temp and os.path.exists(temp_audio_path):
                try:
                    os.remove(temp_audio_path)
                except OSError:
                    pass


class FasterWhisperProvider(BaseTranscriptionProvider):
    """Lightweight CTranslate2 local Whisper provider (no PyTorch required)."""

    name = "faster_whisper"

    def is_available(self) -> bool:
        return importlib.util.find_spec("faster_whisper") is not None

    def transcribe_video(self, file_path: str) -> Dict[str, Any]:
        if not self.is_available():
            raise TranscriptionUnavailableError("faster-whisper is not installed.")

        with tempfile.NamedTemporaryFile(suffix=".wav", delete=False) as tmp_audio:
            temp_wav_path = tmp_audio.name

        try:
            if not extract_audio_ffmpeg(file_path, temp_wav_path) or os.path.getsize(temp_wav_path) == 0:
                raise RuntimeError(f"FFmpeg failed to extract audio from '{os.path.basename(file_path)}'.")

            from faster_whisper import WhisperModel

            model_name = os.getenv("WHISPER_MODEL", "tiny").strip().lower()
            cache_key = f"faster_{model_name}_cpu"
            if cache_key in _LOADED_WHISPER_CACHE:
                model = _LOADED_WHISPER_CACHE[cache_key]
            else:
                model = WhisperModel(model_name, device="cpu", compute_type="int8")
                _LOADED_WHISPER_CACHE[cache_key] = model

            segments_iter, _info = model.transcribe(temp_wav_path, word_timestamps=True, beam_size=1)
            raw_segments: List[Dict[str, Any]] = []
            text_parts: List[str] = []
            for idx, seg in enumerate(segments_iter):
                seg_text = (seg.text or "").strip()
                if seg_text:
                    text_parts.append(seg_text)
                words = [
                    {"word": w.word, "start": w.start, "end": w.end}
                    for w in (seg.words or [])
                ]
                raw_segments.append({
                    "id": idx,
                    "start": seg.start,
                    "end": seg.end,
                    "text": seg_text,
                    "words": words,
                })

            full_text = " ".join(text_parts).strip()
            if not full_text and not raw_segments:
                raise RuntimeError("faster-whisper returned an empty transcript.")

            return _format_transcript_result(
                raw_segments,
                full_text,
                f"FasterWhisper-{model_name.capitalize()} (CPU-INT8)",
                is_fallback=False,
            )
        finally:
            if os.path.exists(temp_wav_path):
                try:
                    os.remove(temp_wav_path)
                except OSError:
                    pass


class LocalWhisperProvider(BaseTranscriptionProvider):
    """Local OpenAI Whisper + PyTorch provider (suitable for local dev or GPU workers)."""

    name = "local_whisper"

    def is_available(self) -> bool:
        return (
            importlib.util.find_spec("whisper") is not None
            and importlib.util.find_spec("torch") is not None
        )

    def transcribe_video(self, file_path: str) -> Dict[str, Any]:
        if not self.is_available():
            raise TranscriptionUnavailableError("Local openai-whisper / PyTorch is not installed.")

        with tempfile.NamedTemporaryFile(suffix=".wav", delete=False) as tmp_audio:
            temp_wav_path = tmp_audio.name

        try:
            extract_ok = extract_audio_ffmpeg(file_path, temp_wav_path)
            if not extract_ok or not os.path.exists(temp_wav_path) or os.path.getsize(temp_wav_path) == 0:
                raise RuntimeError(f"FFmpeg failed to extract audio from '{os.path.basename(file_path)}'.")

            import torch
            import whisper

            device = "cuda" if torch.cuda.is_available() else "cpu"
            whisper_cache = os.path.join(os.path.expanduser("~"), ".cache", "whisper")
            small_cached = os.path.exists(os.path.join(whisper_cache, "small.pt")) and os.path.getsize(os.path.join(whisper_cache, "small.pt")) > 400 * 1024 * 1024
            tiny_cached = os.path.exists(os.path.join(whisper_cache, "tiny.pt")) and os.path.getsize(os.path.join(whisper_cache, "tiny.pt")) > 30 * 1024 * 1024

            requested_model = os.getenv("WHISPER_MODEL", "").strip().lower()
            if requested_model in ["small", "tiny", "base", "medium"]:
                preferred_models = [requested_model]
            elif device == "cpu":
                preferred_models = ["tiny", "base", "small"] if tiny_cached else ["tiny", "base"]
            elif small_cached:
                preferred_models = ["small", "tiny", "base"]
            elif tiny_cached:
                preferred_models = ["tiny", "small", "base"]
            else:
                preferred_models = ["tiny", "base", "small"]

            model = None
            model_name = preferred_models[0]

            for candidate_name in preferred_models:
                cache_key = f"{candidate_name}_{device}"
                if cache_key in _LOADED_WHISPER_CACHE:
                    model = _LOADED_WHISPER_CACHE[cache_key]
                    model_name = candidate_name
                    break
                try:
                    model = whisper.load_model(candidate_name, device=device)
                    _LOADED_WHISPER_CACHE[cache_key] = model
                    model_name = candidate_name
                    break
                except Exception:
                    continue

            if model is None:
                raise RuntimeError(
                    "Failed to load any local Whisper model (tried: small, tiny, base). "
                    "Ensure internet access to download model weights."
                )

            result = model.transcribe(
                temp_wav_path,
                word_timestamps=True,
                fp16=(device == "cuda"),
                condition_on_previous_text=False,
                temperature=0.0,
                best_of=1,
                beam_size=1
            )
            raw_segments = result.get("segments", [])
            full_text = result.get("text", "").strip()
            if not full_text and not raw_segments:
                raise RuntimeError("Local Whisper returned an empty transcript.")

            engine_name = f"Whisper-{model_name.capitalize()} ({device.upper()})"
            return _format_transcript_result(
                raw_segments,
                full_text,
                engine_name,
                is_fallback=False
            )
        finally:
            if os.path.exists(temp_wav_path):
                try:
                    os.remove(temp_wav_path)
                except OSError:
                    pass


class FramoraLoRAWhisperProvider(BaseTranscriptionProvider):
    """
    Inference adapter for FRAMORA's custom fine-tuned Whisper-Tiny LoRA model.
    Supports either:
    1. A remote HTTP inference endpoint (FRAMORA_ASR_ENDPOINT_URL) so Render Free stays lightweight.
    2. An optional local Hugging Face Transformers + PEFT checkpoint (FRAMORA_ASR_MODEL_PATH)
       in GPU/worker environments.
    Never claims availability unless explicitly enabled and backed by a real endpoint or checkpoint.
    """

    name = "framora_lora"

    def __init__(
        self,
        endpoint_url: Optional[str] = None,
        model_path: Optional[str] = None,
        model_version: Optional[str] = None,
        api_key: Optional[str] = None,
    ):
        self.enabled = os.getenv("FRAMORA_ASR_ENABLED", "false").strip().lower() in ("1", "true", "yes")
        self.endpoint_url = (endpoint_url if endpoint_url is not None else os.getenv("FRAMORA_ASR_ENDPOINT_URL", "")).strip()
        self.model_path = (model_path if model_path is not None else os.getenv("FRAMORA_ASR_MODEL_PATH", "")).strip()
        self.model_version = (model_version or os.getenv("FRAMORA_ASR_MODEL_VERSION", "whisper-tiny-lora-v1")).strip()
        self.api_key = (api_key if api_key is not None else os.getenv("FRAMORA_ASR_API_KEY", "")).strip()

    def is_available(self) -> bool:
        if not self.enabled:
            return False
        if self.endpoint_url:
            return True
        if self.model_path and os.path.exists(self.model_path):
            return (
                importlib.util.find_spec("transformers") is not None
                and importlib.util.find_spec("peft") is not None
                and importlib.util.find_spec("torch") is not None
            )
        return False

    def transcribe_video(self, file_path: str) -> Dict[str, Any]:
        if not self.is_available():
            raise TranscriptionUnavailableError(
                "FRAMORA Whisper-Tiny LoRA model is not yet configured or deployed."
            )

        lower_ext = os.path.splitext(file_path)[1].lower()
        created_temp = False
        if lower_ext in (".mp3", ".wav") and os.path.exists(file_path) and os.path.getsize(file_path) > 0:
            audio_path = file_path
            mime_type = "audio/mpeg" if lower_ext == ".mp3" else "audio/wav"
        else:
            with tempfile.NamedTemporaryFile(suffix=".mp3", delete=False) as tmp:
                audio_path = tmp.name
            mime_type = "audio/mpeg"
            created_temp = True
            if not extract_compressed_audio_ffmpeg(file_path, audio_path):
                try:
                    os.remove(audio_path)
                except OSError:
                    pass
                with tempfile.NamedTemporaryFile(suffix=".wav", delete=False) as tmp_wav:
                    audio_path = tmp_wav.name
                mime_type = "audio/wav"
                if not extract_audio_ffmpeg(file_path, audio_path) or os.path.getsize(audio_path) == 0:
                    raise RuntimeError(f"FFmpeg failed to extract audio from '{os.path.basename(file_path)}'.")

        try:
            audio_size = os.path.getsize(audio_path) if os.path.exists(audio_path) else 0
            if audio_size == 0:
                raise RuntimeError("Extracted audio file is empty (0 bytes).")
            if audio_size > FRAMORA_ASR_MAX_BYTES:
                raise RuntimeError(
                    f"Audio payload ({audio_size} bytes) exceeds FRAMORA ASR max limit ({FRAMORA_ASR_MAX_BYTES} bytes)."
                )

            if self.endpoint_url:
                import httpx

                if not _FRAMORA_ASR_SEMAPHORE.acquire(timeout=15):
                    raise RuntimeError("FRAMORA ASR client concurrency limit reached. Please retry shortly.")
                try:
                    headers: Dict[str, str] = {}
                    if self.api_key:
                        headers["Authorization"] = f"Bearer {self.api_key}"
                    with open(audio_path, "rb") as af:
                        files = {"file": (os.path.basename(audio_path), af, mime_type)}
                        data = {"model_version": self.model_version, "timestamps": "word"}
                        try:
                            with httpx.Client(timeout=120.0) as client:
                                resp = client.post(self.endpoint_url, headers=headers, data=data, files=files)
                        except httpx.TimeoutException as exc:
                            raise RuntimeError("FRAMORA ASR endpoint timed out.") from exc
                finally:
                    _FRAMORA_ASR_SEMAPHORE.release()

                if resp.status_code == 401:
                    raise TranscriptionUnavailableError("FRAMORA ASR endpoint authentication failed.")
                if resp.status_code == 413:
                    raise RuntimeError("Audio file rejected by FRAMORA ASR endpoint (payload too large).")
                if resp.status_code == 429:
                    raise RuntimeError("FRAMORA ASR endpoint rate limit reached. Please retry shortly.")
                if resp.status_code == 503:
                    raise TranscriptionUnavailableError("FRAMORA ASR worker is currently unavailable or loading model.")
                if resp.status_code >= 400:
                    raise RuntimeError(f"FRAMORA ASR endpoint error ({resp.status_code}): {resp.text[:300]}")

                payload = resp.json()
                reported_version = str(payload.get("model_version") or self.model_version)
                checkpoint_hash = payload.get("checkpoint_hash")
                if payload.get("is_silent"):
                    res = _format_transcript_result(
                        [],
                        "",
                        f"FRAMORA-Whisper-LoRA ({reported_version})",
                        is_fallback=False,
                    )
                    res["is_silent"] = True
                    res["model_version"] = reported_version
                    if checkpoint_hash:
                        res["checkpoint_hash"] = checkpoint_hash
                    return res

                raw_segments = payload.get("segments") or []
                full_text = (payload.get("text") or "").strip()
                if not full_text and not raw_segments:
                    raise RuntimeError("FRAMORA ASR returned an empty transcript.")
                res = _format_transcript_result(
                    raw_segments,
                    full_text,
                    f"FRAMORA-Whisper-LoRA ({reported_version})",
                    is_fallback=False,
                )
                res["model_version"] = reported_version
                if checkpoint_hash:
                    res["checkpoint_hash"] = checkpoint_hash
                res["timestamp_granularity"] = payload.get("timestamp_granularity", "word")
                return res

            # Optional local Transformers + PEFT LoRA inference (only when packages & checkpoint exist)
            import torch
            from peft import PeftModel
            from transformers import WhisperForConditionalGeneration, WhisperProcessor, pipeline as hf_pipeline

            base_model_id = os.getenv("FRAMORA_ASR_BASE_MODEL", "openai/whisper-tiny").strip()
            processor = WhisperProcessor.from_pretrained(self.model_path if os.path.exists(os.path.join(self.model_path, "preprocessor_config.json")) else base_model_id)
            base_model = WhisperForConditionalGeneration.from_pretrained(base_model_id)
            model = PeftModel.from_pretrained(base_model, self.model_path)
            device = 0 if torch.cuda.is_available() else -1
            asr_pipe = hf_pipeline(
                "automatic-speech-recognition",
                model=model,
                tokenizer=processor.tokenizer,
                feature_extractor=processor.feature_extractor,
                return_timestamps="word",
                device=device,
            )
            out = asr_pipe(audio_path)
            full_text = (out.get("text") or "").strip()
            chunks = out.get("chunks") or []
            words = [
                {
                    "word": str(c.get("text", "")).strip(),
                    "start": float((c.get("timestamp") or [0.0, 0.0])[0] or 0.0),
                    "end": float((c.get("timestamp") or [0.0, 0.0])[1] or 0.0),
                }
                for c in chunks
                if str(c.get("text", "")).strip()
            ]
            raw_segments = [{
                "id": 0,
                "start": words[0]["start"] if words else 0.0,
                "end": words[-1]["end"] if words else 0.0,
                "text": full_text,
                "words": words,
            }] if full_text else []
            if not full_text and not raw_segments:
                raise RuntimeError("FRAMORA local LoRA ASR returned an empty transcript.")
            return _format_transcript_result(
                raw_segments,
                full_text,
                f"FRAMORA-Whisper-LoRA ({self.model_version})",
                is_fallback=False,
            )
        finally:
            if created_temp and os.path.exists(audio_path):
                try:
                    os.remove(audio_path)
                except OSError:
                    pass


def get_transcription_provider(preferred: Optional[str] = None) -> BaseTranscriptionProvider:
    """Selects the active transcription provider based on TRANSCRIPTION_PROVIDER or auto-detection."""
    mode = (preferred or os.getenv("TRANSCRIPTION_PROVIDER", "auto")).strip().lower()
    providers: Dict[str, BaseTranscriptionProvider] = {
        "framora_lora": FramoraLoRAWhisperProvider(),
        "groq": GroqWhisperProvider(),
        "faster_whisper": FasterWhisperProvider(),
        "local_whisper": LocalWhisperProvider(),
    }

    if mode != "auto":
        provider = providers.get(mode)
        if not provider:
            raise TranscriptionUnavailableError(f"Unknown TRANSCRIPTION_PROVIDER '{mode}'.")
        if not provider.is_available():
            raise TranscriptionUnavailableError(
                f"Configured transcription provider '{mode}' is not available in this environment."
            )
        return provider

    for key in ("framora_lora", "groq", "faster_whisper", "local_whisper"):
        if providers[key].is_available():
            return providers[key]

    raise TranscriptionUnavailableError(
        "Media processed successfully. Transcription is awaiting FRAMORA's AI speech model."
    )


def load_colab_pipeline_transcript() -> Dict[str, Any]:
    """Loads the pre-aligned transcript dataset from the Colab pipeline for reference."""
    if os.path.exists(WORD_TIMESTAMPS_PATH):
        with open(WORD_TIMESTAMPS_PATH, "r", encoding="utf-8") as f:
            return json.load(f)

    return {
        "text": "Your whole life changes the minute you decide that there is nothing in your way.",
        "segments": [
            {
                "id": 0,
                "start": 0.0,
                "end": 4.5,
                "text": "Your whole life changes the minute you decide that there is nothing in your way.",
                "words": [
                    {"word": "Your", "start": 0.0, "end": 0.3},
                    {"word": "whole", "start": 0.3, "end": 0.7},
                    {"word": "life", "start": 0.7, "end": 1.1},
                    {"word": "changes", "start": 1.1, "end": 1.8},
                    {"word": "the", "start": 1.8, "end": 2.1},
                    {"word": "minute", "start": 2.1, "end": 2.6},
                    {"word": "you", "start": 2.6, "end": 2.9},
                    {"word": "decide", "start": 2.9, "end": 3.5},
                    {"word": "that", "start": 3.5, "end": 3.8},
                    {"word": "there", "start": 3.8, "end": 4.1},
                    {"word": "is", "start": 4.1, "end": 4.3},
                    {"word": "nothing", "start": 4.3, "end": 4.5}
                ]
            }
        ]
    }


def compute_waveform_from_words(
    words: List[Dict[str, Any]],
    duration: float,
    num_bars: int = 60
) -> List[int]:
    """Computes a 60-bar audio waveform based on speech activity over time."""
    if duration <= 0 or not words:
        return [20 + (i % 7) * 4 for i in range(num_bars)]

    bucket_size = duration / num_bars
    bars = [0.0] * num_bars

    for w in words:
        st = float(w.get("start", 0.0))
        en = float(w.get("end", st + 0.1))

        start_idx = min(num_bars - 1, max(0, int(st / bucket_size)))
        end_idx = min(num_bars - 1, max(0, int(en / bucket_size)))

        word_str = w.get("word", "")
        weight = 1.0 + min(len(word_str) * 0.1, 1.2)

        for idx in range(start_idx, end_idx + 1):
            bars[idx] += weight

    max_val = max(bars) if max(bars) > 0 else 1.0
    normalized = []
    for b in bars:
        ratio = b / max_val
        val = int(18 + ratio * 77)
        normalized.append(min(98, max(14, val)))

    return normalized


def transcribe_video(file_path: str, allow_reference_fallback: bool = False) -> Dict[str, Any]:
    """
    Main transcription entry point.
    Extracts audio via FFmpeg and executes real speech-to-text via the active provider.

    CRITICAL: Never substitutes old reference JSON files for real video uploads
    unless explicitly requested (allow_reference_fallback=True).
    """
    ensure_ffmpeg_on_path()

    if not os.path.exists(file_path):
        if allow_reference_fallback:
            data = load_colab_pipeline_transcript()
            return _format_transcript_result(
                data.get("segments", []),
                data.get("text", ""),
                "Colab-Reference-Fixture",
                is_fallback=True
            )
        raise FileNotFoundError(f"Input video file not found at: {file_path}")

    if not shutil.which("ffmpeg"):
        raise RuntimeError(
            "FFmpeg executable not found on system PATH. "
            "Please ensure FFmpeg is installed and added to PATH to extract audio for transcription."
        )

    try:
        provider = get_transcription_provider()
    except TranscriptionUnavailableError:
        if allow_reference_fallback:
            data = load_colab_pipeline_transcript()
            return _format_transcript_result(
                data.get("segments", []),
                data.get("text", ""),
                "Colab-Reference-Fixture (Provider Unavailable)",
                is_fallback=True
            )
        raise

    return provider.transcribe_video(file_path)


def _format_transcript_result(
    raw_segments: List[Dict[str, Any]],
    full_text: str,
    engine_name: str,
    is_fallback: bool
) -> Dict[str, Any]:
    """Helper to convert raw segments/words into FRAMORA caption models."""
    formatted_segments = []
    all_words: List[Dict[str, Any]] = []

    for seg in raw_segments:
        seg_id = f"cap-{seg.get('id', len(formatted_segments))}"
        seg_start = round(float(seg.get("start", 0.0)), 2)
        seg_end = round(float(seg.get("end", seg_start + 1.0)), 2)
        seg_text = seg.get("text", "").strip()

        words_list = []
        for w in seg.get("words", []):
            word_str = w.get("word", "").strip()
            if not word_str:
                continue
            w_start = round(float(w.get("start", seg_start)), 2)
            w_end = round(float(w.get("end", w_start + 0.2)), 2)

            emphasis = len(word_str) > 7 or word_str.isupper() or word_str.startswith(("!", "?", "$"))

            word_dict = {
                "word": word_str,
                "start": w_start,
                "end": w_end,
                "emphasis": emphasis
            }
            words_list.append(word_dict)
            all_words.append(word_dict)

        formatted_segments.append({
            "id": seg_id,
            "start": seg_start,
            "end": seg_end,
            "text": seg_text,
            "speaker": "Speaker 1",
            "words": words_list
        })

    total_duration = formatted_segments[-1]["end"] if formatted_segments else 20.0
    waveform = compute_waveform_from_words(all_words, total_duration)

    return {
        "engine": engine_name,
        "is_fallback": is_fallback,
        "full_text": full_text,
        "text": full_text,
        "segments": formatted_segments,
        "all_words": all_words,
        "waveform": waveform,
        "duration": total_duration
    }
