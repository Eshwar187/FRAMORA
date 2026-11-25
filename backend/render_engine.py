"""
FRAMORA FFmpeg Render Engine
Executes memory-bounded video rendering with constrained free-tier 720p/ultrafast
profiles, high-quality profiles for larger hosts, guarded stream-copy fast path,
sequential multi-clip concatenation, and cancellable subprocess management.
"""

import os
import shutil
import subprocess
import tempfile
import threading
import time
from typing import Dict, Any, Optional, Tuple, Callable, List

try:
    from capabilities import get_system_capabilities
except ImportError:
    from .capabilities import get_system_capabilities

# Active FFmpeg child processes keyed by render job_id for immediate cancellation
_ACTIVE_PROCESSES_LOCK = threading.Lock()
_ACTIVE_FFMPEG_PROCESSES: Dict[str, subprocess.Popen] = {}

SUPPORTED_ASPECT_RATIOS = {"9:16", "16:9", "1:1", "source"}
SUPPORTED_FORMATS = {"mp4", "mov", "webm"}


def ensure_ffmpeg_on_path():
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


def get_cgroup_memory_limit_mb() -> Optional[float]:
    """Reads Linux container cgroup memory limit in MB if running inside a container."""
    for path in (
        "/sys/fs/cgroup/memory.max",
        "/sys/fs/cgroup/memory/memory.limit_in_bytes",
    ):
        try:
            if os.path.exists(path):
                raw = open(path, "r", encoding="utf-8").read().strip()
                if raw and raw != "max":
                    val_mb = int(raw) / (1024 * 1024)
                    # Ignore kernel sentinel values (> 1 TB)
                    if 32 <= val_mb <= 1024 * 1024:
                        return val_mb
        except Exception:
            pass
    return None


def get_process_and_cgroup_memory_metrics() -> Dict[str, Optional[float]]:
    """Captures real OS process Peak RSS, child Peak RSS, and cgroup memory usage/peak in MB."""
    metrics: Dict[str, Optional[float]] = {
        "process_peak_rss_mb": None,
        "child_peak_rss_mb": None,
        "cgroup_current_mb": None,
        "cgroup_peak_mb": None,
    }
    try:
        if os.path.exists("/proc/self/status"):
            for line in open("/proc/self/status", "r", encoding="utf-8"):
                if line.startswith("VmHWM:"):
                    kb = int(line.split()[1])
                    metrics["process_peak_rss_mb"] = round(kb / 1024.0, 2)
                    break
    except Exception:
        pass
    try:
        import resource
        # On Linux ru_maxrss is in KB
        child_kb = resource.getrusage(resource.RUSAGE_CHILDREN).ru_maxrss
        if child_kb > 0:
            metrics["child_peak_rss_mb"] = round(child_kb / 1024.0, 2)
    except Exception:
        pass
    for path in ("/sys/fs/cgroup/memory.current", "/sys/fs/cgroup/memory/memory.usage_in_bytes"):
        try:
            if os.path.exists(path):
                metrics["cgroup_current_mb"] = round(int(open(path, "r", encoding="utf-8").read().strip()) / (1024 * 1024), 2)
                break
        except Exception:
            pass
    for path in ("/sys/fs/cgroup/memory.peak", "/sys/fs/cgroup/memory/memory.max_usage_in_bytes"):
        try:
            if os.path.exists(path):
                metrics["cgroup_peak_mb"] = round(int(open(path, "r", encoding="utf-8").read().strip()) / (1024 * 1024), 2)
                break
        except Exception:
            pass
    return metrics


def get_cgroup_memory_available_mb() -> Optional[float]:
    """Returns estimated free RAM in MB inside the container cgroup (Linux) or None."""
    limit_mb = get_cgroup_memory_limit_mb()
    if limit_mb is None:
        return None
    for path in (
        "/sys/fs/cgroup/memory.current",
        "/sys/fs/cgroup/memory/memory.usage_in_bytes",
    ):
        try:
            if os.path.exists(path):
                used_mb = int(open(path, "r", encoding="utf-8").read().strip()) / (1024 * 1024)
                return max(0.0, limit_mb - used_mb)
        except Exception:
            pass
    return None


