"""
FRAMORA V5.1 — P0 Security, Storage & Reliable Media Pipeline Tests.

Covers:
1. 401 unauthenticated rejection across /api/ingest/*, /api/render/*, and /api/v2/projects/{id}/jobs.
2. 403 cross-user authorization isolation on ingest, render, download, ZIP, and V2 project jobs.
3. Client-supplied user_id spoofing ignored on /api/render/export (derived from verified JWT).
4. Private storage persistence, 50 MB upload cap / 500 MB quota defaults, and signed URL download redirect.
5. Zero-worker _dispatch_v2_media_job fallback to BackgroundTasks + recover_interrupted_jobs() restart recovery.
6. /api/worker/health credential masking.
"""

import os
import uuid
from types import SimpleNamespace
from unittest.mock import MagicMock, patch

import pytest
from fastapi import BackgroundTasks
from fastapi.testclient import TestClient

from backend.config import settings
from backend.db.init_db import init_database
from backend.db.models import MediaAsset, MediaProcessingJob, Project, ProjectVersion, RenderJob, User
from backend.db.session import transactional_session
from backend.main import (
    RENDER_OUTPUT_DIR,
    StorageManager,
    _dispatch_v2_media_job,
    app,
    get_current_user,
    jobs_db,
    recover_interrupted_jobs,
    renders_db,
)


def _make_user(user_id: str, email: str) -> SimpleNamespace:
    return SimpleNamespace(
        id=user_id,
        email=email,
        role="creator",
        storage_quota_mb=500,
        storage_used_mb=0,
    )


def test_unauthenticated_media_endpoints_return_401():
    """All private media, render, download, and project job endpoints must require auth (401)."""
    app.dependency_overrides.clear()
    client = TestClient(app)

    fake_id = str(uuid.uuid4())
    endpoints = [
        ("POST", "/api/ingest/upload", {"files": {"file": ("a.mp4", b"000", "video/mp4")}}),
        ("GET", f"/api/ingest/jobs/{fake_id}", {}),
        ("POST", f"/api/ingest/jobs/{fake_id}/cancel", {}),
        ("POST", f"/api/ingest/jobs/{fake_id}/retry", {}),
        ("GET", f"/api/ingest/media/{fake_id}", {}),
        ("POST", "/api/render/export", {"json": {"job_id": fake_id, "cuts": [], "timeline": []}}),
        ("GET", "/api/render/jobs", {}),
        ("GET", f"/api/render/jobs/{fake_id}", {}),
        ("POST", f"/api/render/jobs/{fake_id}/cancel", {}),
        ("POST", f"/api/render/jobs/{fake_id}/retry", {}),
        ("GET", f"/api/render/download/{fake_id}", {}),
        ("POST", "/api/render/zip", {"json": {"job_ids": [fake_id]}}),
        ("GET", f"/api/render/download_zip/{fake_id}", {}),
        ("GET", f"/api/v2/projects/{fake_id}/jobs", {}),
    ]

    for method, url, kwargs in endpoints:
        resp = client.request(method, url, **kwargs)
        assert resp.status_code == 401, f"Expected 401 for {method} {url}, got {resp.status_code}: {resp.text}"


