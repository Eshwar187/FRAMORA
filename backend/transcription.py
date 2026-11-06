"""
FRAMORA Whisper Transcription Service
Integrates Whisper speech recognition with word-level timestamps.
Provides seamless fallback to the Colab pipeline pre-aligned transcript data only when explicitly permitted.
"""

import os
import json
import shutil
import subprocess
import tempfile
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


def is_whisper_available() -> Tuple[bool, str]:
    """Check if OpenAI Whisper or faster-whisper package is installed."""
    try:
        import whisper
        return True, "whisper"
    except ImportError:
        pass
        
    try:
        import faster_whisper
        return True, "faster_whisper"
    except ImportError:
        pass
        
    return False, "none"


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
    Extracts audio via FFmpeg and executes real Whisper inference.
    
    CRITICAL: Never substitutes old reference JSON files for real video uploads
    unless explicitly requested (allow_reference_fallback=True).
    """
    ensure_ffmpeg_on_path()
    whisper_available, whisper_lib = is_whisper_available()
    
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

    if not whisper_available:
        if allow_reference_fallback:
            data = load_colab_pipeline_transcript()
            return _format_transcript_result(
                data.get("segments", []),
                data.get("text", ""),
                "Colab-Reference-Fixture (Whisper Uninstalled)",
                is_fallback=True
            )
        raise RuntimeError(
            "OpenAI Whisper is not installed on this system. "
            "Install it via: pip install openai-whisper"
        )

    # 1. Extract 16kHz PCM WAV audio
    with tempfile.NamedTemporaryFile(suffix=".wav", delete=False) as tmp_audio:
        temp_wav_path = tmp_audio.name

    try:
        extract_ok = extract_audio_ffmpeg(file_path, temp_wav_path)
        if not extract_ok or not os.path.exists(temp_wav_path) or os.path.getsize(temp_wav_path) == 0:
            raise RuntimeError(f"FFmpeg failed to extract audio from '{os.path.basename(file_path)}'.")

        # 2. Perform real Whisper inference
        import torch
        import whisper

        device = "cuda" if torch.cuda.is_available() else "cpu"
        
        # Check cached models on disk
        whisper_cache = os.path.join(os.path.expanduser("~"), ".cache", "whisper")
        small_cached = os.path.exists(os.path.join(whisper_cache, "small.pt")) and os.path.getsize(os.path.join(whisper_cache, "small.pt")) > 400 * 1024 * 1024
        tiny_cached = os.path.exists(os.path.join(whisper_cache, "tiny.pt")) and os.path.getsize(os.path.join(whisper_cache, "tiny.pt")) > 30 * 1024 * 1024

        requested_model = os.getenv("WHISPER_MODEL", "").strip().lower()
        if requested_model in ["small", "tiny", "base", "medium"]:
            preferred_models = [requested_model]
        elif device == "cpu":
            # On CPU, prioritize lightweight, cached models for real-time responsiveness
            if tiny_cached:
                preferred_models = ["tiny", "base", "small"]
            else:
                preferred_models = ["tiny", "base"]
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
                "Ensure internet access to download model weights or install via: pip install openai-whisper"
            )

        # Transcribe audio track with word-level timestamps (optimized for CPU/GPU velocity)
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


def _format_transcript_result(
    raw_segments: List[Dict[str, Any]],
    full_text: str,
    engine_name: str,
    is_fallback: bool
) -> Dict[str, Any]:
    """Helper to convert raw Whisper segments into FRAMORA caption models."""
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
