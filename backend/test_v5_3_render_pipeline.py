"""
FRAMORA V5.3 — Memory-Efficient Rendering & Persistent Export Pipeline Tests.

Covers:
1. Small 1.65 MB source video export with constrained 720p/ultrafast/threads=1 profile + timing & RSS measurement.
2. Short video re-encoding (9:16 reframing + boxblur) & audio preservation verified by ffprobe.
3. Multi-clip sequential timeline concatenation.
4. Process cancellation (cancel_active_ffmpeg_process) & interruption handling.
5. Retry after failure/interruption (DB-backed retry_count & render_config reload).
6. Download & job listing after simulated backend restart (clearing renders_db, reading PostgreSQL).
7. Cross-user download rejection (403) after restart.
8. Concurrent export rejection (429 / 409) & invalid profile rejection (400).
9. Streaming SupabaseStorageProvider.put_object (BufferedReader, no full-file RAM buffer).
10. Stream-copy fast path safety guard & 500 MB default user quota.
"""

import json
import os
import shutil
import subprocess
import time
import tracemalloc
import uuid
from types import SimpleNamespace
from unittest.mock import MagicMock, patch

import pytest
from fastapi.testclient import TestClient

from backend.auth.service import AuthService
from backend.db.init_db import init_database
from backend.db.models import Project, ProjectVersion, RenderJob, User
from backend.db.session import transactional_session
from backend.main import (
    _ACTIVE_RENDER_LOCK,
    StorageManager,
    app,
    get_current_user,
    renders_db,
)
from backend.render_engine import (
    build_filter_complex,
    can_use_stream_copy,
    cancel_active_ffmpeg_process,
    execute_ffmpeg_render,
    resolve_render_profile,
)
from backend.storage_provider import SupabaseStorageProvider

SAMPLE_MP4 = os.path.abspath("static/sample_master.mp4")


def _ffprobe_streams(path: str) -> list:
    ffprobe = shutil.which("ffprobe")
    if not ffprobe:
        return []
    out = subprocess.check_output(
        [ffprobe, "-v", "error", "-show_entries", "stream=codec_type,codec_name,width,height", "-of", "json", path],
        stderr=subprocess.STDOUT,
    )
    return json.loads(out.decode("utf-8")).get("streams", [])


def test_constrained_render_profile_and_stream_copy_guards():
    """Verify constrained mode caps to 720p@30fps ultrafast zerolatency and stream-copy refuses edits."""
    prof = resolve_render_profile("9:16", "1080x1920", 60, low_memory=True)
    assert prof["width"] == 720 and prof["height"] == 1280
    assert prof["fps"] == 30
    assert prof["preset"] == "ultrafast"
    assert prof["threads"] == "1"
    assert prof["tune"] == "zerolatency"
    assert prof["blur_downscale"] is True

    fg = build_filter_complex("9:16", "720x1280", blur_downscale=True)
    assert "scale=360:640" in fg and "boxblur=10:2" in fg

    assert can_use_stream_copy("9:16") is False
    assert can_use_stream_copy("source", has_broll=True) is False
    assert can_use_stream_copy("source", has_timeline_edits=True) is False
    assert can_use_stream_copy("source") is True


def test_real_ffmpeg_reencode_audio_and_multiclip(tmp_path):
    """Test real FFmpeg 9:16 re-encoding with audio + multi-clip sequential concat on 1.65 MB sample."""
    if not shutil.which("ffmpeg") or not os.path.exists(SAMPLE_MP4):
        pytest.skip("FFmpeg or static/sample_master.mp4 unavailable")

    out_single = str(tmp_path / "single_720p.mp4")
    tracemalloc.start()
    t0 = time.perf_counter()
    ok, msg = execute_ffmpeg_render(
        input_video=SAMPLE_MP4,
        output_path=out_single,
        start_time=0.0,
        end_time=2.5,
        aspect_ratio="9:16",
        resolution="1080x1920",
        fps=60,
        low_memory=True,
        job_id="v53-single",
    )
    elapsed_single = time.perf_counter() - t0
    _, peak_py_bytes = tracemalloc.get_traced_memory()
    tracemalloc.stop()

    assert ok, msg
    assert os.path.exists(out_single) and os.path.getsize(out_single) > 10_000
    assert peak_py_bytes < 10 * 1024 * 1024  # Python wrapper uses minimal RAM (<10 MB)
    print(f"[METRIC] single_720p_reencode: duration={elapsed_single:.2f}s, py_peak={peak_py_bytes/1024:.1f}KB, size={os.path.getsize(out_single)}B")

    streams = _ffprobe_streams(out_single)
    if streams:
        codecs = {s["codec_type"]: s for s in streams}
        assert codecs["video"]["codec_name"] == "h264"
        assert codecs["video"]["width"] == 720 and codecs["video"]["height"] == 1280
        assert "audio" in codecs and codecs["audio"]["codec_name"] == "aac"

    # Multi-clip sequential concat
    out_multi = str(tmp_path / "multi_720p.mp4")
    ok_m, msg_m = execute_ffmpeg_render(
        input_video=SAMPLE_MP4,
        output_path=out_multi,
        start_time=0.0,
        end_time=4.0,
        aspect_ratio="16:9",
        resolution="1280x720",
        fps=30,
        low_memory=True,
        job_id="v53-multi",
        timeline_clips=[
            {"source_path": SAMPLE_MP4, "start_time": 0.0, "end_time": 1.5},
            {"source_path": SAMPLE_MP4, "start_time": 2.0, "end_time": 3.5},
        ],
    )
    assert ok_m, msg_m
    assert os.path.exists(out_multi) and os.path.getsize(out_multi) > 10_000