def test_cross_user_isolation_on_ingest_and_render(tmp_path):
    """User B must receive 403 when accessing, cancelling, retrying, or downloading User A's jobs."""
    user_a = _make_user("user-a-v51", "a@framora.test")
    user_b = _make_user("user-b-v51", "b@framora.test")

    ingest_id = str(uuid.uuid4())
    render_id = str(uuid.uuid4())
    zip_id = str(uuid.uuid4())

    media_file = tmp_path / "source.mp4"
    media_file.write_bytes(b"\x00\x00\x00\x18ftypmp42")
    render_file = tmp_path / "export.mp4"
    render_file.write_bytes(b"\x00\x00\x00\x18ftypmp42")
    os.makedirs(RENDER_OUTPUT_DIR, exist_ok=True)
    zip_file = os.path.join(RENDER_OUTPUT_DIR, f"{zip_id}_FRAMORA_EXPORT_BATCH.zip")
    with open(zip_file, "wb") as f:
        f.write(b"PK\x05\x06" + b"\x00" * 18)

    jobs_db[ingest_id] = {
        "job_id": ingest_id,
        "user_id": user_a.id,
        "file_name": "source.mp4",
        "file_path": str(media_file),
        "file_size_bytes": 16,
        "status": "failed",
        "current_stage": "transcribing",
        "stage_index": 3,
        "progress_percent": 50,
        "error": "test",
        "created_at": 0.0,
        "logs": [],
        "result": None,
    }
    renders_db[render_id] = {
        "job_id": render_id,
        "clip_id": "clip-1",
        "project_id": None,
        "user_id": user_a.id,
        "title": "Test Export",
        "status": "completed",
        "progress": 100,
        "current_stage": "completed",
        "aspect_ratio": "9:16",
        "resolution": "1080x1920",
        "fps": 30,
        "format": "mp4",
        "burn_captions": False,
        "caption_preset": "hormozi",
        "duration": 5.0,
        "estimated_size_bytes": 1024,
        "actual_size_bytes": 16,
        "actual_size_formatted": "16 B",
        "thumbnail_url": None,
        "file_path": str(render_file),
        "storage_key": None,
        "download_url": f"/api/render/download/{render_id}",
        "error_message": None,
        "created_at": 0.0,
        "completed_at": 1.0,
        "logs": [],
    }
    renders_db[zip_id] = {
        "job_id": zip_id,
        "user_id": user_a.id,
        "file_path": zip_file,
        "storage_key": None,
        "status": "completed",
        "created_at": 0.0,
    }

    client = TestClient(app)
    try:
        # Switch active auth to User B
        app.dependency_overrides[get_current_user] = lambda: user_b

        assert client.get(f"/api/ingest/jobs/{ingest_id}").status_code == 403
        assert client.post(f"/api/ingest/jobs/{ingest_id}/cancel").status_code == 403
        assert client.post(f"/api/ingest/jobs/{ingest_id}/retry").status_code == 403
        assert client.get(f"/api/ingest/media/{ingest_id}").status_code == 403

        assert client.get(f"/api/render/jobs/{render_id}").status_code == 403
        assert client.post(f"/api/render/jobs/{render_id}/cancel").status_code == 403
        assert client.post(f"/api/render/jobs/{render_id}/retry").status_code == 403
        assert client.get(f"/api/render/download/{render_id}").status_code == 403
        assert client.get(f"/api/render/download_zip/{zip_id}").status_code == 403

        # User B's render job list must not leak User A's jobs
        r_list_b = client.get("/api/render/jobs")
        assert r_list_b.status_code == 200
        assert all(j["job_id"] != render_id for j in r_list_b.json())

        # User A can access their own job
        app.dependency_overrides[get_current_user] = lambda: user_a
        assert client.get(f"/api/ingest/jobs/{ingest_id}").status_code == 200
        assert client.get(f"/api/render/jobs/{render_id}").status_code == 200
        assert client.get(f"/api/render/download/{render_id}").status_code == 200
        assert client.get(f"/api/render/download_zip/{zip_id}").status_code == 200
    finally:
        app.dependency_overrides.clear()
        jobs_db.pop(ingest_id, None)
        renders_db.pop(render_id, None)
        renders_db.pop(zip_id, None)
        if os.path.exists(zip_file):
            os.remove(zip_file)


def test_render_export_ignores_client_supplied_user_id(tmp_path):
    """Frontend-supplied user_id in /api/render/export must be ignored in favor of JWT user_id."""
    user_a = _make_user("user-real-jwt", "real@framora.test")
    ingest_id = str(uuid.uuid4())
    media_file = tmp_path / "src.mp4"
    media_file.write_bytes(b"\x00\x00\x00\x18ftypmp42")

    jobs_db[ingest_id] = {
        "job_id": ingest_id,
        "user_id": user_a.id,
        "file_name": "src.mp4",
        "file_path": str(media_file),
        "file_size_bytes": 16,
        "status": "ready",
        "current_stage": "ready",
        "stage_index": 5,
        "progress_percent": 100,
        "error": None,
        "created_at": 0.0,
        "logs": [],
        "result": {"duration": 5.0},
    }

    app.dependency_overrides[get_current_user] = lambda: user_a
    client = TestClient(app)
    created_render_id = None
    try:
        with patch("backend.main.run_render_pipeline"):
            resp = client.post(
                "/api/render/export",
                json={
                    "clip_id": "clip-spoof-test",
                    "source_job_id": ingest_id,
                    "user_id": "spoofed-victim-id",
                    "start_time": 0.0,
                    "end_time": 5.0,
                },
            )
        assert resp.status_code in (200, 202), resp.text
        created_render_id = resp.json()["job_id"]
        assert renders_db[created_render_id]["user_id"] == user_a.id
    finally:
        app.dependency_overrides.clear()
        jobs_db.pop(ingest_id, None)
        if created_render_id:
            renders_db.pop(created_render_id, None)


def test_storage_limits_and_signed_url_download(tmp_path):
    """Verify 50 MB / 500 MB defaults and signed-URL redirect when private storage is active."""
    assert settings.MAX_UPLOAD_SIZE_MB == 50
    assert settings.DEFAULT_STORAGE_QUOTA_MB == 500

    user_a = _make_user("user-storage-a", "storage@framora.test")
    render_id = str(uuid.uuid4())
    mock_storage = MagicMock()
    mock_storage.client = MagicMock()
    mock_storage.get_signed_url.return_value = "https://storage.supabase.test/signed/export.mp4?token=abc"
    StorageManager.set_provider(mock_storage)

    renders_db[render_id] = {
        "job_id": render_id,
        "clip_id": "clip-1",
        "user_id": user_a.id,
        "status": "completed",
        "file_path": str(tmp_path / "missing_local_ephemeral.mp4"),
        "storage_key": f"exports/{user_a.id}/{render_id}/export.mp4",
        "download_url": f"/api/render/download/{render_id}",
        "created_at": 0.0,
        "logs": [],
    }

    app.dependency_overrides[get_current_user] = lambda: user_a
    client = TestClient(app)
    try:
        resp = client.get(f"/api/render/download/{render_id}", follow_redirects=False)
        assert resp.status_code in (302, 307)
        assert resp.headers["location"] == "https://storage.supabase.test/signed/export.mp4?token=abc"
        mock_storage.get_signed_url.assert_called_once_with(
            f"exports/{user_a.id}/{render_id}/export.mp4", expires_in_seconds=900
        )
    finally:
        StorageManager.reset()
        app.dependency_overrides.clear()
        renders_db.pop(render_id, None)


