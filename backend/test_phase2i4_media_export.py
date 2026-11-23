"""
Unit and Integration Tests for FRAMORA Phase 2I.4:
Unified Media Library, Project Referential Integrity, Safe Deletion,
and Professional Export Center Lifecycle.
"""

import pytest
import uuid
from fastapi import HTTPException
from db.session import transactional_session, get_session
from db.models import User, Project, MediaAsset, RenderJob, Sequence, Track, Clip
from auth.service import AuthService
from db.repository import TimelineRepository, MediaAssetRepository, RenderJobRepository
from main import (
    list_user_media_library,
    get_user_media_asset_detail,
    delete_user_media_asset,
    get_user_media_metrics,
    list_user_exports,
    retry_export_job,
    cancel_export_job
)


@pytest.fixture
def user_a():
    unique = uuid.uuid4().hex[:8]
    email = f"media_user_a_{unique}@framora.io"
    with transactional_session() as session:
        user = AuthService.register_user(
            session=session,
            email=email,
            password="StrongPassword123!",
            full_name=f"Creator A {unique}"
        )
        user_id = user.id
    session = get_session()
    return session.get(User, user_id)


@pytest.fixture
def user_b():
    unique = uuid.uuid4().hex[:8]
    email = f"media_user_b_{unique}@framora.io"
    with transactional_session() as session:
        user = AuthService.register_user(
            session=session,
            email=email,
            password="StrongPassword123!",
            full_name=f"Creator B {unique}"
        )
        user_id = user.id
    session = get_session()
    return session.get(User, user_id)


def test_user_media_listing_and_filtering(user_a, user_b):
    """Verify listing, multi-type filtering, search, and tenant isolation."""
    with transactional_session() as session:
        # Create a project for user_a
        proj_a = TimelineRepository.create_project(session, title="Project Alpha", user_id=user_a.id)
        proj_b = TimelineRepository.create_project(session, title="Project Beta", user_id=user_b.id)

        # Asset 1: Video
        v_asset = MediaAssetRepository.create_media_asset(
            session=session,
            project_id=proj_a.id,
            original_filename="cinematic_intro.mp4",
            content_sha256="a" * 64,
            file_size_bytes=25 * 1024 * 1024,
            duration_seconds=45.0,
            width=1920,
            height=1080,
            user_id=user_a.id
        )

        # Asset 2: Audio
        a_asset = MediaAssetRepository.create_media_asset(
            session=session,
            project_id=proj_a.id,
            original_filename="voiceover_narration.mp3",
            content_sha256="b" * 64,
            file_size_bytes=5 * 1024 * 1024,
            duration_seconds=120.0,
            width=0,
            height=0,
            user_id=user_a.id
        )

        # Asset 3: Image
        i_asset = MediaAssetRepository.create_media_asset(
            session=session,
            project_id=proj_a.id,
            original_filename="backdrop_cover.png",
            content_sha256="c" * 64,
            file_size_bytes=2 * 1024 * 1024,
            duration_seconds=0.0,
            width=1920,
            height=1080,
            user_id=user_a.id
        )

        # User B asset
        b_asset = MediaAssetRepository.create_media_asset(
            session=session,
            project_id=proj_b.id,
            original_filename="user_b_exclusive.mp4",
            content_sha256="d" * 64,
            file_size_bytes=10 * 1024 * 1024,
            duration_seconds=30.0,
            width=1920,
            height=1080,
            user_id=user_b.id
        )

    # 1. User A lists all assets
    all_a = list_user_media_library(current_user=user_a)
    assert len(all_a) >= 3
    a_filenames = [x.original_filename for x in all_a]
    assert "cinematic_intro.mp4" in a_filenames
    assert "voiceover_narration.mp3" in a_filenames
    assert "backdrop_cover.png" in a_filenames
    # Strict isolation: User B's asset must NOT be present
    assert "user_b_exclusive.mp4" not in a_filenames

    # 2. Filter by video
    video_only = list_user_media_library(media_type="video", current_user=user_a)
    video_names = [x.original_filename for x in video_only]
    assert "cinematic_intro.mp4" in video_names
    assert "voiceover_narration.mp3" not in video_names
    assert "backdrop_cover.png" not in video_names

    # 3. Filter by audio
    audio_only = list_user_media_library(media_type="audio", current_user=user_a)
    audio_names = [x.original_filename for x in audio_only]
    assert "voiceover_narration.mp3" in audio_names
    assert "cinematic_intro.mp4" not in audio_names

    # 4. Filter by image
    image_only = list_user_media_library(media_type="image", current_user=user_a)
    image_names = [x.original_filename for x in image_only]
    assert "backdrop_cover.png" in image_names
    assert "cinematic_intro.mp4" not in image_names

    # 5. Search by query
    searched = list_user_media_library(search="intro", current_user=user_a)
    assert len(searched) == 1
    assert searched[0].original_filename == "cinematic_intro.mp4"

    # 6. Sorting by filename asc
    sorted_asc = list_user_media_library(sort_by="original_filename", sort_dir="asc", current_user=user_a)
    asc_names = [x.original_filename for x in sorted_asc]
    assert asc_names == sorted(asc_names)


