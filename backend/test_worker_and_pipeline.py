"""
FRAMORA Phase 2B Background Workers & Asynchronous Media Processing Test Suite.
Tests Celery worker configuration, FFprobe probing, proxy generation, audio extraction,
waveform envelopes, thumbnails, pipeline orchestration, PostgreSQL job persistence,
retries, cancellation, and WebSocket progress events.
"""

import os
import sys
import uuid
import wave
import struct
import shutil
import subprocess
import unittest
import asyncio
from pathlib import Path
from unittest.mock import AsyncMock, MagicMock

BACKEND_DIR = Path(__file__).resolve().parent
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

from db.init_db import init_database
from db.config import SessionLocal
from db.models import Project, MediaAsset, MediaRepresentation, MediaProcessingJob
from db.repository import TimelineRepository, MediaAssetRepository, MediaProcessingJobRepository
from worker.celery_app import celery_app, get_worker_health
from worker.media_tasks import (
    probe_media_file,
    generate_proxy_file,
    extract_audio_file,
    generate_waveform_data,
    generate_thumbnail_file,
    process_media_asset_pipeline
)
from render_engine import ensure_ffmpeg_on_path
from ws_manager import ws_manager, notify_job_progress_sync
from main import (
    app,
    upload_project_asset,
    get_media_processing_job,
    list_media_processing_jobs,
    cancel_media_processing_job,
    retry_media_processing_job,
    worker_health,
    websocket_project_progress
)

ensure_ffmpeg_on_path()


def create_synthetic_test_video(path: str, duration_sec: int = 2) -> str:
    """Generates a real synthetic test video using ffmpeg testsrc and sine audio."""
    ffmpeg_bin = shutil.which("ffmpeg")
    if not ffmpeg_bin:
        # Create dummy file if ffmpeg absent
        with open(path, "wb") as f:
            f.write(b"dummy_test_video_data_1234567890")
        return path

    cmd = [
        ffmpeg_bin,
        "-y",
        "-f", "lavfi",
        "-i", f"testsrc=duration={duration_sec}:size=1280x720:rate=30",
        "-f", "lavfi",
        "-i", f"sine=frequency=1000:duration={duration_sec}",
        "-c:v", "libx264",
        "-pix_fmt", "yuv420p",
        "-c:a", "aac",
        "-b:a", "128k",
        path
    ]
    subprocess.run(cmd, stdout=subprocess.PIPE, stderr=subprocess.PIPE, check=True)
    return path


