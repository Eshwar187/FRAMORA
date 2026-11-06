"""
Hardware and Video-Processing Capability Detection Service for FRAMORA.
Detects real availability of FFmpeg, FFprobe, GPU/NVENC, CPU, RAM, and Whisper.
Standards-compliant states: AVAILABLE, UNAVAILABLE, DETECTING, NOT TESTED, DEGRADED, UNKNOWN.
"""

import os
import shutil
import subprocess
import platform
import logging
from typing import Dict, List, Optional, Any
from pydantic import BaseModel, Field

logger = logging.getLogger("framora.capabilities")

# Standardized capability states
STATUS_AVAILABLE = "AVAILABLE"
STATUS_UNAVAILABLE = "UNAVAILABLE"
STATUS_DETECTING = "DETECTING"
STATUS_NOT_TESTED = "NOT TESTED"
STATUS_DEGRADED = "DEGRADED"
STATUS_UNKNOWN = "UNKNOWN"

class EncoderDetail(BaseModel):
    name: str
    codec: str
    type: str  # "hardware" | "software"
    status: str  # CapabilityStatus
    description: str

class GPUInfo(BaseModel):
    detected: bool
    name: Optional[str] = None
    driver_version: Optional[str] = None
    vram_total_mb: Optional[int] = None
    vram_free_mb: Optional[int] = None
    status: str

class CPUInfo(BaseModel):
    model: str
    architecture: str
    physical_cores: int
    logical_cores: int
    utilization_percent: Optional[float] = None
    status: str

class MemoryInfo(BaseModel):
    total_mb: int
    available_mb: int
    used_mb: int
    percent_used: float
    status: str

class WhisperInfo(BaseModel):
    installed: bool
    version: Optional[str] = None
    torch_available: bool = False
    cuda_acceleration: bool = False
    status: str
    available_models: List[str] = []

class SystemCapabilities(BaseModel):
    timestamp: float
    hostname: str
    os_name: str
    os_version: str
    ffmpeg_available: bool
    ffmpeg_version: Optional[str] = None
    ffmpeg_status: str
    ffprobe_available: bool
    ffprobe_status: str
    active_encoding_method: str  # "NVENC (GPU)" | "CPU (libx264)" | "CLIENT_BROWSER_FALLBACK"
    active_encoding_summary: str
    nvenc_hardware_acceleration: str  # AVAILABLE | UNAVAILABLE
    gpu: GPUInfo
    cpu: CPUInfo
    memory: MemoryInfo
    whisper: WhisperInfo
    encoders: Dict[str, EncoderDetail]
    supported_input_formats: List[str]
    supported_output_containers: List[str]
    max_recommended_input_resolution: str


def ensure_ffmpeg_on_path():
    """Ensures FFmpeg executable directory is in PATH if present in standard locations."""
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


def _run_cmd(cmd: List[str], timeout: float = 3.0) -> Optional[str]:
    """Helper to run a sub-process and safely return stdout as string."""
    try:
        res = subprocess.run(
            cmd,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            text=True,
            timeout=timeout,
            shell=False
        )
        if res.returncode == 0:
            return res.stdout.strip()
        return None
    except Exception as e:
        logger.debug(f"Command {' '.join(cmd)} failed: {e}")
        return None


