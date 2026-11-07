"""
FRAMORA Upload & Storage Security Utilities.
Enforces strict file type validation, magic bytes container verification,
path traversal prevention, safe filename generation, and storage quota checks.
"""

import os
import re
import shutil
import time
from pathlib import Path
from typing import Set, Tuple, Optional
from fastapi import UploadFile, HTTPException, status

ALLOWED_EXTENSIONS: Set[str] = {".mp4", ".mov", ".webm", ".mkv", ".avi"}

# Known container magic byte prefixes
MAGIC_BYTES = {
    b"ftyp": [".mp4", ".mov"], # MP4 / QuickTime (usually at offset 4)
    b"\x1a\x45\xdf\xa3": [".webm", ".mkv"], # EBML / Matroska
    b"RIFF": [".avi"], # AVI RIFF container
}


def sanitize_filename(filename: str) -> str:
    """
    Strips directory separators, null bytes, relative traversal tokens,
    and dangerous shell characters.
    """
    if not filename:
        return "unnamed_media.mp4"

    # Extract basename only
    base = os.path.basename(filename)
    # Remove null bytes and control chars
    base = re.sub(r"[\x00-\x1f\x7f]", "", base)
    # Replace path traversal sequences
    base = base.replace("..", "").replace("/", "").replace("\\", "")
    # Normalize alphanumeric, hyphen, underscore, and dot
    clean = re.sub(r"[^\w\-.]", "_", base)
    return clean if clean else "unnamed_media.mp4"


def safe_resolve_path(base_directory: Path, untrusted_filename: str) -> Path:
    """
    Resolves a destination file path and strictly verifies that it resides
    inside the intended base directory, preventing path traversal attacks.
    """
    clean_name = sanitize_filename(untrusted_filename)
    dest_path = (base_directory / clean_name).resolve()
    base_resolved = base_directory.resolve()

    try:
        dest_path.relative_to(base_resolved)
    except ValueError:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Path traversal attempt detected in filename."
        )

    return dest_path


def validate_file_metadata(
    filename: str,
    content_type: Optional[str] = None
) -> str:
    """
    Validates file extension and reported MIME type against allowed whitelists.
    Returns the lowercased extension.
    """
    clean_name = sanitize_filename(filename)
    ext = os.path.splitext(clean_name)[1].lower()

    if ext not in ALLOWED_EXTENSIONS:
        raise HTTPException(
            status_code=status.HTTP_415_UNSUPPORTED_MEDIA_TYPE,
            detail=f"Unsupported file extension '{ext}'. Allowed: {sorted(list(ALLOWED_EXTENSIONS))}"
        )

    if content_type:
        valid_mimes = ("video/", "application/octet-stream", "application/x-matroska")
        if not any(content_type.startswith(prefix) for prefix in valid_mimes):
            raise HTTPException(
                status_code=status.HTTP_415_UNSUPPORTED_MEDIA_TYPE,
                detail=f"Invalid MIME content type '{content_type}' for video upload."
            )

    return ext


def validate_container_magic_bytes(header_bytes: bytes, ext: str) -> bool:
    """
    Validates the initial bytes of an uploaded file against known video headers.
    """
    if len(header_bytes) < 12:
        return False

    # Check EBML (WebM / MKV)
    if header_bytes.startswith(b"\x1a\x45\xdf\xa3") and ext in (".webm", ".mkv"):
        return True

    # Check RIFF (AVI)
    if header_bytes.startswith(b"RIFF") and b"AVI " in header_bytes[:12] and ext == ".avi":
        return True

    # Check MP4 / QuickTime (offset 4 usually contains 'ftyp')
    if b"ftyp" in header_bytes[4:16] and ext in (".mp4", ".mov"):
        return True

    # Check QuickTime moov/mdat atom at start
    if (header_bytes[4:8] in (b"moov", b"mdat", b"wide")) and ext in (".mp4", ".mov"):
        return True

    return False


def cleanup_orphaned_files(directory: Path, max_age_hours: int = 24) -> int:
    """
    Purges temporary files and abandoned uploads older than max_age_hours.
    Returns the count of purged files.
    """
    if not directory.exists():
        return 0

    now = time.time()
    cutoff = now - (max_age_hours * 3600)
    purged = 0

    for item in directory.iterdir():
        if item.is_file():
            try:
                if item.stat().st_mtime < cutoff:
                    item.unlink()
                    purged += 1
            except Exception:
                pass

    return purged
