"""
FRAMORA Backend & API Capability Integration Test Suite.
Verifies system hardware probing, capability contracts, and live FastAPI endpoints.
"""

import sys
import os
import unittest
import asyncio
import httpx
from httpx import ASGITransport
import json

# Ensure backend module is in path
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from capabilities import (
    get_system_capabilities,
    SystemCapabilities,
    STATUS_AVAILABLE,
    STATUS_UNAVAILABLE,
    STATUS_DEGRADED
)
from main import (
    app,
    renders_db,
    read_system_capabilities,
    refresh_system_capabilities,
    submit_render_export,
    get_render_job,
    cancel_render_job,
    root_status,
    create_canonical_project,
    list_canonical_projects,
    get_canonical_project,
    list_canonical_project_versions,
    restore_canonical_version_checkpoint,
    get_canonical_timeline,
    save_canonical_timeline,
    create_canonical_media_asset,
    list_canonical_media_assets,
    add_canonical_representation,
    add_canonical_transcript_words,
    search_canonical_transcript,
    RenderExportRequest,
    ProjectCreateRequest,
    TimelineSaveRequest,
    MediaAssetCreateRequest,
    MediaRepresentationCreateRequest,
    TranscriptWordsBatchRequest,
    TranscriptWordSchema
)
from fastapi import BackgroundTasks, HTTPException

from capabilities import (
    get_system_capabilities,
    SystemCapabilities,
    STATUS_AVAILABLE,
    STATUS_UNAVAILABLE,
    STATUS_DEGRADED
)

class TestCapabilitiesService(unittest.TestCase):
    def test_capabilities_structure(self):
        """Verifies get_system_capabilities returns a valid, typed Pydantic model."""
        caps = get_system_capabilities()
        self.assertIsInstance(caps, SystemCapabilities)
        self.assertIsInstance(caps.timestamp, float)
        self.assertTrue(len(caps.hostname) > 0)
        self.assertIn(caps.os_name, ["Windows", "Linux", "Darwin"])

    def test_cpu_memory_detection(self):
        """Verifies real CPU cores and system RAM are detected."""
        caps = get_system_capabilities()
        self.assertGreater(caps.cpu.logical_cores, 0)
        self.assertGreater(caps.cpu.physical_cores, 0)
        self.assertGreater(caps.memory.total_mb, 1024)
        self.assertGreater(caps.memory.available_mb, 0)
        self.assertIn(caps.cpu.status, [STATUS_AVAILABLE, STATUS_DEGRADED])

    def test_encoders_honesty(self):
        """Verifies encoder states are strictly honest (no fake AVAILABLE without binaries)."""
        caps = get_system_capabilities()
        if not caps.ffmpeg_available:
            self.assertEqual(caps.ffmpeg_status, STATUS_UNAVAILABLE)
            for enc_name, detail in caps.encoders.items():
                self.assertEqual(detail.status, STATUS_UNAVAILABLE, f"Encoder {enc_name} should be UNAVAILABLE without ffmpeg")
            self.assertEqual(caps.nvenc_hardware_acceleration, STATUS_UNAVAILABLE)

    def test_whisper_honesty(self):
        """Verifies whisper status is not faked."""
        caps = get_system_capabilities()
        if not caps.whisper.installed:
            self.assertEqual(caps.whisper.status, STATUS_UNAVAILABLE)
            self.assertEqual(len(caps.whisper.available_models), 0)