def detect_ffmpeg_and_encoders() -> tuple[bool, Optional[str], str, bool, str, Dict[str, EncoderDetail]]:
    """Probes system PATH for FFmpeg, FFprobe, and inspects supported codecs."""
    ffmpeg_path = shutil.which("ffmpeg")
    ffprobe_path = shutil.which("ffprobe")

    ffmpeg_available = ffmpeg_path is not None
    ffprobe_available = ffprobe_path is not None
    ffmpeg_version: Optional[str] = None
    ffmpeg_status = STATUS_AVAILABLE if ffmpeg_available else STATUS_UNAVAILABLE
    ffprobe_status = STATUS_AVAILABLE if ffprobe_available else STATUS_UNAVAILABLE

    encoders_output = ""
    if ffmpeg_available:
        # Get FFmpeg version
        v_out = _run_cmd(["ffmpeg", "-version"])
        if v_out:
            ffmpeg_version = v_out.splitlines()[0] if v_out.splitlines() else "FFmpeg Detected"
        
        enc_out = _run_cmd(["ffmpeg", "-encoders"])
        if enc_out:
            encoders_output = enc_out

    # Known target encoders to test
    target_encoders = {
        "libx264": {
            "codec": "H.264 / AVC",
            "type": "software",
            "desc": "High-efficiency CPU H.264 video encoder"
        },
        "libx265": {
            "codec": "HEVC / H.265",
            "type": "software",
            "desc": "High-efficiency CPU HEVC video encoder"
        },
        "h264_nvenc": {
            "codec": "H.264 / AVC",
            "type": "hardware",
            "desc": "NVIDIA GPU NVENC accelerated H.264 encoder"
        },
        "hevc_nvenc": {
            "codec": "HEVC / H.265",
            "type": "hardware",
            "desc": "NVIDIA GPU NVENC accelerated HEVC encoder"
        },
        "prores": {
            "codec": "Apple ProRes",
            "type": "software",
            "desc": "Apple ProRes 422 intermediate production codec"
        },
        "aac": {
            "codec": "AAC",
            "type": "software",
            "desc": "Standard High-Efficiency Advanced Audio Coding"
        }
    }

    detected_encoders: Dict[str, EncoderDetail] = {}
    for enc_key, info in target_encoders.items():
        if not ffmpeg_available:
            status_val = STATUS_UNAVAILABLE
        elif enc_key in encoders_output:
            status_val = STATUS_AVAILABLE
        else:
            status_val = STATUS_UNAVAILABLE

        detected_encoders[enc_key] = EncoderDetail(
            name=enc_key,
            codec=info["codec"],
            type=info["type"],
            status=status_val,
            description=info["desc"]
        )

    return ffmpeg_available, ffmpeg_version, ffmpeg_status, ffprobe_available, ffprobe_status, detected_encoders


def detect_nvidia_gpu() -> GPUInfo:
    """Probes for NVIDIA hardware using nvidia-smi CLI."""
    nvidia_smi = shutil.which("nvidia-smi")
    if not nvidia_smi:
        return GPUInfo(
            detected=False,
            name=None,
            driver_version=None,
            vram_total_mb=None,
            vram_free_mb=None,
            status=STATUS_UNAVAILABLE
        )

    query_out = _run_cmd([
        nvidia_smi,
        "--query-gpu=name,driver_version,memory.total,memory.free",
        "--format=csv,noheader,nounits"
    ])

    if query_out and len(query_out.splitlines()) > 0:
        try:
            line = query_out.splitlines()[0]
            parts = [p.strip() for p in line.split(",")]
            name = parts[0] if len(parts) > 0 else "NVIDIA Graphics Device"
            driver = parts[1] if len(parts) > 1 else None
            total_mb = int(parts[2]) if len(parts) > 2 and parts[2].isdigit() else None
            free_mb = int(parts[3]) if len(parts) > 3 and parts[3].isdigit() else None

            return GPUInfo(
                detected=True,
                name=name,
                driver_version=driver,
                vram_total_mb=total_mb,
                vram_free_mb=free_mb,
                status=STATUS_AVAILABLE
            )
        except Exception as e:
            logger.debug(f"Error parsing nvidia-smi output: {e}")

    return GPUInfo(
        detected=False,
        name=None,
        driver_version=None,
        vram_total_mb=None,
        vram_free_mb=None,
        status=STATUS_UNAVAILABLE
    )


def detect_cpu() -> CPUInfo:
    """Detects CPU model, cores, and current utilization."""
    import psutil

    processor = platform.processor() or platform.machine() or "Host Processor"
    physical = psutil.cpu_count(logical=False) or 1
    logical = psutil.cpu_count(logical=True) or 1
    
    try:
        util = psutil.cpu_percent(interval=0.1)
    except Exception:
        util = None

    return CPUInfo(
        model=processor,
        architecture=platform.machine(),
        physical_cores=physical,
        logical_cores=logical,
        utilization_percent=util,
        status=STATUS_AVAILABLE
    )


def detect_memory() -> MemoryInfo:
    """Detects system memory specs using psutil."""
    import psutil

    vm = psutil.virtual_memory()
    total_mb = int(vm.total / (1024 * 1024))
    avail_mb = int(vm.available / (1024 * 1024))
    used_mb = int(vm.used / (1024 * 1024))

    return MemoryInfo(
        total_mb=total_mb,
        available_mb=avail_mb,
        used_mb=used_mb,
        percent_used=vm.percent,
        status=STATUS_AVAILABLE if avail_mb > 512 else STATUS_DEGRADED
    )


