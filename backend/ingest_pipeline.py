"""
FRAMORA Ingestion Pipeline Persistence & Media Extraction Helpers.

Provides:
- PostgreSQL persistence for ingestion jobs (MediaProcessingJob, MediaAsset, MediaRepresentation).
- Real FFprobe metadata extraction (duration, resolution, fps, video/audio codecs, audio presence).
- Real FFmpeg 16kHz mono audio extraction and lightweight waveform envelope generation.
- Resumable source-media resolution from private cloud storage across server restarts.
- Production-safe playback URL generation (never hardcoding localhost).
"""

import hashlib
import json
import logging
import os
import shutil
import struct
import subprocess
import time
import wave
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

from fastapi import HTTPException, status

try:
    from config import settings
    from db.models import (
        MediaAsset,
        MediaProcessingJob,
        MediaRepresentation,
        Project,
        Sequence,
        utc_now,
    )
    from db.session import get_session, transactional_session
    from storage_provider import StorageManager
    from transcription import (
        ensure_ffmpeg_on_path,
        extract_audio_ffmpeg,
        extract_compressed_audio_ffmpeg,
    )
except ImportError:
    from .config import settings
    from .db.models import (
        MediaAsset,
        MediaProcessingJob,
        MediaRepresentation,
        Project,
        Sequence,
        utc_now,
    )
    from .db.session import get_session, transactional_session
    from .storage_provider import StorageManager
    from .transcription import (
        ensure_ffmpeg_on_path,
        extract_audio_ffmpeg,
        extract_compressed_audio_ffmpeg,
    )

logger = logging.getLogger("framora.ingest_pipeline")


def build_ingest_media_url(job_id: str, public_api_url: Optional[str] = None) -> str:
    """Returns a production-safe playback URL for an ingested media asset (never localhost)."""
    base = (public_api_url if public_api_url is not None else (settings.PUBLIC_API_URL or "")).strip().rstrip("/")
    if base:
        return f"{base}/api/ingest/media/{job_id}"
    return f"/api/ingest/media/{job_id}"


def _parse_frame_rate(rate_str: Optional[str]) -> Tuple[float, int, int]:
    """Parses FFprobe r_frame_rate/avg_frame_rate strings like '30000/1001' safely."""
    if not rate_str or rate_str in ("0/0", "N/A"):
        return 30.0, 30, 1
    if "/" in rate_str:
        parts = rate_str.split("/", 1)
        try:
            num = int(float(parts[0]))
            den = int(float(parts[1]))
            if den > 0 and num > 0:
                return round(num / den, 3), num, den
        except (ValueError, ZeroDivisionError):
            pass
    try:
        val = float(rate_str)
        if val > 0:
            return round(val, 3), int(round(val)), 1
    except ValueError:
        pass
    return 30.0, 30, 1