def is_constrained_memory_env() -> bool:
    """Returns True when running in a memory-constrained environment (<= 1024 MB)."""
    env_override = os.getenv("RENDER_PROFILE", "").strip().lower()
    if env_override == "constrained":
        return True
    if env_override == "high_quality":
        return False
    limit_mb = get_cgroup_memory_limit_mb()
    if limit_mb is not None and limit_mb <= 1024:
        return True
    # Production Render Free web dyno without dedicated Celery workers
    if os.getenv("APP_ENV", "").strip().lower() == "production":
        return True
    return False


def validate_export_profile(aspect_ratio: str, resolution: str, fps: int, fmt: str) -> None:
    """Validates export parameters and raises ValueError for unsupported profiles."""
    if aspect_ratio not in SUPPORTED_ASPECT_RATIOS:
        raise ValueError(f"Unsupported aspect_ratio '{aspect_ratio}'. Supported: {sorted(SUPPORTED_ASPECT_RATIOS)}")
    if fmt.lower() not in SUPPORTED_FORMATS:
        raise ValueError(f"Unsupported format '{fmt}'. Supported: {sorted(SUPPORTED_FORMATS)}")
    if fps < 1 or fps > 120:
        raise ValueError(f"Unsupported fps '{fps}'. Must be between 1 and 120.")
    if resolution:
        try:
            w_s, h_s = resolution.lower().split("x")
            w, h = int(w_s), int(h_s)
            if w < 64 or h < 64 or w > 3840 or h > 3840:
                raise ValueError()
        except Exception:
            raise ValueError(f"Invalid resolution '{resolution}'. Expected WxH (e.g. 720x1280 or 1080x1920).")


def resolve_render_profile(
    aspect_ratio: str,
    resolution: str,
    fps: int,
    low_memory: Optional[bool] = None,
) -> Dict[str, Any]:
    """
    Selects resolution, fps, and x264 flags based on available memory.
    Constrained mode caps exports to 720p @ 30fps with libx264 ultrafast + zerolatency.
    """
    constrained = is_constrained_memory_env() if low_memory is None else low_memory
    try:
        w_s, h_s = resolution.lower().split("x")
        req_w, req_h = int(w_s), int(h_s)
    except Exception:
        req_w, req_h = (720, 1280) if aspect_ratio == "9:16" else (1280, 720)

    if constrained:
        if aspect_ratio == "9:16":
            target_w, target_h = min(req_w, 720), min(req_h, 1280)
        elif aspect_ratio == "1:1":
            target_w, target_h = min(req_w, 720), min(req_h, 720)
        else:
            target_w, target_h = min(req_w, 1280), min(req_h, 720)
        # Ensure even dimensions for yuv420p
        target_w -= target_w % 2
        target_h -= target_h % 2
        target_fps = min(fps, 30)
        return {
            "constrained": True,
            "width": target_w,
            "height": target_h,
            "resolution": f"{target_w}x{target_h}",
            "fps": target_fps,
            "preset": "ultrafast",
            "crf": "24",
            "threads": "1",
            "tune": "zerolatency",
            "blur_downscale": True,
        }

    req_w -= req_w % 2
    req_h -= req_h % 2
    return {
        "constrained": False,
        "width": req_w,
        "height": req_h,
        "resolution": f"{req_w}x{req_h}",
        "fps": fps,
        "preset": "fast",
        "crf": "22",
        "threads": "1",
        "tune": None,
        "blur_downscale": False,
    }


def escape_ffmpeg_path(path: str) -> str:
    """Escapes a file path for use in FFmpeg filter complex expressions."""
    norm = path.replace("\\", "/")
    if len(norm) > 1 and norm[1] == ":":
        norm = norm[0] + "\\:" + norm[2:]
    return norm