def test_ffmpeg_process_cancellation():
    """Verify cancel_active_ffmpeg_process terminates a running subprocess cleanly."""
    import sys
    proc = subprocess.Popen([sys.executable, "-c", "import time; time.sleep(30)"])
    from backend import render_engine
    with render_engine._ACTIVE_PROCESSES_LOCK:
        render_engine._ACTIVE_FFMPEG_PROCESSES["cancel-job-1"] = proc
    try:
        assert cancel_active_ffmpeg_process("cancel-job-1") is True
        assert proc.poll() is not None
    finally:
        with render_engine._ACTIVE_PROCESSES_LOCK:
            render_engine._ACTIVE_FFMPEG_PROCESSES.pop("cancel-job-1", None)
        if proc.poll() is None:
            proc.kill()


def test_persistent_render_retry_restart_and_cross_user_isolation(tmp_path):
    """Test DB persistence across renders_db wipe (restart), retry_count increment, and 403 isolation."""
    init_database()
    uid_a = f"u-v53-a-{uuid.uuid4().hex[:6]}"
    uid_b = f"u-v53-b-{uuid.uuid4().hex[:6]}"
    pid = f"p-v53-{uuid.uuid4().hex[:6]}"
    pvid = f"pv-v53-{uuid.uuid4().hex[:6]}"
    rid = f"rnd-v53-{uuid.uuid4().hex[:6]}"

    with transactional_session() as s:
        s.add(User(id=uid_a, email=f"{uid_a}@framora.ai", hashed_password="x", role="user"))
        s.add(User(id=uid_b, email=f"{uid_b}@framora.ai", hashed_password="x", role="user"))
        s.add(Project(id=pid, user_id=uid_a, title="V53 Persist"))
        s.add(ProjectVersion(id=pvid, project_id=pid, version_number=1, change_summary="init", snapshot_json={}))
        s.add(RenderJob(
            id=rid,
            project_id=pid,
            user_id=uid_a,
            version_id=pvid,
            status="failed",
            progress_percent=80,
            current_stage="failed",
            error_message="Interrupted by server restart",
            timeline_snapshot={},
            render_config={"clip_id": "c1", "aspect_ratio": "9:16", "resolution": "720x1280", "fps": 30, "format": "mp4"},
            output_uri=f"exports/{uid_a}/{rid}/out.mp4",
            actual_size_bytes=20480,
        ))

    user_a = SimpleNamespace(id=uid_a, email=f"{uid_a}@framora.ai", role="user", is_superuser=False)
    user_b = SimpleNamespace(id=uid_b, email=f"{uid_b}@framora.ai", role="user", is_superuser=False)

    mock_storage = MagicMock()
    mock_storage.client = MagicMock()
    mock_storage.get_signed_url.return_value = "https://supabase.test/storage/v1/object/sign/framora-media/out.mp4?token=ok"
    StorageManager.set_provider(mock_storage)

    client = TestClient(app)
    try:
        # Simulate fresh backend process: renders_db is empty
        renders_db.pop(rid, None)
        app.dependency_overrides[get_current_user] = lambda: user_a

        # Retry from failed state using persisted DB render_config
        with patch("backend.main.run_render_pipeline"):
            r_ret = client.post(f"/api/render/jobs/{rid}/retry")
            assert r_ret.status_code == 200, r_ret.text
            assert r_ret.json()["status"] == "queued"

        with transactional_session() as s:
            db_r = s.get(RenderJob, rid)
            assert db_r.retry_count == 1
            db_r.status = "completed"
            db_r.progress_percent = 100
            db_r.current_stage = "completed"

        # Wipe renders_db again to simulate another restart before listing & downloading
        renders_db.pop(rid, None)
        r_list = client.get("/api/render/jobs")
        assert r_list.status_code == 200
        assert any(j["job_id"] == rid and j["status"] == "completed" for j in r_list.json())

        r_dl = client.get(f"/api/render/download/{rid}", follow_redirects=False)
        assert r_dl.status_code == 307
        assert "object/sign/framora-media" in r_dl.headers["location"]

        # Cross-user download & job access must be 403
        renders_db.pop(rid, None)
        app.dependency_overrides[get_current_user] = lambda: user_b
        assert client.get(f"/api/render/jobs/{rid}").status_code == 403
        assert client.get(f"/api/render/download/{rid}", follow_redirects=False).status_code == 403
    finally:
        StorageManager.reset()
        app.dependency_overrides.clear()
        renders_db.pop(rid, None)
        with transactional_session() as s:
            s.query(RenderJob).filter_by(id=rid).delete()
            s.query(ProjectVersion).filter_by(id=pvid).delete()
            s.query(Project).filter_by(id=pid).delete()
            s.query(User).filter(User.id.in_([uid_a, uid_b])).delete()