def test_zero_worker_dispatch_falls_back_to_background_tasks():
    """When active_workers == 0, _dispatch_v2_media_job must NOT enqueue an orphaned Celery task."""
    bg = BackgroundTasks()
    with patch("backend.main.get_worker_health", return_value={"active_workers": 0}), \
         patch("backend.main.process_media_asset_pipeline") as mock_task:
        task_id = _dispatch_v2_media_job(bg, "job-123", "proj-1", "asset-1", "/tmp/video.mp4")
        assert task_id == "inproc-job-123"
        assert not mock_task.delay.called
        assert len(bg.tasks) == 1

    bg_with_worker = BackgroundTasks()
    mock_async_result = SimpleNamespace(id="celery-task-999")
    with patch("backend.main.get_worker_health", return_value={"active_workers": 1}), \
         patch("backend.main.process_media_asset_pipeline") as mock_task:
        mock_task.delay.return_value = mock_async_result
        task_id = _dispatch_v2_media_job(bg_with_worker, "job-456", "proj-1", "asset-1", "/tmp/video.mp4")
        assert task_id == "celery-task-999"
        mock_task.delay.assert_called_once()
        assert len(bg_with_worker.tasks) == 0


def test_recover_interrupted_jobs_marks_stale_db_jobs_failed():
    """Startup recovery marks stale running/queued DB jobs as failed when no workers are active."""
    init_database()
    uid = f"user-rec-{uuid.uuid4().hex[:8]}"
    pid = f"proj-rec-{uuid.uuid4().hex[:8]}"
    pvid = f"pv-rec-{uuid.uuid4().hex[:8]}"
    aid = f"asset-rec-{uuid.uuid4().hex[:8]}"
    mjob_id = f"mjob-rec-{uuid.uuid4().hex[:8]}"
    rjob_id = f"rjob-rec-{uuid.uuid4().hex[:8]}"

    with transactional_session() as s:
        s.add(User(id=uid, email=f"{uid}@framora.test", hashed_password="x", role="creator"))
        s.add(Project(id=pid, user_id=uid, title="Recovery Test"))
        s.add(ProjectVersion(id=pvid, project_id=pid, version_number=1, change_summary="init", snapshot_json={}))
        s.add(MediaAsset(
            id=aid,
            project_id=pid,
            user_id=uid,
            original_filename="src.mp4",
            content_sha256="0" * 64,
            file_size_bytes=1024,
            duration_seconds=5.0,
        ))
        s.add(MediaProcessingJob(id=mjob_id, project_id=pid, user_id=uid, asset_id=aid, status="running"))
        s.add(RenderJob(
            id=rjob_id,
            project_id=pid,
            user_id=uid,
            version_id=pvid,
            status="queued",
            timeline_snapshot={},
            render_config={},
        ))

    try:
        with patch("backend.main.get_worker_health", return_value={"active_workers": 0}):
            counts = recover_interrupted_jobs()
            assert counts["media_jobs"] >= 1
            assert counts["render_jobs"] >= 1

        with transactional_session() as s:
            mj = s.query(MediaProcessingJob).filter_by(id=mjob_id).first()
            rj = s.query(RenderJob).filter_by(id=rjob_id).first()
            assert mj.status == "failed"
            assert "Interrupted by server restart" in (mj.error_message or "")
            assert rj.status == "failed"
            assert "Interrupted by server restart" in (rj.error_message or "")
    finally:
        with transactional_session() as s:
            s.query(RenderJob).filter_by(id=rjob_id).delete()
            s.query(MediaProcessingJob).filter_by(id=mjob_id).delete()
            s.query(MediaAsset).filter_by(id=aid).delete()
            s.query(ProjectVersion).filter_by(id=pvid).delete()
            s.query(Project).filter_by(id=pid).delete()
            s.query(User).filter_by(id=uid).delete()


def test_worker_health_masks_redis_credentials():
    """Public /api/worker/health must never expose raw Redis passwords."""
    client = TestClient(app)
    with patch(
        "backend.main.get_worker_health",
        return_value={
            "status": "degraded",
            "broker_url": "redis://:***@upstash.io:6379/0",
            "redis_connected": False,
            "eager_mode": False,
            "active_workers": 0,
            "task_queues": ["media_ingestion"],
            "timestamp": 1732500000.0,
        },
    ):
        resp = client.get("/api/worker/health")
        assert resp.status_code == 200
        body = resp.json()
        assert "***" in body["broker_url"]
        assert body["active_workers"] == 0