def detect_whisper() -> WhisperInfo:
    """Checks whether openai-whisper or faster-whisper is installed."""
    import importlib.util

    whisper_spec = importlib.util.find_spec("whisper")
    faster_whisper_spec = importlib.util.find_spec("faster_whisper")
    torch_spec = importlib.util.find_spec("torch")

    torch_available = torch_spec is not None
    cuda_accel = False
    if torch_available:
        try:
            import torch
            cuda_accel = torch.cuda.is_available()
        except Exception:
            pass

    installed = (whisper_spec is not None) or (faster_whisper_spec is not None)
    version = None
    if installed:
        try:
            if whisper_spec:
                import whisper
                version = getattr(whisper, "__version__", "openai-whisper")
            elif faster_whisper_spec:
                import faster_whisper
                version = getattr(faster_whisper, "__version__", "faster-whisper")
        except Exception:
            version = "installed"

    models = ["tiny", "base", "small", "medium", "large-v3"] if installed else []

    return WhisperInfo(
        installed=installed,
        version=version,
        torch_available=torch_available,
        cuda_acceleration=cuda_accel,
        status=STATUS_AVAILABLE if installed else STATUS_UNAVAILABLE,
        available_models=models
    )


def get_system_capabilities() -> SystemCapabilities:
    """Consolidates all hardware detection results into a verified capability report."""
    import time

    ffmpeg_avail, ffmpeg_ver, ffmpeg_stat, ffprobe_avail, ffprobe_stat, encoders = detect_ffmpeg_and_encoders()
    gpu_info = detect_nvidia_gpu()
    cpu_info = detect_cpu()
    mem_info = detect_memory()
    whisper_info = detect_whisper()

    # Rule: NVENC is ONLY marked AVAILABLE if BOTH NVIDIA GPU exists AND h264_nvenc encoder exists in ffmpeg.
    h264_nvenc_ready = (
        gpu_info.detected and 
        encoders.get("h264_nvenc") is not None and 
        encoders["h264_nvenc"].status == STATUS_AVAILABLE
    )
    nvenc_status = STATUS_AVAILABLE if h264_nvenc_ready else STATUS_UNAVAILABLE

    # Determine active encoding method
    if h264_nvenc_ready:
        active_method = "NVENC (Hardware GPU)"
        active_summary = f"Accelerated via {gpu_info.name or 'NVIDIA GPU'}"
    elif ffmpeg_avail and encoders.get("libx264") and encoders["libx264"].status == STATUS_AVAILABLE:
        active_method = "CPU (libx264 Software)"
        active_summary = f"Multi-threaded software encoding across {cpu_info.logical_cores} cores"
    elif ffmpeg_avail:
        active_method = "CPU (Generic FFmpeg)"
        active_summary = "Standard software encoding pipeline"
    else:
        active_method = "CLIENT / BROWSER PROXY"
        active_summary = "FFmpeg not detected on host PATH; using client-side WebCodecs / proxy playback"

    # Input formats supported
    input_formats = [".mp4", ".mov", ".webm", ".mkv", ".avi"]
    output_containers = [".mp4", ".mov", ".webm"]

    # Honest max resolution recommendation based on actual hardware
    if h264_nvenc_ready and (gpu_info.vram_total_mb or 0) >= 8000:
        max_res = "4K UHD (3840×2160) @ 60 FPS"
    elif mem_info.total_mb >= 16000 and cpu_info.logical_cores >= 8:
        max_res = "1080p FHD (1920×1080) @ 60 FPS (CPU multi-thread)"
    else:
        max_res = "1080p FHD (1920×1080) @ 30 FPS"

    return SystemCapabilities(
        timestamp=time.time(),
        hostname=platform.node(),
        os_name=platform.system(),
        os_version=platform.release(),
        ffmpeg_available=ffmpeg_avail,
        ffmpeg_version=ffmpeg_ver,
        ffmpeg_status=ffmpeg_stat,
        ffprobe_available=ffprobe_avail,
        ffprobe_status=ffprobe_stat,
        active_encoding_method=active_method,
        active_encoding_summary=active_summary,
        nvenc_hardware_acceleration=nvenc_status,
        gpu=gpu_info,
        cpu=cpu_info,
        memory=mem_info,
        whisper=whisper_info,
        encoders=encoders,
        supported_input_formats=input_formats,
        supported_output_containers=output_containers,
        max_recommended_input_resolution=max_res
    )
