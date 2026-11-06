"""
FRAMORA Automatic Shorts Generation Engine (Phase 2F).
Discovers multiple non-overlapping highlight candidates, formats them for vertical (9:16),
square (1:1), or landscape (16:9), generates caption overlays, and materializes each
as an independent, editable, non-destructive Sequence in PostgreSQL.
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
    from db.models import Project, Sequence, Track, Clip, MediaAsset, TranscriptWord, MediaSegment
    from db.schemas import SequenceSnapshot, TrackSchema, ClipSchema, TransformProperties
    from db.repository import TimelineRepository
except ImportError:
    from ..ai.schemas import (
        EditPlan, EditOperation, PlanPreview, PlanValidationResult, BeforeAfterDetail
    )
    from ..db.models import Project, Sequence, Track, Clip, MediaAsset, TranscriptWord, MediaSegment
    from ..db.schemas import SequenceSnapshot, TrackSchema, ClipSchema, TransformProperties
    from ..db.repository import TimelineRepository


class ShortsGenerator:
    """
    Transforms long-form footage into multiple distinct, editable vertical Short sequences.
    """

    def generate_shorts(
        self,
        session: Session,
        project_id: str,
        request: ShortsGenerationRequest
    ) -> ShortsGenerationResponse:
        """
        Discovers 3 non-duplicate highlight candidates and synthesizes editable EditPlans for each.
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
            words_data.append({
                "word": w.word,
                "start": (w.start_audio_pts * (w.audio_timebase_num or 1)) / tb_den,
                "end": (w.end_audio_pts * (w.audio_timebase_num or 1)) / tb_den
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
        criteria = request.criteria or HighlightCriteria(
            target_duration_seconds=float(request.target_duration),
            tolerance_seconds=min(8.0, float(request.target_duration) * 0.25)
        )
        engine = HighlightEngine(criteria)
        candidates = engine.discover_highlights(
            words=words_data,
            scenes=scenes_data,
            source_duration=asset.duration_seconds,
            target_count=request.count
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
            target_duration=request.target_duration,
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
                "in_frame": in_frame,
                "out_frame": out_frame,
                "timeline_start_frame": 0
            },
            inverse_parameters={
                "clip_id": target_clip_id,
                "in_frame": primary_clip.source_in_pts if primary_clip else 0,
                "out_frame": primary_clip.source_out_pts if primary_clip else dur_frames,
                "timeline_start_frame": primary_clip.timeline_start_frame if primary_clip else 0
            },
            description=f"Trim clip to {candidate.duration_seconds:.1f}s Short ({candidate.start_seconds:.1f}s - {candidate.end_seconds:.1f}s)",
            affected_clip_ids=[target_clip_id],
            affected_track_ids=["track_v1"]
        ))

        # Op 2: Set aspect framing transform
        scale = 1.0
        if aspect_ratio == "9:16":
            scale = 1.0 # Centered vertical short
        elif aspect_ratio == "1:1":
            scale = 1.0 # Square

        ops.append(EditOperation(
            operation_id=str(uuid.uuid4()),
            type="set_transform",
            target_entity_id=target_clip_id,
            parameters={
                "clip_id": target_clip_id,
                "scale": scale,
                "pan_x": 0.0,
                "pan_y": 0.0
            },
            inverse_parameters={
                "clip_id": target_clip_id,
                "scale": 1.0,
                "pan_x": 0.0,
                "pan_y": 0.0
            },
            description=f"Configure framing transform for {aspect_ratio} vertical export",
            affected_clip_ids=[target_clip_id],
            affected_track_ids=["track_v1"]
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
                            "preset": "bold_yellow",
                            "font_size": 48,
                            "color": "#FFE500"
                        }
                    },
                    inverse_parameters={
                        "track_id": "track_cc1",
                        "timeline_start_frame": 0
                    },
                    description=f"Generate {len(matching_words)} kinetic captions on track CC1",
                    affected_clip_ids=[],
                    affected_track_ids=["track_cc1"]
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
        include_captions: bool = True
    ) -> MaterializeShortResponse:
        """
        Creates and persists a brand-new, independent, non-destructive SequenceSnapshot in PostgreSQL.
        """
        project = session.execute(
            select(Project).where(and_(Project.id == project_id, Project.deleted_at.is_(None)))
        ).scalar_one_or_none()
        if not project:
            raise ValueError(f"Project '{project_id}' not found")

        asset = session.execute(
            select(MediaAsset).where(and_(MediaAsset.project_id == project_id, MediaAsset.deleted_at.is_(None)))
        ).scalars().first()
        if not asset:
            raise ValueError(f"No media asset registered for project '{project_id}'")

        # Dimensions based on aspect ratio
        if aspect_ratio == "9:16":
            width, height = 1080, 1920
        elif aspect_ratio == "1:1":
            width, height = 1080, 1080
        else:
            width, height = 1920, 1080

        fps = 30
        dur_frames = max(1, int(candidate.duration_seconds * fps))
        in_pts = int(candidate.start_seconds * 90000)
        out_pts = int(candidate.end_seconds * 90000)

        # Build Tracks
        track_v1_id = str(uuid.uuid4())
        track_a1_id = str(uuid.uuid4())
        track_cc1_id = str(uuid.uuid4())

        # Video Clip on V1
        clip_v1 = ClipSchema(
            id=str(uuid.uuid4()),
            track_id=track_v1_id,
            asset_id=asset.id,
            name=f"Short Clip: {candidate.suggested_hook[:24]}",
            timeline_start_frame=0,
            timeline_duration_frames=dur_frames,
            source_in_pts=in_pts,
            source_out_pts=out_pts,
            source_stream_timebase_num=1,
            source_stream_timebase_den=90000,
            speed_rational_num=1,
            speed_rational_den=1,
            transform=TransformProperties(pan_x=0.0, pan_y=0.0, scale=1.0)
        )

        # Audio Clip on A1
        clip_a1 = ClipSchema(
            id=str(uuid.uuid4()),
            track_id=track_a1_id,
            asset_id=asset.id,
            name=f"Audio: {candidate.suggested_hook[:24]}",
            timeline_start_frame=0,
            timeline_duration_frames=dur_frames,
            source_in_pts=int(candidate.start_seconds * 48000),
            source_out_pts=int(candidate.end_seconds * 48000),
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
            clip_cc = ClipSchema(
                id=str(uuid.uuid4()),
                track_id=track_cc1_id,
                name=f"Subtitles: {candidate.suggested_hook[:20]}",
                timeline_start_frame=0,
                timeline_duration_frames=dur_frames,
                source_in_pts=0,
                source_out_pts=dur_frames,
                style_payload={"preset": "bold_yellow", "font_size": 48}
            )
            tracks.append(TrackSchema(
                id=track_cc1_id,
                track_identifier="CC1",
                track_type="caption",
                z_index=3,
                clips=[clip_cc]
            ))

        new_snapshot = SequenceSnapshot(
            id=str(uuid.uuid4()),
            project_id=project_id,
            version_number=project.current_version_number + 1,
            name=sequence_name,
            fps_numerator=fps,
            fps_denominator=1,
            width=width,
            height=height,
            sample_rate=48000,
            duration_frames=dur_frames,
            tracks=tracks
        )

        # Persist as new project version checkpoint
        proj, new_ver = TimelineRepository.save_timeline_state(
            session=session,
            project_id=project_id,
            snapshot=new_snapshot,
            change_summary=f"Materialized Short sequence '{sequence_name}' ({aspect_ratio})",
            created_by="ai_orchestrator"
        )

        return MaterializeShortResponse(
            sequence_id=new_snapshot.id,
            sequence_name=sequence_name,
            version_number=new_ver.version_number,
            duration_frames=dur_frames,
            duration_seconds=candidate.duration_seconds,
            width=width,
            height=height,
            snapshot=new_snapshot
        )


shorts_generator = ShortsGenerator()