def probe_media_metadata(video_path: str) -> Dict[str, Any]:
    """
    Runs FFprobe on a media file and returns validated video/audio stream metadata.
    Raises ValueError on missing/malformed/unsupported media without video streams.
    """
    if not video_path or not os.path.exists(video_path):
        raise ValueError("Source media file does not exist on disk.")
    if os.path.getsize(video_path) == 0:
        raise ValueError("Source media file is empty (0 bytes).")

    ensure_ffmpeg_on_path()
    ffprobe_cmd = shutil.which("ffprobe")
    if not ffprobe_cmd:
        raise RuntimeError("ffprobe executable is not available in PATH.")

    cmd = [
        ffprobe_cmd,
        "-v", "error",
        "-print_format", "json",
        "-show_format",
        "-show_streams",
        video_path,
    ]
    try:
        proc = subprocess.run(cmd, stdout=subprocess.PIPE, stderr=subprocess.PIPE, timeout=30)
    except subprocess.TimeoutExpired as exc:
        raise ValueError(f"FFprobe timed out inspecting '{os.path.basename(video_path)}'.") from exc

    if proc.returncode != 0:
        err = (proc.stderr or b"").decode("utf-8", errors="ignore").strip()
        raise ValueError(f"Invalid or unsupported media file: {err or 'ffprobe failed'}")

    try:
        info = json.loads(proc.stdout.decode("utf-8"))
    except json.JSONDecodeError as exc:
        raise ValueError("FFprobe returned malformed JSON metadata.") from exc

    streams = info.get("streams") or []
    fmt = info.get("format") or {}

    video_stream = next((s for s in streams if s.get("codec_type") == "video"), None)
    audio_stream = next((s for s in streams if s.get("codec_type") == "audio"), None)

    if not video_stream:
        raise ValueError("Media file contains no valid video stream.")

    width = int(video_stream.get("width") or 0)
    height = int(video_stream.get("height") or 0)
    if width <= 0 or height <= 0:
        raise ValueError("Video stream has invalid dimensions.")

    fps_val, fps_num, fps_den = _parse_frame_rate(
        video_stream.get("avg_frame_rate") or video_stream.get("r_frame_rate")
    )

    duration = 0.0
    for cand in (fmt.get("duration"), video_stream.get("duration")):
        if cand is not None:
            try:
                parsed = float(cand)
                if parsed > 0:
                    duration = round(parsed, 3)
                    break
            except (TypeError, ValueError):
                pass

    has_audio = audio_stream is not None
    audio_sample_rate = None
    audio_channels = None
    audio_codec = None
    if audio_stream:
        audio_codec = audio_stream.get("codec_name")
        try:
            audio_sample_rate = int(audio_stream.get("sample_rate")) if audio_stream.get("sample_rate") else None
        except (TypeError, ValueError):
            audio_sample_rate = None
        try:
            audio_channels = int(audio_stream.get("channels")) if audio_stream.get("channels") else None
        except (TypeError, ValueError):
            audio_channels = None

    bit_rate = None
    try:
        bit_rate = int(fmt.get("bit_rate")) if fmt.get("bit_rate") else None
    except (TypeError, ValueError):
        bit_rate = None

    return {
        "duration": duration,
        "width": width,
        "height": height,
        "fps": fps_val,
        "fps_num": fps_num,
        "fps_den": fps_den,
        "video_codec": video_stream.get("codec_name") or "unknown",
        "has_audio": has_audio,
        "audio_codec": audio_codec,
        "audio_sample_rate": audio_sample_rate,
        "audio_channels": audio_channels,
        "format_name": fmt.get("format_name"),
        "bit_rate": bit_rate,
    }