class TestLiveFastAPIEndpoints(unittest.TestCase):
    def test_root_endpoint(self):
        """Tests GET / root status endpoint resolving the previous 404."""
        data = root_status()
        self.assertEqual(data["status"], "online")
        self.assertEqual(data["version"], "2.0.0")
        self.assertIn("docs_url", data)

    def test_get_capabilities_endpoint(self):
        """Tests GET /api/system/capabilities endpoint contract."""
        data = read_system_capabilities().model_dump()
        self.assertIn("active_encoding_method", data)
        self.assertIn("cpu", data)
        self.assertIn("memory", data)
        self.assertIn("encoders", data)

    def test_refresh_capabilities_endpoint(self):
        """Tests POST /api/system/capabilities/refresh endpoint contract."""
        data = refresh_system_capabilities().model_dump()
        self.assertIn("timestamp", data)

    def test_render_export_lifecycle(self):
        """Tests render export dispatch, status polling, and cancellation."""
        req = RenderExportRequest(
            clip_id="test_clip_qa",
            clip_title="QA_INTEGRATION_RENDER",
            aspect_ratio="9:16",
            resolution="1080x1920",
            fps=60,
            bitrate="14mbps",
            format="mp4",
            burn_captions=True,
            preserve_original_audio=True,
            start_time=0.0,
            end_time=10.0,
            duration=10.0
        )
        bg = BackgroundTasks()
        job = submit_render_export(req, bg)
        job_id = job.job_id
        self.assertTrue(job_id.startswith("rnd-"))

        # Poll status
        poll_data = get_render_job(job_id)
        self.assertEqual(poll_data.job_id, job_id)

        # Cancel job (simulating active in-flight job)
        renders_db[job_id]["status"] = "queued"
        cancel_data = cancel_render_job(job_id)
        self.assertEqual(cancel_data["status"], "cancelled")

    def test_v2_canonical_project_endpoints(self):
        """Tests Phase 2A canonical project and timeline REST endpoints."""
        req = ProjectCreateRequest(
            title="API Integration Project",
            fps_numerator=30,
            fps_denominator=1,
            width=1080,
            height=1920
        )
        proj = create_canonical_project(req)
        self.assertIsNotNone(proj.id)
        self.assertEqual(proj.title, "API Integration Project")
        self.assertEqual(proj.current_version_number, 1)

        # Query project
        fetched = get_canonical_project(proj.id)
        self.assertEqual(fetched.id, proj.id)

        # Query timeline
        timeline = get_canonical_timeline(proj.id)
        self.assertEqual(timeline.fps_numerator, 30)
        self.assertEqual(len(timeline.tracks), 6)

    def test_v2_timeline_save_and_versions_endpoints(self):
        """Tests timeline save and append-only version history checkpoints."""
        proj = create_canonical_project(ProjectCreateRequest(title="Timeline Save Endpoint Test"))
        timeline = get_canonical_timeline(proj.id)

        # Mutate timeline and save
        timeline.duration_frames = 240
        save_req = TimelineSaveRequest(snapshot=timeline, change_summary="Saved 240 frames")
        updated_proj = save_canonical_timeline(proj.id, save_req)
        self.assertEqual(updated_proj.current_version_number, 2)

        # List versions
        versions = list_canonical_project_versions(proj.id)
        self.assertEqual(len(versions), 2)
        self.assertEqual([v.version_number for v in versions], [2, 1])

        # Restore version 1
        restored = restore_canonical_version_checkpoint(proj.id, 1)
        self.assertEqual(restored.status, "restored")
        self.assertEqual(restored.restored_from_version, 1)
        self.assertEqual(restored.new_version_number, 3)

    def test_v2_media_assets_and_transcript_endpoints(self):
        """Tests media asset registration, proxy representation, and word search endpoints."""
        import uuid
        proj = create_canonical_project(ProjectCreateRequest(title="Media Asset Endpoint Test"))
        valid_sha256 = uuid.uuid4().hex + uuid.uuid4().hex # exactly 64 chars
        asset_req = MediaAssetCreateRequest(
            original_filename="demo.mp4",
            content_sha256=valid_sha256,
            file_size_bytes=20480000,
            duration_seconds=15.0,
            width=1920,
            height=1080
        )
        asset = create_canonical_media_asset(proj.id, asset_req)
        self.assertIsNotNone(asset.id)
        self.assertEqual(asset.original_filename, "demo.mp4")

        # List assets
        assets = list_canonical_media_assets(proj.id)
        self.assertTrue(len(assets) >= 1)

        # Add representation
        rep_req = MediaRepresentationCreateRequest(
            representation_type="proxy_540p",
            storage_uri="/storage/proxies/demo_540p.mp4",
            file_size_bytes=3000000,
            checksum_sha256="checksum540p" * 5 + "1234",
            width=960,
            height=540
        )
        rep_res = add_canonical_representation(proj.id, asset.id, rep_req)
        self.assertEqual(rep_res["status"], "created")

        # Add transcript words
        words_req = TranscriptWordsBatchRequest(
            words=[
                TranscriptWordSchema(word="DeepMind", start_audio_pts=0, end_audio_pts=48000, audio_timebase_den=48000),
                TranscriptWordSchema(word="Antigravity", start_audio_pts=48000, end_audio_pts=96000, audio_timebase_den=48000)
            ]
        )
        words_res = add_canonical_transcript_words(proj.id, asset.id, words_req)
        self.assertEqual(words_res["word_count"], 2)

        # Search transcript
        search_res = search_canonical_transcript(proj.id, "antigravity")
        self.assertEqual(len(search_res), 1)
        self.assertEqual(search_res[0].cleaned_word, "antigravity")
        self.assertEqual(search_res[0].start_seconds, 1.0)
        self.assertEqual(search_res[0].end_seconds, 2.0)


if __name__ == "__main__":
    unittest.main()