def test_referencing_projects_and_safe_delete_guard(user_a):
    """Verify that assets referenced by active timeline clips cannot be deleted without force=True."""
    with transactional_session() as session:
        proj = TimelineRepository.create_project(session, title="Commercial Edit", user_id=user_a.id)
        asset = MediaAssetRepository.create_media_asset(
            session=session,
            project_id=proj.id,
            original_filename="hero_shot.mp4",
            content_sha256="e" * 64,
            file_size_bytes=50 * 1024 * 1024,
            duration_seconds=60.0,
            user_id=user_a.id
        )
        asset_id = asset.id

        # Attach to timeline sequence
        seq = session.query(Sequence).filter(Sequence.project_id == proj.id).first()
        track = seq.tracks[0] if seq.tracks else Track(
            id=str(uuid.uuid4()),
            sequence_id=seq.id,
            track_identifier="V1",
            track_type="exclusive_video",
            z_index=0
        )
        if not seq.tracks:
            session.add(track)
            session.flush()

        clip = Clip(
            id=str(uuid.uuid4()),
            track_id=track.id,
            asset_id=asset_id,
            name="Hero Clip",
            timeline_start_frame=0,
            timeline_duration_frames=150,
            source_in_pts=0,
            source_out_pts=450000,
            source_stream_timebase_num=1,
            source_stream_timebase_den=90000
        )
        session.add(clip)

    # Inspect asset details: must list Commercial Edit as referencing project
    detail = get_user_media_asset_detail(asset_id=asset_id, current_user=user_a)
    assert len(detail.referencing_projects) == 1
    assert detail.referencing_projects[0]["project_name"] == "Commercial Edit"
    assert detail.referencing_projects[0]["clip_count"] == 1

    # Attempt safe deletion without force -> Must raise HTTP 409 Conflict
    with pytest.raises(HTTPException) as excinfo:
        delete_user_media_asset(asset_id=asset_id, force=False, current_user=user_a)
    assert excinfo.value.status_code == 409
    assert "referencing_projects" in excinfo.value.detail

    # Now delete with explicit force=True -> Must succeed
    result = delete_user_media_asset(asset_id=asset_id, force=True, current_user=user_a)
    assert result["status"] == "deleted"

    # Verifying asset is soft deleted
    with pytest.raises(HTTPException) as excinfo_404:
        get_user_media_asset_detail(asset_id=asset_id, current_user=user_a)
    assert excinfo_404.value.status_code == 404


def test_storage_metrics_telemetry(user_a):
    """Verify authoritative user storage metrics and quota calculation."""
    with transactional_session() as session:
        proj = TimelineRepository.create_project(session, title="Telemetry Test", user_id=user_a.id)
        MediaAssetRepository.create_media_asset(
            session=session,
            project_id=proj.id,
            original_filename="large_asset.mp4",
            content_sha256="f" * 64,
            file_size_bytes=100 * 1024 * 1024,  # 100 MB
            duration_seconds=30.0,
            user_id=user_a.id
        )

    metrics = get_user_media_metrics(current_user=user_a)
    assert metrics.quota_bytes == 5368709120  # 5 GB
    assert metrics.asset_count >= 1
    assert metrics.asset_storage_bytes >= 100 * 1024 * 1024
    assert metrics.available_bytes > 0
    assert metrics.usage_percent > 0.0


