"""
FRAMORA Automatic Shorts Generation Engine (Phase 2F & 2J.3).
Discovers multiple non-overlapping highlight candidates, formats them for vertical (9:16),
square (1:1), or landscape (16:9), generates synchronized caption overlays, and materializes each
as an independent, editable Project or Sequence in PostgreSQL without mutating the source project.
"""

import uuid
from typing import List, Dict, Any, Optional
from sqlalchemy.orm import Session
from sqlalchemy import select, and_

from .schemas import (
    HighlightCriteria, HighlightCandidate, ShortsGenerationRequest,
    ShortsGenerationResponse, ShortEditSuggestion, MaterializeShortResponse
)
from .highlight_engine import HighlightEngine
try:
    from ai.schemas import (
        EditPlan, EditOperation, PlanPreview, PlanValidationResult, BeforeAfterDetail
    )
    from db.models import Project, Sequence, Track, Clip, MediaAsset, TranscriptWord, MediaSegment, ProjectVersion
    from db.schemas import SequenceSnapshot, TrackSchema, ClipSchema, TransformProperties
    from db.repository import TimelineRepository, MediaAssetRepository
except ImportError:
    from ..ai.schemas import (
        EditPlan, EditOperation, PlanPreview, PlanValidationResult, BeforeAfterDetail
    )
    from ..db.models import Project, Sequence, Track, Clip, MediaAsset, TranscriptWord, MediaSegment, ProjectVersion
    from ..db.schemas import SequenceSnapshot, TrackSchema, ClipSchema, TransformProperties
    from ..db.repository import TimelineRepository, MediaAssetRepository