class TestWorkerAndMediaPipeline(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        init_database()
        cls.test_dir = BACKEND_DIR / "test_temp_worker"
        cls.test_dir.mkdir(parents=True, exist_ok=True)
        cls.test_video_path = str(cls.test_dir / "synthetic_test.mp4")
        create_synthetic_test_video(cls.test_video_path, duration_sec=2)

    @classmethod
    def tearDownClass(cls):
        if cls.test_dir.exists():
            shutil.rmtree(cls.test_dir, ignore_errors=True)

    def setUp(self):
        self.session = SessionLocal()

    def tearDown(self):
        self.session.rollback()
        self.session.close()

    def test_celery_configuration_and_health(self):
        """Verifies Celery configuration, task routing, serialization, and health status."""
        self.assertEqual(celery_app.conf.task_serializer, "json")
        self.assertEqual(celery_app.conf.result_serializer, "json")
        self.assertEqual(celery_app.conf.timezone, "UTC")
        self.assertIn("backend.worker.media_tasks.*", celery_app.conf.task_routes)

        health = get_worker_health()
        self.assertIn(health["status"], ("healthy", "degraded"))
        self.assertIn("media_processing", health["task_queues"])
        self.assertIn("rendering", health["task_queues"])

    def test_probe_media_file(self):
        """Verifies ffprobe container and stream parsing."""
        probe = probe_media_file(self.test_video_path)
        self.assertGreaterEqual(probe["duration"], 1.0)
        self.assertEqual(probe["width"], 1280)
        self.assertEqual(probe["height"], 720)
        self.assertEqual(probe["fps_num"], 30)
        self.assertEqual(probe["fps_den"], 1)
        self.assertGreater(probe["audio_sample_rate"], 0)

    def test_generate_proxy_file(self):
        """Verifies 540p CFR proxy generation."""
        proxy_path = str(self.test_dir / "proxy_out.mp4")
        out = generate_proxy_file(self.test_video_path, proxy_path, target_height=540)
        self.assertTrue(os.path.exists(out))
        self.assertGreater(os.path.getsize(out), 1000)

        # Probe proxy to verify resolution
        probe = probe_media_file(out)
        self.assertEqual(probe["height"], 540)
        self.assertEqual(probe["fps_num"], 30)

    def test_extract_audio_file(self):
        """Verifies 48kHz WAV audio stem extraction."""
        audio_path = str(self.test_dir / "stem_out.wav")
        out = extract_audio_file(self.test_video_path, audio_path)
        self.assertTrue(os.path.exists(out))

        with wave.open(out, "rb") as w:
            self.assertEqual(w.getnchannels(), 2)
            self.assertEqual(w.getframerate(), 48000)
            self.assertEqual(w.getsampwidth(), 2) # 16-bit
            self.assertGreater(w.getnframes(), 0)

    def test_generate_waveform_data(self):
        """Verifies waveform envelope peak calculation."""
        audio_path = str(self.test_dir / "stem_out.wav")
        if not os.path.exists(audio_path):
            extract_audio_file(self.test_video_path, audio_path)

        wf_json_path = str(self.test_dir / "waveform.json")
        peaks = generate_waveform_data(audio_path, wf_json_path, num_peaks=50)
        self.assertEqual(len(peaks), 50)
        self.assertTrue(all(0 <= p <= 100 for p in peaks))
        self.assertTrue(os.path.exists(wf_json_path))

    def test_generate_thumbnail_file(self):
        """Verifies keyframe poster thumbnail extraction."""
        thumb_path = str(self.test_dir / "poster.png")
        out = generate_thumbnail_file(self.test_video_path, thumb_path, timestamp_sec=0.5)
        self.assertTrue(os.path.exists(out))
        self.assertGreater(os.path.getsize(out), 500)

        # Check PNG header magic bytes
        with open(out, "rb") as f:
            magic = f.read(8)
            self.assertEqual(magic[:4], b"\x89PNG")

    def test_process_media_asset_pipeline_orchestration(self):
        """Verifies full asynchronous media processing pipeline and PostgreSQL persistence."""
        proj = TimelineRepository.create_project(self.session, "Pipeline Project")
        self.session.commit()

        asset = MediaAssetRepository.create_media_asset(
            session=self.session,
            project_id=proj.id,
            original_filename="synthetic_test.mp4",
            content_sha256="fakehash" * 8,
            file_size_bytes=os.path.getsize(self.test_video_path),
            duration_seconds=0.0
        )
        job = MediaProcessingJobRepository.create_job(
            session=self.session,
            project_id=proj.id,
            asset_id=asset.id,
            job_type="ingest_pipeline"
        )
        self.session.commit()

        # Run pipeline (eager mode)
        res = process_media_asset_pipeline(job.id, proj.id, asset.id, self.test_video_path)
        self.assertEqual(res["asset_id"], asset.id)
        self.assertIn("proxy_uri", res)
        self.assertIn("audio_uri", res)
        self.assertIn("thumbnail_uri", res)

        # Refresh from PostgreSQL database
        self.session.refresh(job)
        self.assertEqual(job.status, "completed")
        self.assertEqual(job.current_stage, "ready")
        self.assertEqual(job.progress_percent, 100)
        self.assertIsNotNone(job.result_json)
        self.assertGreater(len(job.logs_json), 3)

        self.session.refresh(asset)
        self.assertEqual(asset.indexing_status, "ready")
        self.assertEqual(asset.width, 1280)
        self.assertEqual(asset.height, 720)

        # Verify all representations persisted in database
        reps = self.session.query(MediaRepresentation).filter_by(asset_id=asset.id).all()
        rep_types = {r.representation_type for r in reps}
        self.assertIn("proxy_540p", rep_types)
        self.assertIn("audio_wav", rep_types)
        self.assertIn("waveform", rep_types)
        self.assertIn("thumbnail", rep_types)

    def test_job_cancellation_and_retry_lifecycle(self):
        """Verifies job cancellation and retry states in PostgreSQL."""
        proj = TimelineRepository.create_project(self.session, "Job State Project")
        self.session.commit()

        asset = MediaAssetRepository.create_media_asset(
            session=self.session,
            project_id=proj.id,
            original_filename="dummy.mp4",
            content_sha256="cancelexample" * 5 + "1234",
            file_size_bytes=1000,
            duration_seconds=10.0
        )
        job = MediaProcessingJobRepository.create_job(
            session=self.session,
            project_id=proj.id,
            asset_id=asset.id
        )
        self.session.commit()
        self.assertEqual(job.status, "queued")

        # Update progress to running
        MediaProcessingJobRepository.update_progress(self.session, job.id, "proxy_generation", 40)
        self.session.commit()
        self.session.refresh(job)
        self.assertEqual(job.status, "running")
        self.assertEqual(job.progress_percent, 40)

        # Cancel job
        cancelled = MediaProcessingJobRepository.cancel_job(self.session, job.id)
        self.session.commit()
        self.assertTrue(cancelled)
        self.session.refresh(job)
        self.assertEqual(job.status, "cancelled")

        # Retry job
        retried = MediaProcessingJobRepository.retry_job(self.session, job.id)
        self.session.commit()
        self.assertTrue(retried)
        self.session.refresh(job)
        self.assertEqual(job.status, "queued")
        self.assertEqual(job.retry_count, 1)

    def test_api_v2_upload_and_job_endpoints(self):
        """Verifies REST endpoints for asynchronous upload submission, polling, cancellation and retrying."""
        import io
        from unittest.mock import patch
        from fastapi import UploadFile

        proj = TimelineRepository.create_project(self.session, "API Worker Project")
        self.session.commit()

        # 1. Upload Asset via upload_project_asset endpoint (mocking Celery delay to keep job queued for cancel/retry tests)
        with open(self.test_video_path, "rb") as f:
            content = f.read()

        upload_file = UploadFile(
            filename="test_upload.mp4",
            file=io.BytesIO(content),
            size=len(content),
            headers={"content-type": "video/mp4"}
        )

        mock_task = MagicMock()
        mock_task.id = "mock-celery-task-123"
        with patch("main.process_media_asset_pipeline.delay", return_value=mock_task):
            submit_res = upload_project_asset(proj.id, upload_file)

        self.assertIsNotNone(submit_res.job_id)
        self.assertIsNotNone(submit_res.asset_id)
        self.assertEqual(submit_res.status, "queued")

        job_id = submit_res.job_id
        asset_id = submit_res.asset_id

        # 2. Poll Job Status via get_media_processing_job
        job_res = get_media_processing_job(proj.id, job_id)
        self.assertEqual(job_res.id, job_id)
        self.assertEqual(job_res.asset_id, asset_id)
        self.assertEqual(job_res.status, "queued")

        # 3. List Jobs via list_media_processing_jobs
        jobs_res = list_media_processing_jobs(proj.id)
        self.assertTrue(any(j.id == job_id for j in jobs_res))

        # 4. Worker Health via worker_health endpoint
        health = worker_health()
        self.assertIn(health.status, ["healthy", "degraded"])
        self.assertTrue(len(health.broker_url) > 0)

        # 5. Cancel and retry endpoints
        cancel_res = cancel_media_processing_job(proj.id, job_id)
        self.assertEqual(cancel_res["status"], "cancelled")

        with patch("main.process_media_asset_pipeline.delay", return_value=mock_task):
            retry_res = retry_media_processing_job(proj.id, job_id)
            self.assertEqual(retry_res["status"], "retrying")

    def test_websocket_progress_connection(self):
        """Verifies WebSocket manager and progress broadcast events."""
        proj_id = str(uuid.uuid4())
        mock_ws = MagicMock()

        # Test registration
        ws_manager.register_connection(proj_id, mock_ws)
        self.assertIn(proj_id, ws_manager.active_connections)
        self.assertIn(mock_ws, ws_manager.active_connections[proj_id])

        # Test unregistration
        ws_manager.unregister_connection(proj_id, mock_ws)
        self.assertNotIn(proj_id, ws_manager.active_connections)

        # Verify notify_job_progress_sync runs safely outside loop
        notify_job_progress_sync(proj_id, {"type": "ping", "data": 123})


if __name__ == "__main__":
    unittest.main()
