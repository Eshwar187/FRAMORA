"""
Re-export media processing tasks for Celery auto-discovery and standard task routing.
"""
from .media_tasks import (
    probe_media_file,
    generate_proxy_file,
    extract_audio_file,
    generate_waveform_data,
    generate_thumbnail_file,
    process_media_asset_pipeline
)