def _compute_wav_waveform(wav_path: str, buckets: int = 40) -> List[int]:
    """Computes a bounded-memory normalized RMS waveform envelope (0-100 ints) from a 16-bit PCM WAV file."""
    try:
        with wave.open(wav_path, "rb") as wf:
            n_frames = wf.getnframes()
            if n_frames <= 0:
                return [0] * buckets
            frames_per_bucket = max(1, n_frames // buckets)
            peaks: List[int] = []
            for _ in range(buckets):
                raw = wf.readframes(frames_per_bucket)
                if not raw:
                    peaks.append(0)
                    continue
                sample_count = len(raw) // 2
                if sample_count == 0:
                    peaks.append(0)
                    continue
                # Step through samples sparsely for speed and O(1) memory
                step = max(1, sample_count // 128)
                max_amp = 0
                for idx in range(0, sample_count, step):
                    val = abs(struct.unpack_from("<h", raw, idx * 2)[0])
                    if val > max_amp:
                        max_amp = val
                peaks.append(int(round(min(100.0, (max_amp / 32768.0) * 100.0))))
            return peaks
    except Exception:
        return [25] * buckets


def extract_ingest_audio(
    video_path: str,
    output_dir: str,
    job_id: str,
    has_audio: bool,
) -> Dict[str, Any]:
    """
    Extracts compact 16kHz mono audio for transcription and waveform envelope.
    Handles silent/video-only inputs cleanly without failing.
    """
    if not has_audio:
        return {
            "has_audio": False,
            "audio_path": None,
            "audio_format": None,
            "audio_size_bytes": 0,
            "waveform": [0] * 40,
        }

    os.makedirs(output_dir, exist_ok=True)
    mp3_path = os.path.join(output_dir, f"audio_{job_id}.mp3")
    wav_path = os.path.join(output_dir, f"audio_{job_id}.wav")

    # Extract lightweight WAV first if needed for waveform, or MP3 directly for compact storage
    extracted_path: Optional[str] = None
    audio_format: Optional[str] = None

    if extract_compressed_audio_ffmpeg(video_path, mp3_path) and os.path.getsize(mp3_path) > 0:
        extracted_path = mp3_path
        audio_format = "mp3"
    elif extract_audio_ffmpeg(video_path, wav_path) and os.path.getsize(wav_path) > 0:
        extracted_path = wav_path
        audio_format = "wav"
    else:
        if os.path.exists(mp3_path):
            os.remove(mp3_path)
        if os.path.exists(wav_path):
            os.remove(wav_path)
        raise RuntimeError(f"FFmpeg failed to extract audio stream from '{os.path.basename(video_path)}'.")

    waveform: List[int]
    is_silent = False
    rms_level = 1.0
    if audio_format == "wav":
        waveform = _compute_wav_waveform(extracted_path)
        try:
            with wave.open(extracted_path, "rb") as wf:
                raw_frames = wf.readframes(min(wf.getnframes(), 16000 * 60))
                if raw_frames and wf.getsampwidth() == 2:
                    cnt = len(raw_frames) // 2
                    samples = struct.unpack(f"<{cnt}h", raw_frames[: cnt * 2])
                    rms_level = math.sqrt(sum((s / 32768.0) ** 2 for s in samples) / max(1, cnt))
                    is_silent = rms_level < 0.0012
        except Exception:
            pass
    else:
        # Generate lightweight waveform via short WAV probe or fallback
        probe_wav = os.path.join(output_dir, f"wave_{job_id}.wav")
        try:
            if extract_audio_ffmpeg(video_path, probe_wav) and os.path.getsize(probe_wav) > 0:
                waveform = _compute_wav_waveform(probe_wav)
                try:
                    with wave.open(probe_wav, "rb") as wf:
                        raw_frames = wf.readframes(min(wf.getnframes(), 16000 * 60))
                        if raw_frames and wf.getsampwidth() == 2:
                            cnt = len(raw_frames) // 2
                            samples = struct.unpack(f"<{cnt}h", raw_frames[: cnt * 2])
                            rms_level = math.sqrt(sum((s / 32768.0) ** 2 for s in samples) / max(1, cnt))
                            is_silent = rms_level < 0.0012
                except Exception:
                    pass
            else:
                waveform = [35] * 40
        finally:
            if os.path.exists(probe_wav):
                try:
                    os.remove(probe_wav)
                except OSError:
                    pass

    return {
        "has_audio": True,
        "audio_path": extracted_path,
        "audio_format": audio_format,
        "audio_size_bytes": os.path.getsize(extracted_path),
        "waveform": waveform,
        "is_silent": is_silent,
        "rms": round(rms_level, 6),
    }


def compute_file_sha256(file_path: str) -> str:
    """Computes SHA-256 checksum in 1 MB streaming chunks."""
    h = hashlib.sha256()
    with open(file_path, "rb") as f:
        while True:
            chunk = f.read(1024 * 1024)
            if not chunk:
                break
            h.update(chunk)
    return h.hexdigest()


def resolve_ingest_project(session, user_id: str, requested_project_id: Optional[str] = None) -> str:
    """Resolves an owned project_id for an ingest upload, creating a default project if none exists."""
    if requested_project_id:
        proj = session.get(Project, requested_project_id)
        if not proj or proj.deleted_at is not None:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Project not found.")
        if proj.user_id and proj.user_id != str(user_id):
            raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Access denied for this project.")
        return proj.id

    existing = (
        session.query(Project)
        .filter(Project.user_id == str(user_id), Project.deleted_at.is_(None))
        .order_by(Project.created_at.desc())
        .first()
    )
    if existing:
        return existing.id

    proj = Project(
        user_id=str(user_id),
        title="Studio Workspace",
    )
    session.add(proj)
    session.flush()
    return proj.id


def create_persistent_ingest_job(
    job_id: str,
    user_id: str,
    file_name: str,
    file_size_bytes: int,
    file_sha256: str,
    storage_key: str,
    logs: List[Dict[str, Any]],
    project_id: Optional[str] = None,
) -> str:
    """Persists MediaAsset, original MediaRepresentation, and MediaProcessingJob in PostgreSQL."""
    with transactional_session() as s:
        resolved_project_id = resolve_ingest_project(s, user_id, project_id)
        asset = MediaAsset(
            id=job_id,
            project_id=resolved_project_id,
            user_id=str(user_id),
            original_filename=file_name,
            content_sha256=file_sha256,
            file_size_bytes=file_size_bytes,
            duration_seconds=0.0,
            indexing_status="processing",
        )
        s.add(asset)
        s.flush()

        rep = MediaRepresentation(
            asset_id=job_id,
            representation_type="original",
            storage_uri=storage_key,
            file_size_bytes=file_size_bytes,
            checksum_sha256=file_sha256,
            is_ready=True,
        )
        s.add(rep)

        result_payload = {
            "file_name": file_name,
            "file_size_bytes": file_size_bytes,
            "storage_key": storage_key,
            "stage_index": 1,
            "completed_stages": ["uploading"],
            "artifacts": {"original": storage_key},
            "extracted_metadata": None,
            "audio_storage_key": None,
            "ass_storage_key": None,
            "waveform": None,
            "transcript": None,
            "candidates": None,
            "clip_result": None,
        }

        db_job = MediaProcessingJob(
            id=job_id,
            project_id=resolved_project_id,
            user_id=str(user_id),
            asset_id=job_id,
            job_type="ingest_pipeline",
            status="processing",
            progress_percent=16,
            current_stage="uploading",
            logs_json=logs,
            result_json=result_payload,
        )
        s.add(db_job)
        return resolved_project_id


def sync_ingest_job_to_db(job_id: str, job: Dict[str, Any]) -> None:
    """Persists stage transitions, logs, errors, artifacts, and clip results to PostgreSQL."""
    try:
        with transactional_session() as s:
            db_job = s.get(MediaProcessingJob, job_id)
            if not db_job:
                return

            db_job.status = job.get("status", db_job.status)
            db_job.current_stage = job.get("current_stage", db_job.current_stage)
            db_job.progress_percent = int(job.get("progress_percent", db_job.progress_percent or 0))
            db_job.error_message = job.get("error")
            db_job.retry_count = int(job.get("retry_count", db_job.retry_count or 0))
            db_job.logs_json = list(job.get("logs") or [])
            if db_job.status in ("ready", "completed") and db_job.completed_at is None:
                db_job.completed_at = utc_now()

            clip_res = job.get("result")
            if clip_res is not None and hasattr(clip_res, "model_dump"):
                clip_dict = clip_res.model_dump()
            elif isinstance(clip_res, dict):
                clip_dict = clip_res
            else:
                clip_dict = None

            candidates_raw = job.get("candidates")
            candidates_serialized = None
            if isinstance(candidates_raw, list):
                candidates_serialized = [
                    c.model_dump() if hasattr(c, "model_dump") else c for c in candidates_raw
                ]

            prev_json = dict(db_job.result_json or {})
            prev_json.update({
                "file_name": job.get("file_name", prev_json.get("file_name")),
                "file_size_bytes": job.get("file_size_bytes", prev_json.get("file_size_bytes", 0)),
                "storage_key": job.get("storage_key", prev_json.get("storage_key")),
                "stage_index": job.get("stage_index", prev_json.get("stage_index", 1)),
                "completed_stages": list(job.get("completed_stages") or prev_json.get("completed_stages") or []),
                "artifacts": dict(job.get("artifacts") or prev_json.get("artifacts") or {}),
                "extracted_metadata": job.get("extracted_metadata", prev_json.get("extracted_metadata")),
                "audio_storage_key": job.get("audio_storage_key", prev_json.get("audio_storage_key")),
                "ass_storage_key": job.get("ass_storage_key", prev_json.get("ass_storage_key")),
                "waveform": job.get("waveform", prev_json.get("waveform")),
                "transcript": job.get("transcript", prev_json.get("transcript")),
                "candidates": candidates_serialized if candidates_serialized is not None else prev_json.get("candidates"),
                "clip_result": clip_dict if clip_dict is not None else prev_json.get("clip_result"),
            })
            db_job.result_json = prev_json

            # Sync MediaAsset extracted metadata if available
            asset = s.get(MediaAsset, db_job.asset_id)
            meta = job.get("extracted_metadata")
            if asset and isinstance(meta, dict):
                asset.duration_seconds = float(meta.get("duration") or asset.duration_seconds or 0.0)
                asset.width = int(meta.get("width") or asset.width or 1920)
                asset.height = int(meta.get("height") or asset.height or 1080)
                asset.fps_num = int(meta.get("fps_num") or asset.fps_num or 30)
                asset.fps_den = int(meta.get("fps_den") or asset.fps_den or 1)
                asset.audio_sample_rate = meta.get("audio_sample_rate")
                asset.audio_channels = meta.get("audio_channels")
                if db_job.status in ("ready", "completed"):
                    asset.indexing_status = "ready"
                elif db_job.status == "failed":
                    asset.indexing_status = "failed"
    except Exception as exc:
        logger.warning(f"MediaProcessingJob DB sync skipped for {job_id}: {exc}")


def upsert_media_representation(
    asset_id: str,
    representation_type: str,
    storage_uri: str,
    file_size_bytes: int,
    checksum_sha256: str = "",
    codec: str = "unknown",
) -> None:
    """Persists a derived representation (e.g., extracted audio or preview ASS) in PostgreSQL."""
    try:
        with transactional_session() as s:
            existing = (
                s.query(MediaRepresentation)
                .filter(
                    MediaRepresentation.asset_id == asset_id,
                    MediaRepresentation.representation_type == representation_type,
                )
                .first()
            )
            if existing:
                existing.storage_uri = storage_uri
                existing.file_size_bytes = file_size_bytes
                existing.checksum_sha256 = checksum_sha256 or existing.checksum_sha256
                existing.codec = codec
                existing.is_ready = True
            else:
                s.add(
                    MediaRepresentation(
                        asset_id=asset_id,
                        representation_type=representation_type,
                        storage_uri=storage_uri,
                        file_size_bytes=file_size_bytes,
                        checksum_sha256=checksum_sha256 or ("0" * 64),
                        codec=codec,
                        is_ready=True,
                    )
                )
    except Exception as exc:
        logger.warning(f"MediaRepresentation upsert skipped ({asset_id}, {representation_type}): {exc}")


def hydrate_ingest_job_from_db(db_job: MediaProcessingJob) -> Dict[str, Any]:
    """Reconstructs an in-memory-compatible ingest job dictionary from PostgreSQL."""
    rj = dict(db_job.result_json or {})
    return {
        "job_id": db_job.id,
        "project_id": db_job.project_id,
        "user_id": db_job.user_id,
        "asset_id": db_job.asset_id,
        "storage_key": rj.get("storage_key"),
        "file_name": rj.get("file_name") or db_job.asset_id,
        "file_path": None,
        "file_size_bytes": int(rj.get("file_size_bytes") or 0),
        "status": db_job.status,
        "current_stage": db_job.current_stage,
        "stage_index": int(rj.get("stage_index") or 1),
        "progress_percent": int(db_job.progress_percent or 0),
        "error": db_job.error_message,
        "retry_count": int(db_job.retry_count or 0),
        "max_retries": int(db_job.max_retries or 3),
        "created_at": db_job.created_at.timestamp() if db_job.created_at else time.time(),
        "logs": list(db_job.logs_json or []),
        "completed_stages": list(rj.get("completed_stages") or []),
        "artifacts": dict(rj.get("artifacts") or {}),
        "extracted_metadata": rj.get("extracted_metadata"),
        "audio_storage_key": rj.get("audio_storage_key"),
        "ass_storage_key": rj.get("ass_storage_key"),
        "waveform": rj.get("waveform"),
        "transcript": rj.get("transcript"),
        "candidates": rj.get("candidates"),
        "result": rj.get("clip_result"),
    }


def get_persisted_storage_key(job_id: str) -> Optional[str]:
    """Looks up the persisted original storage_key for a job_id in PostgreSQL."""
    session = get_session()
    try:
        db_job = session.get(MediaProcessingJob, job_id)
        if db_job and isinstance(db_job.result_json, dict) and db_job.result_json.get("storage_key"):
            return db_job.result_json["storage_key"]
        rep = (
            session.query(MediaRepresentation)
            .filter(
                MediaRepresentation.asset_id == job_id,
                MediaRepresentation.representation_type == "original",
            )
            .first()
        )
        if rep and rep.storage_uri:
            return rep.storage_uri
        return None
    finally:
        session.close()


def get_persisted_audio_storage_key(job_id: str) -> Optional[str]:
    """Looks up the persisted extracted audio storage_key for a job_id in PostgreSQL."""
    session = get_session()
    try:
        db_job = session.get(MediaProcessingJob, job_id)
        if db_job and isinstance(db_job.result_json, dict) and db_job.result_json.get("audio_storage_key"):
            return db_job.result_json["audio_storage_key"]
        rep = (
            session.query(MediaRepresentation)
            .filter(
                MediaRepresentation.asset_id == job_id,
                MediaRepresentation.representation_type.in_(["audio_mp3", "audio_wav"]),
            )
            .first()
        )
        if rep and rep.storage_uri:
            return rep.storage_uri
        return None
    finally:
        session.close()


def resolve_ingest_audio_path(job_id: str, job: Dict[str, Any], temp_dir: str) -> Optional[Tuple[str, bool]]:
    """
    Resolves a local path to the persisted extracted audio artifact (for resuming transcription
    without re-downloading the full source video or repeating Stage 2 extraction).
    """
    audio_key = job.get("audio_storage_key") or get_persisted_audio_storage_key(job_id)
    if not audio_key:
        return None

    os.makedirs(temp_dir, exist_ok=True)
    ext = os.path.splitext(audio_key)[1] or ".mp3"
    dest_path = os.path.join(temp_dir, f"restore_audio_{job_id}{ext}")
    StorageManager.get_provider().download_to_file(audio_key, dest_path)
    if os.path.exists(dest_path) and os.path.getsize(dest_path) > 0:
        return dest_path, True
    return None


def resolve_ingest_source_path(job_id: str, job: Dict[str, Any], temp_dir: str) -> Tuple[str, bool]:
    """
    Returns a local filesystem path to the source video for processing.
    If the local file is absent (e.g. after server restart), streams it from persistent cloud storage.
    Returns (path, is_temp_download).
    """
    local_path = job.get("file_path")
    if local_path and os.path.exists(local_path) and os.path.getsize(local_path) > 0:
        return local_path, False

    storage_key = job.get("storage_key") or get_persisted_storage_key(job_id)
    if not storage_key:
        raise FileNotFoundError("Original source media is unavailable on disk and has no persisted storage key.")

    os.makedirs(temp_dir, exist_ok=True)
    safe_name = os.path.basename(job.get("file_name") or f"source_{job_id[:8]}.mp4")
    dest_path = os.path.join(temp_dir, f"restore_{job_id}_{safe_name}")
    StorageManager.get_provider().download_to_file(storage_key, dest_path)
    if not os.path.exists(dest_path) or os.path.getsize(dest_path) == 0:
        raise FileNotFoundError("Restored source media file is empty.")
    return dest_path, True