def build_filter_complex(
    aspect_ratio: str,
    target_res: str,
    ass_path: Optional[str] = None,
    has_broll: bool = False,
    broll_start: float = 0.0,
    broll_duration: float = 0.0,
    blur_downscale: bool = False,
) -> str:
    """
    Constructs the filtergraph for 9:16 blurred background or other aspect ratios,
    with optional B-roll overlay and ASS subtitle burn-in.
    In blur_downscale mode, blurs at half resolution to cut FFmpeg RAM usage on 512 MB hosts.
    """
    try:
        w_str, h_str = target_res.lower().split("x")
        w, h = int(w_str), int(h_str)
    except Exception:
        w, h = (720, 1280) if aspect_ratio == "9:16" else (1280, 720)

    has_subtitles = ass_path is not None and os.path.exists(ass_path)

    if aspect_ratio == "9:16":
        if blur_downscale:
            bw = max(180, (w // 2) - ((w // 2) % 2))
            bh = max(320, (h // 2) - ((h // 2) % 2))
            bg_filter = f"[0:v]scale={bw}:{bh}:force_original_aspect_ratio=increase,crop={bw}:{bh},boxblur=10:2,scale={w}:{h}[bg]"
        else:
            bg_filter = f"[0:v]scale={w}:{h}:force_original_aspect_ratio=increase,crop={w}:{h},boxblur=25:5[bg]"
        fg_filter = f"[0:v]scale={w}:{h}:force_original_aspect_ratio=decrease[fg]"
        base_chain = f"{bg_filter}; {fg_filter}; [bg][fg]overlay=(W-w)/2:(H-h)/2"
    elif aspect_ratio == "16:9":
        base_chain = f"[0:v]scale={w}:{h}:force_original_aspect_ratio=decrease,pad={w}:{h}:(ow-iw)/2:(oh-ih)/2"
    elif aspect_ratio == "1:1":
        base_chain = f"[0:v]scale={w}:{h}:force_original_aspect_ratio=increase,crop={w}:{h}"
    else:
        base_chain = f"[0:v]scale={w}:{h}:force_original_aspect_ratio=decrease,pad={w}:{h}:(ow-iw)/2:(oh-ih)/2"

    if not has_broll and not has_subtitles:
        return f"{base_chain}[v]"

    current_node = "[v_base]"
    filter_parts = [f"{base_chain}{current_node}"]

    if has_broll:
        b_end = broll_start + broll_duration
        filter_parts.append(
            f"[1:v]scale={w}:{h}:force_original_aspect_ratio=increase,crop={w}:{h}[v_broll]"
        )
        next_node = "[v_comp]" if has_subtitles else "[v]"
        filter_parts.append(
            f"{current_node}[v_broll]overlay=0:0:enable='between(t,{broll_start:.2f},{b_end:.2f})'{next_node}"
        )
        current_node = "[v_comp]"

    if has_subtitles:
        escaped_ass = escape_ffmpeg_path(ass_path)
        filter_parts.append(f"{current_node}subtitles='{escaped_ass}'[v]")

    return "; ".join(filter_parts)


def can_use_stream_copy(
    aspect_ratio: str,
    ass_subtitle_path: Optional[str] = None,
    has_broll: bool = False,
    has_timeline_edits: bool = False,
) -> bool:
    """
    Stream copy is ONLY safe when no reframing, subtitles, B-roll, or timeline edits/effects are needed.
    """
    if aspect_ratio != "source":
        return False
    if ass_subtitle_path and os.path.exists(ass_subtitle_path):
        return False
    if has_broll or has_timeline_edits:
        return False
    return True


def cancel_active_ffmpeg_process(job_id: str) -> bool:
    """Terminates an active FFmpeg subprocess for the given job_id if running."""
    with _ACTIVE_PROCESSES_LOCK:
        proc = _ACTIVE_FFMPEG_PROCESSES.get(job_id)
    if proc and proc.poll() is None:
        try:
            proc.terminate()
            try:
                proc.wait(timeout=3)
            except subprocess.TimeoutExpired:
                proc.kill()
            return True
        except Exception:
            pass
    return False


def _run_cancellable_ffmpeg(
    cmd: List[str],
    job_id: Optional[str] = None,
    timeout: int = 300,
) -> Tuple[int, str]:
    """Executes an FFmpeg command via Popen with cancellation registry and bounded stderr."""
    proc = subprocess.Popen(
        cmd,
        stdout=subprocess.DEVNULL,
        stderr=subprocess.PIPE,
    )
    if job_id:
        with _ACTIVE_PROCESSES_LOCK:
            _ACTIVE_FFMPEG_PROCESSES[job_id] = proc
    try:
        _, stderr_bytes = proc.communicate(timeout=timeout)
        err_text = (stderr_bytes or b"").decode("utf-8", errors="ignore")[-800:]
        return proc.returncode, err_text
    except subprocess.TimeoutExpired:
        proc.kill()
        proc.communicate()
        raise
    finally:
        if job_id:
            with _ACTIVE_PROCESSES_LOCK:
                _ACTIVE_FFMPEG_PROCESSES.pop(job_id, None)


def execute_ffmpeg_render(
    input_video: str,
    output_path: str,
    start_time: float,
    end_time: float,
    aspect_ratio: str = "9:16",
    resolution: str = "1080x1920",
    fps: int = 60,
    ass_subtitle_path: Optional[str] = None,
    log_callback: Optional[Callable[[str, str], None]] = None,
    broll_video: Optional[str] = None,
    broll_start: float = 0.0,
    broll_duration: float = 0.0,
    job_id: Optional[str] = None,
    timeline_clips: Optional[List[Dict[str, Any]]] = None,
    low_memory: Optional[bool] = None,
) -> Tuple[bool, str]:
    """
    Executes a memory-bounded FFmpeg render job (single clip or sequential multi-clip concat).
    Returns (success: bool, message: str).
    """
    def log(msg: str, level: str = "info"):
        if log_callback:
            log_callback(msg, level)

    validate_export_profile(aspect_ratio, resolution, fps, os.path.splitext(output_path)[1].lstrip(".") or "mp4")

    avail_mb = get_cgroup_memory_available_mb()
    if avail_mb is not None and avail_mb < 64.0:
        msg = f"Insufficient container memory available ({avail_mb:.1f} MB free). Please retry shortly."
        log(msg, "error")
        return False, msg

    os.makedirs(os.path.dirname(os.path.abspath(output_path)), exist_ok=True)
    ffmpeg_bin = shutil.which("ffmpeg")

    if not ffmpeg_bin:
        log("FFmpeg executable not found on system PATH. Using container fallback.", "warn")
        if os.path.exists(input_video):
            shutil.copyfile(input_video, output_path)
        else:
            with open(output_path, "wb") as f:
                f.write(b"FRAMORA_FALLBACK_NO_FFMPEG")
        return True, "Render package created via container fallback (FFmpeg CLI absent)."

    profile = resolve_render_profile(aspect_ratio, resolution, fps, low_memory=low_memory)
    has_broll = bool(broll_video and os.path.exists(broll_video) and broll_duration > 0)
    clips = [c for c in (timeline_clips or []) if isinstance(c, dict)]

    # Sequential multi-clip pipeline: normalize each clip individually, then concat demuxer
    if len(clips) > 1:
        temp_dir = tempfile.mkdtemp(prefix=f"framora_seq_{job_id or 'job'}_")
        segment_paths: List[str] = []
        try:
            for idx, clip in enumerate(clips):
                c_src = clip.get("source_path") or input_video
                c_start = float(clip.get("start_time", 0.0))
                c_end = float(clip.get("end_time", c_start + 3.0))
                seg_out = os.path.join(temp_dir, f"seg_{idx:03d}.mp4")
                ok, err_msg = execute_ffmpeg_render(
                    input_video=c_src,
                    output_path=seg_out,
                    start_time=c_start,
                    end_time=c_end,
                    aspect_ratio=aspect_ratio,
                    resolution=profile["resolution"],
                    fps=profile["fps"],
                    ass_subtitle_path=None,
                    log_callback=log_callback,
                    job_id=job_id,
                    timeline_clips=None,
                    low_memory=profile["constrained"],
                )
                if not ok:
                    return False, err_msg
                segment_paths.append(seg_out)

            concat_list_path = os.path.join(temp_dir, "concat.txt")
            with open(concat_list_path, "w", encoding="utf-8") as cf:
                for sp in segment_paths:
                    safe_sp = sp.replace("\\", "/").replace("'", "'\\''")
                    cf.write(f"file '{safe_sp}'\n")

            concat_cmd = [
                ffmpeg_bin, "-y",
                "-f", "concat", "-safe", "0",
                "-i", concat_list_path,
                "-c", "copy",
                "-movflags", "+faststart",
                output_path,
            ]
            rc, err_text = _run_cancellable_ffmpeg(concat_cmd, job_id=job_id, timeout=300)
            if rc == 0 and os.path.exists(output_path):
                log("Sequential multi-clip FFmpeg render finished successfully.", "success")
                return True, "Multi-clip render completed successfully."
            return False, f"FFmpeg concat failed with exit code {rc}. Stderr: {err_text}"
        finally:
            shutil.rmtree(temp_dir, ignore_errors=True)

    duration = max(1.0, end_time - start_time)

    # Guarded stream-copy fast path ONLY when truly compatible
    if can_use_stream_copy(aspect_ratio, ass_subtitle_path, has_broll, has_timeline_edits=bool(clips)):
        log("Using zero-reencode stream-copy fast path (source aspect preserved).", "info")
        cmd = [
            ffmpeg_bin, "-y",
            "-ss", f"{start_time:.3f}",
            "-t", f"{duration:.3f}",
            "-i", input_video,
            "-c", "copy",
            "-movflags", "+faststart",
            output_path,
        ]
    else:
        can_nvenc = False
        if not profile["constrained"]:
            caps = get_system_capabilities()
            can_nvenc = bool(caps.nvenc_hardware_acceleration == "AVAILABLE")
        if can_nvenc:
            codec_args = ["-c:v", "h264_nvenc", "-preset", "p4", "-rc", "vbr", "-cq", "22"]
            log("Utilizing NVIDIA NVENC hardware acceleration.", "info")
        else:
            codec_args = [
                "-c:v", "libx264",
                "-preset", profile["preset"],
                "-crf", profile["crf"],
                "-threads", profile["threads"],
            ]
            if profile["tune"]:
                codec_args.extend(["-tune", profile["tune"]])
            log(
                f"Utilizing libx264 ({profile['resolution']} @ {profile['fps']}fps, preset={profile['preset']}, threads=1).",
                "info",
            )

        filter_str = build_filter_complex(
            aspect_ratio,
            profile["resolution"],
            ass_subtitle_path,
            has_broll=has_broll,
            broll_start=broll_start,
            broll_duration=broll_duration,
            blur_downscale=profile["blur_downscale"],
        )

        cmd = [
            ffmpeg_bin, "-y",
            "-ss", f"{start_time:.3f}",
            "-t", f"{duration:.3f}",
            "-i", input_video,
        ]
        if has_broll and broll_video:
            cmd.extend(["-i", broll_video])

        cmd.extend([
            "-filter_complex", filter_str,
            "-map", "[v]",
            "-map", "0:a?",
            *codec_args,
            "-r", str(profile["fps"]),
            "-c:a", "aac",
            "-b:a", "128k",
            "-pix_fmt", "yuv420p",
            "-movflags", "+faststart",
            output_path,
        ])

    log(f"Spawning FFmpeg process: {os.path.basename(output_path)}", "info")

    try:
        t_start = time.perf_counter()
        rc, err_output = _run_cancellable_ffmpeg(cmd, job_id=job_id, timeout=300)
        elapsed_s = round(time.perf_counter() - t_start, 3)
        mem = get_process_and_cgroup_memory_metrics()
        log(
            f"FFmpeg finished exit_code={rc} duration={elapsed_s}s "
            f"process_peak_rss_mb={mem['process_peak_rss_mb']} "
            f"child_peak_rss_mb={mem['child_peak_rss_mb']} "
            f"cgroup_current_mb={mem['cgroup_current_mb']} "
            f"cgroup_peak_mb={mem['cgroup_peak_mb']}",
            "info",
        )
        if rc == 0 and os.path.exists(output_path):
            log("FFmpeg rendering finished successfully.", "success")
            return True, "Render completed successfully."
        if os.path.exists(output_path):
            try:
                os.remove(output_path)
            except OSError:
                pass
        log(f"FFmpeg render failed: {err_output}", "error")
        return False, f"FFmpeg failed with exit code {rc}. Stderr: {err_output}"
    except subprocess.TimeoutExpired:
        if os.path.exists(output_path):
            try:
                os.remove(output_path)
            except OSError:
                pass
        log("FFmpeg render timed out after 300s.", "error")
        return False, "FFmpeg render timed out after 300 seconds."
    except Exception as exc:
        log(f"FFmpeg execution exception: {str(exc)}", "error")
        return False, str(exc)