def test_concurrent_export_and_invalid_profile_rejection():
    """Reject invalid profiles (400), duplicate active user renders (409), and busy lock (429)."""
    user_a = SimpleNamespace(id="u-conc-a", email="conc@framora.ai", role="user", is_superuser=False)
    app.dependency_overrides[get_current_user] = lambda: user_a
    client = TestClient(app)
    try:
        # Invalid profile
        r_bad = client.post(
            "/api/render/export",
            json={"clip_id": "c1", "aspect_ratio": "21:9", "resolution": "720x1280", "fps": 30},
        )
        assert r_bad.status_code == 400

        # Active user render conflict (409)
        renders_db["rnd-active-1"] = {"job_id": "rnd-active-1", "user_id": user_a.id, "status": "processing"}
        r_dup = client.post(
            "/api/render/export",
            json={"clip_id": "c1", "aspect_ratio": "9:16", "resolution": "720x1280", "fps": 30},
        )
        assert r_dup.status_code == 409
        renders_db.pop("rnd-active-1", None)

        # Process-wide heavy render lock busy (429)
        assert _ACTIVE_RENDER_LOCK.acquire(blocking=False)
        try:
            r_busy = client.post(
                "/api/render/export",
                json={"clip_id": "c1", "aspect_ratio": "9:16", "resolution": "720x1280", "fps": 30},
            )
            assert r_busy.status_code == 429
        finally:
            _ACTIVE_RENDER_LOCK.release()
    finally:
        app.dependency_overrides.clear()
        renders_db.pop("rnd-active-1", None)


def test_supabase_put_object_streams_file_handle(tmp_path):
    """SupabaseStorageProvider.put_object must pass a BufferedReader stream, not read_bytes()."""
    sample = tmp_path / "export.mp4"
    sample.write_bytes(b"\x00\x00\x00\x18ftypmp42STREAM_TEST")

    prov = SupabaseStorageProvider.__new__(SupabaseStorageProvider)
    prov.bucket_name = "framora-media"
    prov.client = MagicMock()
    bucket_mock = prov.client.storage.from_.return_value
    captured_types = []

    def fake_upload(path, file, file_options):
        captured_types.append(type(file).__name__)
        assert hasattr(file, "read"), "Expected streaming file-like object"
        return {"Key": path}

    bucket_mock.upload.side_effect = fake_upload
    res = prov.put_object("exports/u1/r1/export.mp4", str(sample), content_type="video/mp4")
    assert res["size"] == os.path.getsize(sample)
    assert captured_types == ["BufferedReader"]


def test_new_user_default_quota_is_500mb():
    """New users registered via AuthService must receive 500 MB quota by default."""
    init_database()
    email = f"quota500_{uuid.uuid4().hex[:8]}@framora.ai"
    with transactional_session() as s:
        u = AuthService.register_user(s, email=email, password="StrongPassword123!")
        assert u.storage_quota_bytes == 500 * 1024 * 1024
        uid = u.id
    with transactional_session() as s:
        s.query(User).filter_by(id=uid).delete()
