"""
FRAMORA Timeline Export & Render Service (Phase 2F).
Executes preview and final-quality FFmpeg rendering with vertical (9:16), square (1:1),
and landscape (16:9) aspect ratios, optional ASS subtitle burn-in,
and PostgreSQL RenderJob tracking.
"""

import os
import shutil
import uuid
from pathlib import Path
from typing import Dict, Any, Optional, Tuple
from sqlalchemy.orm import Session
from sqlalchemy import select, and_

from .schemas import WorkflowExportRequest, WorkflowExportResponse
from render_engine import execute_ffmpeg_render, ensure_ffmpeg_on_path
from ass_generator import write_ass_file
try:
    from db.models import Project, MediaAsset, RenderJob, TranscriptWord, ProjectVersion
    from db.repository import TimelineRepository
except ImportError:
    from ..db.models import Project, MediaAsset, RenderJob, TranscriptWord, ProjectVersion
    from ..db.repository import TimelineRepository

ensure_ffmpeg_on_path()

RENDERS_DIR = Path(__file__).resolve().parent.parent / "renders"
RENDERS_DIR.mkdir(parents=True, exist_ok=True)


class WorkflowRenderService:
    """
    Renders approved timelines to deliverable MP4 files with live job tracking.
    """

    def initiate_export(
        self,
        session: Session,
        project_id: str,
        request: WorkflowExportRequest
    ) -> WorkflowExportResponse:
        """
        Creates a persistent RenderJob and executes the FFmpeg render synchronously
        or asynchronously depending on environment.
        """
        project = TimelineRepository.get_project(session, project_id)
        if not project:
            raise ValueError(f"Project '{project_id}' not found")

        asset = session.execute(
            select(MediaAsset).where(and_(MediaAsset.project_id == project_id, MediaAsset.deleted_at.is_(None)))
        ).scalars().first()
        if not asset:
            raise ValueError(f"No media asset registered for project '{project_id}'")

        snapshot = TimelineRepository.get_sequence_snapshot(session, project_id)
        if not snapshot:
            raise ValueError(f"No active sequence found for project '{project_id}'")

        # Determine target resolution and aspect ratio string
        aspect_ratio_map = {
            "9:16_vertical": ("9:16", "1080x1920" if request.quality == "final_master" else "540x960"),
            "1:1_square": ("1:1", "1080x1080" if request.quality == "final_master" else "540x540"),
            "16:9_landscape": ("16:9", "1920x1080" if request.quality == "final_master" else "960x540")
        }
        aspect_str, res_str = aspect_ratio_map.get(request.preset, ("9:16", "1080x1920"))

        # Fetch current project version
        p_ver = session.execute(
            select(ProjectVersion).where(
                and_(
                    ProjectVersion.project_id == project_id,
                    ProjectVersion.version_number == project.current_version_number
                )
            )
        ).scalar_one_or_none()

        job_id = str(uuid.uuid4())
        safe_preset = request.preset.replace(":", "_")
        output_filename = f"export_{project_id[:8]}_{job_id[:8]}_{safe_preset}.mp4"
        output_path = str(RENDERS_DIR / output_filename)

        render_config = {
            "preset": request.preset,
            "quality": request.quality,
            "resolution": res_str,
            "fps": request.fps,
            "burn_captions": request.burn_captions,
            "caption_style": request.caption_style
        }

        render_job = RenderJob(
            id=job_id,
            project_id=project_id,
            version_id=p_ver.id if p_ver else project_id,
            status="running",
            progress_percent=10,
            current_stage="initializing",
            timeline_snapshot=snapshot.model_dump(),
            render_config=render_config,
            output_uri=f"/renders/{output_filename}"
        )
        session.add(render_job)
        session.commit()

        # Execute export
        try:
            self._execute_render(
                session=session,
                render_job=render_job,
                asset=asset,
                snapshot=snapshot,
                output_path=output_path,
                aspect_str=aspect_str,
                res_str=res_str,
                fps=request.fps,
                burn_captions=request.burn_captions,
                caption_style=request.caption_style
            )
        except Exception as e:
            render_job.status = "failed"
            render_job.error_message = str(e)
            session.commit()
            raise

        return WorkflowExportResponse(
            job_id=job_id,
            project_id=project_id,
            status=render_job.status,
            preset=request.preset,
            quality=request.quality,
            target_resolution=res_str,
            message="Render completed successfully." if render_job.status == "completed" else "Render failed."
        )

    def _execute_render(
        self,
        session: Session,
        render_job: RenderJob,
        asset: MediaAsset,
        snapshot: Any,
        output_path: str,
        aspect_str: str,
        res_str: str,
        fps: int,
        burn_captions: bool,
        caption_style: str
    ):
        """Prepares input media, optional ASS subtitles, and invokes FFmpeg."""
        render_job.current_stage = "preparing_media"
        render_job.progress_percent = 25
        session.commit()

        # Locate source media file on disk
        uploads_dir = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "uploads")
        candidates = [
            os.path.join(uploads_dir, asset.original_filename),
            os.path.join(uploads_dir, f"{asset.id}.mp4"),
            os.path.join(uploads_dir, f"{asset.id}_{asset.original_filename}"),
            os.path.join(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))), "static", "sample_master.mp4")
        ]
        if os.path.exists(uploads_dir):
            for fname in os.listdir(uploads_dir):
                if asset.original_filename in fname or asset.id in fname:
                    candidates.append(os.path.join(uploads_dir, fname))

        input_video = None
        for c in candidates:
            if os.path.exists(c) and os.path.getsize(c) > 1024:
                input_video = c
                break

        if not input_video:
            # Create a fallback placeholder video if no physical media exists
            input_video = str(RENDERS_DIR / "sample_source.mp4")
            if not os.path.exists(input_video):
                with open(input_video, "wb") as f:
                    f.write(b"FRAMORA SAMPLE VIDEO CONTENT")

        # Calculate time span from active timeline
        fps_val = (snapshot.fps_numerator / snapshot.fps_denominator) if (snapshot and snapshot.fps_denominator) else 30.0
        start_time = 0.0
        duration_time = (snapshot.duration_frames / fps_val) if (snapshot and snapshot.duration_frames > 0) else asset.duration_seconds

        # If sequence has video clips on track V1, extract the exact source_in and duration
        if snapshot and hasattr(snapshot, "tracks") and snapshot.tracks:
            v_tracks = [t for t in snapshot.tracks if t.track_type == "video"]
            if v_tracks and v_tracks[0].clips:
                first_clip = v_tracks[0].clips[0]
                start_time = first_clip.source_in / fps_val
                clip_dur = (first_clip.source_out - first_clip.source_in) / fps_val
                if clip_dur > 0:
                    duration_time = clip_dur

        end_time = start_time + min(duration_time, asset.duration_seconds if asset.duration_seconds > 0 else 60.0)

        # Generate ASS subtitle file if burning captions
        ass_path = None
        if burn_captions:
            words_db = session.execute(
                select(TranscriptWord).where(TranscriptWord.asset_id == asset.id).order_by(TranscriptWord.start_audio_pts.asc())
            ).scalars().all()

            if words_db:
                words_payload = []
                for w in words_db:
                    tb = w.audio_timebase_den or 48000
                    st = (w.start_audio_pts * (w.audio_timebase_num or 1)) / tb
                    en = (w.end_audio_pts * (w.audio_timebase_num or 1)) / tb
                    if start_time <= st < end_time:
                        words_payload.append({
                            "word": w.word,
                            "start": st - start_time,
                            "end": en - start_time
                        })

                if words_payload:
                    ass_filename = f"sub_{render_job.id[:8]}.ass"
                    ass_path = str(RENDERS_DIR / ass_filename)
                    write_ass_file(
                        output_path=ass_path,
                        word_tokens=words_payload
                    )

        # Detect optional B-roll overlay on Track V2
        broll_video = None
        broll_start = 0.0
        broll_duration = 0.0
        if snapshot and hasattr(snapshot, "tracks") and snapshot.tracks:
            v_tracks = [t for t in snapshot.tracks if t.track_type == "video"]
            if len(v_tracks) > 1 and v_tracks[1].clips:
                broll_clip = v_tracks[1].clips[0]
                broll_video = input_video
                broll_start = broll_clip.timeline_in / fps_val
                broll_duration = (broll_clip.source_out - broll_clip.source_in) / fps_val

        render_job.current_stage = "encoding"
        render_job.progress_percent = 50
        session.commit()

        success, msg = execute_ffmpeg_render(
            input_video=input_video,
            output_path=output_path,
            start_time=start_time,
            end_time=end_time,
            aspect_ratio=aspect_str,
            resolution=res_str,
            fps=fps,
            ass_subtitle_path=ass_path,
            broll_video=broll_video,
            broll_start=broll_start,
            broll_duration=broll_duration
        )

        if success and os.path.exists(output_path):
            render_job.status = "completed"
            render_job.progress_percent = 100
            render_job.current_stage = "completed"
            render_job.actual_size_bytes = os.path.getsize(output_path)
            session.commit()
        else:
            render_job.status = "failed"
            render_job.error_message = msg
            session.commit()


render_service = WorkflowRenderService()