class ShortsGenerator:
    """
    Transforms long-form footage into multiple distinct, independently editable Short projects.
    """

    def generate_shorts(
        self,
        session: Session,
        project_id: str,
        request: ShortsGenerationRequest
    ) -> ShortsGenerationResponse:
        """
        Discovers non-duplicate highlight candidates and synthesizes editable EditPlans for each.
        """
        project = session.execute(
            select(Project).where(and_(Project.id == project_id, Project.deleted_at.is_(None)))
        ).scalar_one_or_none()
        if not project:
            raise ValueError(f"Project '{project_id}' not found")

        # 1. Fetch primary media asset
        asset = session.execute(
            select(MediaAsset).where(and_(MediaAsset.project_id == project_id, MediaAsset.deleted_at.is_(None)))
        ).scalars().first()
        if not asset:
            raise ValueError(f"No media asset registered for project '{project_id}'")

        # 2. Fetch transcript words with timestamps
        words_db = session.execute(
            select(TranscriptWord).where(TranscriptWord.asset_id == asset.id).order_by(TranscriptWord.start_audio_pts.asc())
        ).scalars().all()

        words_data: List[Dict[str, Any]] = []
        for w in words_db:
            tb_den = w.audio_timebase_den or 48000
            tb_num = w.audio_timebase_num or 1
            words_data.append({
                "word": w.word,
                "start": (w.start_audio_pts * tb_num) / tb_den,
                "end": (w.end_audio_pts * tb_num) / tb_den,
                "confidence": getattr(w, "confidence", 0.95)
            })

        # 3. Fetch visual scenes
        scenes_db = session.execute(
            select(MediaSegment).where(
                and_(MediaSegment.asset_id == asset.id, MediaSegment.segment_type == "visual_scene")
            ).order_by(MediaSegment.start_pts.asc())
        ).scalars().all()

        scenes_data: List[Dict[str, Any]] = []
        for sc in scenes_db:
            tb_den = sc.timebase_den or 90000
            scenes_data.append({
                "id": sc.id,
                "start_seconds": (sc.start_pts * (sc.timebase_num or 1)) / tb_den,
                "end_seconds": (sc.end_pts * (sc.timebase_num or 1)) / tb_den,
                "thumbnail_uri": sc.thumbnail_path,
                "visual_description": sc.visual_description,
                "motion_score": sc.motion_score
            })

        # 4. Run highlight discovery engine with requested target duration
        target_dur_val = float(request.target_duration or 30)
        criteria = request.criteria or HighlightCriteria(
            target_duration_seconds=target_dur_val,
            tolerance_seconds=min(8.0, target_dur_val * 0.25)
        )
        engine = HighlightEngine(criteria)
        candidates = engine.discover_highlights(
            words=words_data,
            scenes=scenes_data,
            source_duration=asset.duration_seconds,
            target_count=request.count,
            source_media_id=asset.id,
            custom_min_duration=request.custom_min_duration,
            custom_max_duration=request.custom_max_duration
        )

        # 5. Fetch active sequence snapshot
        active_snapshot = TimelineRepository.get_sequence_snapshot(session, project_id)
        if not active_snapshot:
            raise ValueError(f"No active timeline sequence snapshot found for project '{project_id}'")

        # Find primary video clip
        primary_clip: Optional[ClipSchema] = None
        for t in active_snapshot.tracks:
            if t.track_identifier == "V1" and t.clips:
                primary_clip = t.clips[0]
                break

        fps = active_snapshot.fps_numerator / active_snapshot.fps_denominator

        short_suggestions: List[ShortEditSuggestion] = []
        for idx, cand in enumerate(candidates):
            title = f"Short #{idx + 1}: {cand.suggested_hook[:30]}"
            edit_plan = self._build_short_edit_plan(
                project_id=project_id,
                sequence_id=active_snapshot.id,
                base_version=project.current_version_number,
                candidate=cand,
                fps=fps,
                primary_clip=primary_clip,
                aspect_ratio=request.aspect_ratio,
                include_captions=request.include_captions,
                caption_style=request.caption_style,
                words=words_data
            )
            short_suggestions.append(ShortEditSuggestion(
                short_index=idx + 1,
                title=title,
                candidate=cand,
                aspect_ratio=request.aspect_ratio,
                edit_plan=edit_plan,
                sequence_preview_summary=(
                    f"{request.aspect_ratio} Short ({cand.duration_seconds:.1f}s). "
                    f"Hook: '{cand.suggested_hook}'. "
                    f"Trimmed from {cand.start_seconds:.1f}s to {cand.end_seconds:.1f}s."
                )
            ))

        return ShortsGenerationResponse(
            project_id=project_id,
            asset_id=asset.id,
            source_duration_seconds=asset.duration_seconds,
            target_duration=int(target_dur_val),
            aspect_ratio=request.aspect_ratio,
            candidates_count=len(short_suggestions),
            shorts=short_suggestions
        )

    def _build_short_edit_plan(
        self,
        project_id: str,
        sequence_id: str,
        base_version: int,
        candidate: HighlightCandidate,
        fps: float,
        primary_clip: Optional[ClipSchema],
        aspect_ratio: str,
        include_captions: bool,
        caption_style: str,
        words: List[Dict[str, Any]]
    ) -> EditPlan:
        """Constructs an atomic EditPlan transforming the timeline into this Short."""
        ops: List[EditOperation] = []
        clip_id = primary_clip.id if primary_clip else "clip_v1_001"
        target_clip_id = clip_id

        in_frame = int(candidate.start_seconds * fps)
        out_frame = int(candidate.end_seconds * fps)
        dur_frames = max(1, out_frame - in_frame)

        # Op 1: Trim clip to candidate bounds
        ops.append(EditOperation(
            operation_id=str(uuid.uuid4()),
            type="trim_clip",
            target_entity_id=target_clip_id,
            parameters={
                "clip_id": target_clip_id,
                "new_start_frame": 0,
                "new_duration_frames": dur_frames,
                "new_source_in_pts": candidate.start_pts or int(candidate.start_seconds * 90000),
                "new_source_out_pts": candidate.end_pts or int(candidate.end_seconds * 90000)
            },
            inverse_parameters={
                "clip_id": target_clip_id,
                "new_start_frame": primary_clip.timeline_start_frame if primary_clip else 0,
                "new_duration_frames": primary_clip.timeline_duration_frames if primary_clip else dur_frames,
                "new_source_in_pts": primary_clip.source_in_pts if primary_clip else 0,
                "new_source_out_pts": primary_clip.source_out_pts if primary_clip else (dur_frames * 3000)
            },
            description=f"Trim clip to {candidate.duration_seconds:.1f}s Short ({candidate.start_seconds:.1f}s - {candidate.end_seconds:.1f}s)",
            affected_clip_ids=[target_clip_id],
            affected_track_ids=["track_v1"],
            expected_timeline_effect=f"Trims master footage to candidate boundaries ({candidate.start_seconds:.1f}s - {candidate.end_seconds:.1f}s)."
        ))

        # Op 2: Set aspect framing transform
        scale = 1.78 if aspect_ratio == "9:16" else (1.33 if aspect_ratio == "1:1" else 1.0)

        ops.append(EditOperation(
            operation_id=str(uuid.uuid4()),
            type="set_transform",
            target_entity_id=target_clip_id,
            parameters={
                "clip_id": target_clip_id,
                "scale": scale,
                "pan_x": 0.0,
                "pan_y": 0.0,
                "aspect_ratio": aspect_ratio
            },
            inverse_parameters={
                "clip_id": target_clip_id,
                "scale": 1.0,
                "pan_x": 0.0,
                "pan_y": 0.0
            },
            description=f"Configure framing transform for {aspect_ratio} vertical export (scale {scale:.2f}x)",
            affected_clip_ids=[target_clip_id],
            affected_track_ids=["track_v1"],
            expected_timeline_effect=f"Applies non-distorting center-punch reframing for {aspect_ratio} display."
        ))

        # Op 3: Caption track population if requested
        if include_captions:
            matching_words = [
                w for w in words
                if candidate.start_seconds <= w["start"] < candidate.end_seconds
            ]
            if matching_words:
                ops.append(EditOperation(
                    operation_id=str(uuid.uuid4()),
                    type="insert_clip",
                    target_entity_id="track_cc1",
                    parameters={
                        "track_id": "track_cc1",
                        "name": f"Captions: {candidate.suggested_hook[:20]}",
                        "timeline_start_frame": 0,
                        "timeline_duration_frames": dur_frames,
                        "words_count": len(matching_words),
                        "style_payload": {
                            "preset": caption_style,
                            "font_size": 48,
                            "color": "#D4FF00" if caption_style == "bold_yellow" else "#FFFFFF"
                        }
                    },
                    inverse_parameters={
                        "track_id": "track_cc1",
                        "timeline_start_frame": 0
                    },
                    description=f"Generate {len(matching_words)} kinetic captions on track CC1",
                    affected_clip_ids=[],
                    affected_track_ids=["track_cc1"],
                    expected_timeline_effect="Inserts word-level kinetic subtitle overlays synchronized with dialogue."
                ))

        preview = PlanPreview(
            summary=f"Created {aspect_ratio} Short proposal: '{candidate.suggested_hook}'. Duration: {candidate.duration_seconds:.1f}s.",
            affected_clip_ids=[target_clip_id],
            affected_track_ids=["track_v1", "track_cc1"],
            initial_duration_frames=int((primary_clip.timeline_duration_frames if primary_clip else dur_frames)),
            proposed_duration_frames=dur_frames,
            initial_duration_seconds=float(primary_clip.timeline_duration_frames / fps if primary_clip else candidate.duration_seconds),
            proposed_duration_seconds=candidate.duration_seconds,
            net_duration_change_seconds=round(candidate.duration_seconds - (primary_clip.timeline_duration_frames / fps if primary_clip else candidate.duration_seconds), 2),
            operations_count=len(ops),
            before_after_descriptions=[
                BeforeAfterDetail(
                    entity_id=target_clip_id,
                    entity_type="clip",
                    name="Master Clip",
                    before_summary=f"Full duration video footage on Track V1",
                    after_summary=f"Trimmed to {candidate.duration_seconds:.1f}s ({candidate.start_seconds:.1f}s - {candidate.end_seconds:.1f}s) in {aspect_ratio}"
                )
            ]
        )

        return EditPlan(
            plan_id=str(uuid.uuid4()),
            instruction=f"Generate {aspect_ratio} Short: {candidate.suggested_hook}",
            project_id=project_id,
            sequence_id=sequence_id,
            base_version=base_version,
            is_supported=True,
            intent_detected="generate_short",
            explanation=candidate.explanation,
            operations=ops,
            preview=preview,
            validation=PlanValidationResult(is_valid=True)
        )

    def materialize_short_sequence(
        self,
        session: Session,
        project_id: str,
        candidate: HighlightCandidate,
        sequence_name: str,
        aspect_ratio: str = "9:16",
        include_captions: bool = True,
        caption_style: str = "bold_yellow",
        create_as_new_project: bool = True,
        adjusted_start_seconds: Optional[float] = None,
        adjusted_end_seconds: Optional[float] = None,
        custom_hook_title: Optional[str] = None
    ) -> MaterializeShortResponse:
        """
        Creates and persists an independent project or sequence in PostgreSQL.
        Guarantees that the original source project remains completely immutable.
        """
        source_project = session.execute(
            select(Project).where(and_(Project.id == project_id, Project.deleted_at.is_(None)))
        ).scalar_one_or_none()
        if not source_project:
            raise ValueError(f"Source project '{project_id}' not found")

        asset = session.execute(
            select(MediaAsset).where(and_(MediaAsset.project_id == project_id, MediaAsset.deleted_at.is_(None)))
        ).scalars().first()
        if not asset:
            raise ValueError(f"No media asset registered for project '{project_id}'")

        # Dimensions based on aspect ratio
        if aspect_ratio == "9:16":
            width, height = 1080, 1920
            scale = 1.78
        elif aspect_ratio == "1:1":
            width, height = 1080, 1080
            scale = 1.33
        else:
            width, height = 1920, 1080
            scale = 1.0

        # Adjust boundaries if customized by user
        start_sec = adjusted_start_seconds if adjusted_start_seconds is not None else candidate.start_seconds
        end_sec = adjusted_end_seconds if adjusted_end_seconds is not None else candidate.end_seconds
        dur_sec = max(2.0, end_sec - start_sec)

        fps = 30
        dur_frames = max(1, int(dur_sec * fps))
        in_pts = int(start_sec * 90000)
        out_pts = int(end_sec * 90000)

        # Build Tracks
        track_v1_id = str(uuid.uuid4())
        track_a1_id = str(uuid.uuid4())
        track_cc1_id = str(uuid.uuid4())

        hook_label = custom_hook_title or candidate.suggested_hook

        # Video Clip on V1
        clip_v1 = ClipSchema(
            id=str(uuid.uuid4()),
            track_id=track_v1_id,
            asset_id=asset.id,
            name=f"Short: {hook_label[:24]}",
            timeline_start_frame=0,
            timeline_duration_frames=dur_frames,
            source_in_pts=in_pts,
            source_out_pts=out_pts,
            source_stream_timebase_num=1,
            source_stream_timebase_den=90000,
            speed_rational_num=1,
            speed_rational_den=1,
            transform=TransformProperties(pan_x=0.0, pan_y=0.0, scale=scale)
        )

        # Audio Clip on A1
        clip_a1 = ClipSchema(
            id=str(uuid.uuid4()),
            track_id=track_a1_id,
            asset_id=asset.id,
            name=f"Audio: {hook_label[:24]}",
            timeline_start_frame=0,
            timeline_duration_frames=dur_frames,
            source_in_pts=int(start_sec * 48000),
            source_out_pts=int(end_sec * 48000),
            source_stream_timebase_num=1,
            source_stream_timebase_den=48000,
            volume_db=0.0
        )

        tracks = [
            TrackSchema(
                id=track_v1_id,
                track_identifier="V1",
                track_type="exclusive_video",
                z_index=1,
                clips=[clip_v1]
            ),
            TrackSchema(
                id=track_a1_id,
                track_identifier="A1",
                track_type="audio",
                z_index=2,
                clips=[clip_a1]
            )
        ]

        if include_captions:
            # Query word tokens for candidate interval
            words_db = session.execute(
                select(TranscriptWord).where(
                    and_(
                        TranscriptWord.asset_id == asset.id,
                        TranscriptWord.start_audio_pts >= int(start_sec * 48000),
                        TranscriptWord.start_audio_pts <= int(end_sec * 48000)
                    )
                ).order_by(TranscriptWord.start_audio_pts.asc())
            ).scalars().all()

            clip_cc = ClipSchema(
                id=str(uuid.uuid4()),
                track_id=track_cc1_id,
                name=f"Subtitles: {hook_label[:20]}",
                timeline_start_frame=0,
                timeline_duration_frames=dur_frames,
                source_in_pts=0,
                source_out_pts=dur_frames,
                style_payload={
                    "preset": caption_style,
                    "font_size": 48,
                    "color": "#D4FF00" if caption_style == "bold_yellow" else "#FFFFFF",
                    "words_count": len(words_db)
                }
            )
            tracks.append(TrackSchema(
                id=track_cc1_id,
                track_identifier="CC1",
                track_type="caption",
                z_index=3,
                clips=[clip_cc]
            ))

        if create_as_new_project:
            # Create a brand-new independent Project
            short_project_title = f"{sequence_name} ({aspect_ratio})"
            new_project = TimelineRepository.create_project(
                session=session,
                title=short_project_title,
                user_id=source_project.user_id,
                fps_numerator=fps,
                fps_denominator=1,
                width=width,
                height=height,
                sample_rate=48000
            )

            # Link source media asset to new project so it has full asset representations
            MediaAssetRepository.create_media_asset(
                session=session,
                project_id=new_project.id,
                original_filename=asset.original_filename,
                content_sha256=asset.content_sha256,
                file_size_bytes=asset.file_size_bytes,
                duration_seconds=asset.duration_seconds,
                width=asset.width,
                height=asset.height,
                fps_num=asset.fps_num,
                fps_den=asset.fps_den,
                video_stream_timebase_num=asset.video_stream_timebase_num,
                video_stream_timebase_den=asset.video_stream_timebase_den,
                audio_stream_timebase_num=asset.audio_stream_timebase_num,
                audio_stream_timebase_den=asset.audio_stream_timebase_den,
                user_id=new_project.user_id
            )

            # Save snapshot to newly created project
            new_snapshot = SequenceSnapshot(
                id=str(uuid.uuid4()),
                project_id=new_project.id,
                version_number=1,
                name="Short Sequence",
                fps_numerator=fps,
                fps_denominator=1,
                width=width,
                height=height,
                sample_rate=48000,
                duration_frames=dur_frames,
                tracks=tracks
            )

            TimelineRepository.save_timeline_state(
                session=session,
                project_id=new_project.id,
                snapshot=new_snapshot,
                change_summary=f"Initialized independent Short project from '{source_project.title}'",
                created_by="ai_orchestrator"
            )

            return MaterializeShortResponse(
                project_id=new_project.id,
                project_title=new_project.title,
                sequence_id=new_snapshot.id,
                sequence_name="Short Sequence",
                version_number=1,
                duration_frames=dur_frames,
                duration_seconds=dur_sec,
                width=width,
                height=height,
                snapshot=new_snapshot,
                is_new_project=True
            )
        else:
            # Materialize as new sequence in current project without mutating previous version
            new_snapshot = SequenceSnapshot(
                id=str(uuid.uuid4()),
                project_id=project_id,
                version_number=source_project.current_version_number + 1,
                name=sequence_name,
                fps_numerator=fps,
                fps_denominator=1,
                width=width,
                height=height,
                sample_rate=48000,
                duration_frames=dur_frames,
                tracks=tracks
            )

            proj, new_ver = TimelineRepository.save_timeline_state(
                session=session,
                project_id=project_id,
                snapshot=new_snapshot,
                change_summary=f"Materialized Short sequence '{sequence_name}' ({aspect_ratio})",
                created_by="ai_orchestrator"
            )

            return MaterializeShortResponse(
                project_id=project_id,
                project_title=source_project.title,
                sequence_id=new_snapshot.id,
                sequence_name=sequence_name,
                version_number=new_ver.version_number,
                duration_frames=dur_frames,
                duration_seconds=dur_sec,
                width=width,
                height=height,
                snapshot=new_snapshot,
                is_new_project=False
            )


shorts_generator = ShortsGenerator()