def test_export_center_listing_and_lifecycle(user_a, user_b):
    """Verify render job listing, telemetry, tenant isolation, retry and cancellation."""
    from main import submit_render_export, RenderExportRequest

    class DummyBackgroundTask:
        def __init__(self):
            self.tasks = []
        def add_task(self, func, *args, **kwargs):
            self.tasks.append((func, args, kwargs))

    bg = DummyBackgroundTask()

    with transactional_session() as session:
        proj_a = TimelineRepository.create_project(session, title="Render Project A", user_id=user_a.id)
        proj_b = TimelineRepository.create_project(session, title="Render Project B", user_id=user_b.id)
        proj_a_id = proj_a.id
        proj_b_id = proj_b.id

    # User A submits a render job
    req_a = RenderExportRequest(
        clip_id="clip-test-1",
        project_id=proj_a_id,
        clip_title="Master Cut A",
        aspect_ratio="9:16",
        resolution="1080x1920",
        fps=60,
        format="mp4",
        duration=22.0
    )
    job_res_a = submit_render_export(req=req_a, background_tasks=bg, current_user=user_a)
    job_a_id = job_res_a.job_id

    # User B submits a render job
    req_b = RenderExportRequest(
        clip_id="clip-test-2",
        project_id=proj_b_id,
        clip_title="Master Cut B",
        aspect_ratio="16:9",
        resolution="1920x1080",
        fps=30,
        format="mp4",
        duration=15.0
    )
    job_res_b = submit_render_export(req=req_b, background_tasks=bg, current_user=user_b)
    job_b_id = job_res_b.job_id

    # 1. User A lists exports
    exports_a = list_user_exports(current_user=user_a)
    job_ids_a = [e.job_id for e in exports_a]
    assert job_a_id in job_ids_a
    assert job_b_id not in job_ids_a  # Tenant isolation

    target_export = next(e for e in exports_a if e.job_id == job_a_id)
    assert target_export.aspect_ratio == "9:16"
    assert target_export.resolution == "1080x1920"
    assert target_export.fps == 60
    assert target_export.duration == 22.0

    # 2. Cancel export job
    cancel_res = cancel_export_job(job_id=job_a_id, current_user=user_a)
    assert cancel_res["status"] == "cancelled"

    # Verify status changed in exports list
    exports_after_cancel = list_user_exports(current_user=user_a)
    cancelled_job = next(e for e in exports_after_cancel if e.job_id == job_a_id)
    assert cancelled_job.status == "cancelled"

    # 3. Retry export job
    retry_res = retry_export_job(job_id=job_a_id, background_tasks=bg, current_user=user_a)
    assert retry_res.status == "queued"
    assert retry_res.progress == 0


def test_user_ownership_isolation_on_delete_and_detail(user_a, user_b):
    """Verify that User B cannot read or delete User A's media asset."""
    with transactional_session() as session:
        proj = TimelineRepository.create_project(session, title="Private Project", user_id=user_a.id)
        asset = MediaAssetRepository.create_media_asset(
            session=session,
            project_id=proj.id,
            original_filename="confidential.mp4",
            content_sha256="9" * 64,
            file_size_bytes=10 * 1024 * 1024,
            duration_seconds=10.0,
            user_id=user_a.id
        )
        asset_id = asset.id

    # User B attempts to access detail of User A's asset -> 403 Forbidden
    with pytest.raises(HTTPException) as excinfo_detail:
        get_user_media_asset_detail(asset_id=asset_id, current_user=user_b)
    assert excinfo_detail.value.status_code == 403

    # User B attempts to delete User A's asset -> 403 Forbidden
    with pytest.raises(HTTPException) as excinfo_delete:
        delete_user_media_asset(asset_id=asset_id, current_user=user_b)
    assert excinfo_delete.value.status_code == 403
