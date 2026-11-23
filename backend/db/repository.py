"""
FRAMORA Relational Repository Layer.
Handles atomic operations, immutable version commits, timeline persistence,
referential integrity enforcement, and distributed render leases.
"""

import uuid
from typing import Optional, List, Dict, Any, Tuple
from datetime import datetime, timezone, timedelta
from sqlalchemy import select, update, and_, desc, or_, asc, func
from sqlalchemy.orm import Session

try:
    from .models import (
        User,
        Project,
        ProjectVersion,
        Sequence,
        Track,
        Clip,
        Transition,
        MediaAsset,
        MediaRepresentation,
        MediaAnalysisCache,
        AssetAnalysisLink,
        MediaSegment,
        TranscriptWord,
        TimelineOperation,
        TimelineMutationLog,
        RenderJob,
        MediaProcessingJob
    )
    from .schemas import (
        SequenceSnapshot,
        TrackSchema,
        ClipSchema,
        TransformProperties,
        OperationBatchRequest,
        OperationBatchResponse,
        TimelineOperationSchema,
        ProjectVersionSummary,
        TranscriptSearchResult
    )
except ImportError:
    from models import (
        User,
        Project,
        ProjectVersion,
        Sequence,
        Track,
        Clip,
        Transition,
        MediaAsset,
        MediaRepresentation,
        MediaAnalysisCache,
        AssetAnalysisLink,
        MediaSegment,
        TranscriptWord,
        TimelineOperation,
        TimelineMutationLog,
        RenderJob,
        MediaProcessingJob
    )
    from schemas import (
        SequenceSnapshot,
        TrackSchema,
        ClipSchema,
        TransformProperties,
        OperationBatchRequest,
        OperationBatchResponse,
        TimelineOperationSchema,
        ProjectVersionSummary,
        TranscriptSearchResult
    )

def utc_now() -> datetime:
    return datetime.now(timezone.utc)


class TimelineRepository:
    """Manages transactional timeline mutations, snapshots, and versioning."""

    @staticmethod
    def create_project(
        session: Session,
        title: str,
        fps_numerator: int = 30,
        fps_denominator: int = 1,
        width: int = 1080,
        height: int = 1920,
        sample_rate: int = 48000,
        user_id: Optional[str] = None
    ) -> Project:
        """Creates a new Project, its Version 1 snapshot, default tracks, and sequence."""
        project_id = str(uuid.uuid4())
        version_id = str(uuid.uuid4())
        seq_id = str(uuid.uuid4())

        project = Project(
            id=project_id,
            user_id=user_id,
            title=title,
            current_version_number=1,
            created_at=utc_now(),
            updated_at=utc_now()
        )
        session.add(project)

        # 1. First add Version 1 so sequences foreign key resolves
        version_1 = ProjectVersion(
            id=version_id,
            project_id=project_id,
            version_number=1,
            created_by="user",
            change_summary="Initial project creation",
            snapshot_json={},
            created_at=utc_now()
        )
        session.add(version_1)

        # 2. Baseline Sequence referencing version_1
        sequence = Sequence(
            id=seq_id,
            project_id=project_id,
            version_id=version_id,
            name="Master Sequence",
            fps_numerator=fps_numerator,
            fps_denominator=fps_denominator,
            width=width,
            height=height,
            sample_rate=sample_rate,
            duration_frames=0,
            created_at=utc_now()
        )
        session.add(sequence)

        # 3. Default standard tracks
        default_tracks = [
            ("V1", "exclusive_video", 1),
            ("V2", "overlay_video", 2),
            ("CC1", "caption", 3),
            ("G1", "graphics", 4),
            ("A1", "audio", 0),
            ("A2", "audio", -1),
        ]
        track_models = []
        for ident, t_type, z in default_tracks:
            t = Track(
                id=str(uuid.uuid4()),
                sequence_id=seq_id,
                track_identifier=ident,
                track_type=t_type,
                z_index=z,
                is_muted=False,
                is_locked=False,
                created_at=utc_now()
            )
            session.add(t)
            track_models.append(t)

        session.flush()

        # 4. Populate complete initial canonical snapshot into Version 1
        snapshot = SequenceSnapshot(
            id=seq_id,
            project_id=project_id,
            version_number=1,
            name="Master Sequence",
            fps_numerator=fps_numerator,
            fps_denominator=fps_denominator,
            width=width,
            height=height,
            sample_rate=sample_rate,
            duration_frames=0,
            tracks=[
                TrackSchema(
                    id=t.id,
                    track_identifier=t.track_identifier,
                    track_type=t.track_type,
                    z_index=t.z_index,
                    is_muted=t.is_muted,
                    is_locked=t.is_locked,
                    volume_db=t.volume_db,
                    pan=t.pan,
                    clips=[]
                )
                for t in track_models
            ]
        )
        version_1.snapshot_json = snapshot.model_dump()
        session.flush()

        return project

    @staticmethod
    def get_project(session: Session, project_id: str) -> Optional[Project]:
        """Retrieves a project by ID with active status."""
        return session.execute(
            select(Project).where(and_(Project.id == project_id, Project.deleted_at.is_(None)))
        ).scalar_one_or_none()

    @staticmethod
    def list_projects(
        session: Session,
        user_id: Optional[str] = None,
        search: Optional[str] = None,
        sort_by: Optional[str] = "updated_at",
        sort_dir: Optional[str] = "desc",
        limit: int = 50,
        offset: int = 0
    ) -> List[Project]:
        """Lists active (non-deleted) projects ordered by sort criteria, optionally filtered by user_id and search."""
        query = select(Project).where(Project.deleted_at.is_(None))
        if user_id:
            query = query.where(Project.user_id == user_id)
        if search and search.strip():
            query = query.where(Project.title.ilike(f"%{search.strip()}%"))

        if sort_by == "created_at":
            col = Project.created_at
        elif sort_by == "title":
            col = Project.title
        else:
            col = Project.updated_at

        if sort_dir and sort_dir.lower() == "asc":
            query = query.order_by(asc(col))
        else:
            query = query.order_by(desc(col))

        return list(
            session.execute(
                query.limit(limit).offset(offset)
            ).scalars().all()
        )

    @staticmethod
    def update_project_title(session: Session, project_id: str, new_title: str) -> Project:
        """Renames an active project and bumps updated_at."""
        project = TimelineRepository.get_project(session, project_id)
        if not project:
            raise ValueError(f"Project {project_id} not found")
        project.title = new_title.strip()
        project.updated_at = utc_now()
        session.flush()
        return project

    @staticmethod
    def delete_project(session: Session, project_id: str) -> bool:
        """Soft-deletes a project by setting deleted_at timestamp."""
        project = TimelineRepository.get_project(session, project_id)
        if not project:
            return False
        project.deleted_at = utc_now()
        session.flush()
        return True

    @staticmethod
    def duplicate_project(
        session: Session,
        source_project_id: str,
        user_id: Optional[str] = None,
        new_title: Optional[str] = None
    ) -> Project:
        """Safely clones an existing project and its current active timeline snapshot."""
        source_project = TimelineRepository.get_project(session, source_project_id)
        if not source_project:
            raise ValueError(f"Project {source_project_id} not found")

        title = new_title or f"{source_project.title} (Copy)"
        source_snapshot = TimelineRepository.get_sequence_snapshot(session, source_project_id)

        fps_num = source_snapshot.fps_numerator if source_snapshot else 30
        fps_den = source_snapshot.fps_denominator if source_snapshot else 1
        width = source_snapshot.width if source_snapshot else 1080
        height = source_snapshot.height if source_snapshot else 1920
        sample_rate = source_snapshot.sample_rate if source_snapshot else 48000

        new_project = TimelineRepository.create_project(
            session=session,
            title=title,
            fps_numerator=fps_num,
            fps_denominator=fps_den,
            width=width,
            height=height,
            sample_rate=sample_rate,
            user_id=user_id or source_project.user_id
        )

        if source_snapshot and (source_snapshot.tracks or source_snapshot.duration_frames > 0):
            # Remap track and clip IDs with fresh UUIDs to prevent primary key collisions
            cloned_tracks = []
            for t in source_snapshot.tracks:
                new_track_id = str(uuid.uuid4())
                cloned_clips = []
                for c in t.clips:
                    c_dict = c.model_dump()
                    c_dict["id"] = str(uuid.uuid4())
                    c_dict["track_id"] = new_track_id
                    cloned_clips.append(ClipSchema(**c_dict))

                t_dict = t.model_dump()
                t_dict["id"] = new_track_id
                t_dict["clips"] = cloned_clips
                cloned_tracks.append(TrackSchema(**t_dict))

            cloned_snapshot_dict = source_snapshot.model_dump()
            cloned_snapshot_dict["project_id"] = new_project.id
            cloned_snapshot_dict["version_number"] = 1
            cloned_snapshot_dict["tracks"] = [t.model_dump() for t in cloned_tracks]

            v1 = session.execute(
                select(ProjectVersion).where(
                    and_(
                        ProjectVersion.project_id == new_project.id,
                        ProjectVersion.version_number == 1
                    )
                )
            ).scalar_one_or_none()
            if v1:
                v1.change_summary = f"Cloned from {source_project.title}"
                v1.snapshot_json = cloned_snapshot_dict
                session.flush()

            TimelineRepository.save_timeline_state(
                session=session,
                project_id=new_project.id,
                snapshot=SequenceSnapshot(**cloned_snapshot_dict),
                change_summary=f"Cloned from {source_project.title}"
            )

        return new_project

    @staticmethod
    def list_project_versions(session: Session, project_id: str) -> List[ProjectVersion]:
        """Lists all immutable version checkpoints for a project."""
        return list(
            session.execute(
                select(ProjectVersion)
                .where(ProjectVersion.project_id == project_id)
                .order_by(desc(ProjectVersion.version_number))
            ).scalars().all()
        )

    @staticmethod
    def get_project_version(session: Session, project_id: str, version_number: int) -> Optional[ProjectVersion]:
        """Retrieves a specific project version."""
        return session.execute(
            select(ProjectVersion).where(
                and_(
                    ProjectVersion.project_id == project_id,
                    ProjectVersion.version_number == version_number
                )
            )
        ).scalar_one_or_none()

    @staticmethod
    def save_timeline_state(
        session: Session,
        project_id: str,
        snapshot: SequenceSnapshot,
        change_summary: str = "User saved timeline changes",
        created_by: str = "user"
    ) -> Tuple[Project, ProjectVersion]:
        """
        Atomically saves full timeline state as a new immutable project version.
        Synchronizes relational sequences, tracks, and clips.
        """
        project = TimelineRepository.get_project(session, project_id)
        if not project:
            raise ValueError(f"Project {project_id} not found")

        parent_version_row = session.execute(
            select(ProjectVersion).where(
                and_(
                    ProjectVersion.project_id == project_id,
                    ProjectVersion.version_number == project.current_version_number
                )
            )
        ).scalar_one_or_none()

        new_version_number = project.current_version_number + 1
        new_version_id = str(uuid.uuid4())

        # Update snapshot metadata to match new version
        snapshot_dict = snapshot.model_dump()
        snapshot_dict["project_id"] = project_id
        snapshot_dict["version_number"] = new_version_number

        # 1. Insert new immutable ProjectVersion
        new_version = ProjectVersion(
            id=new_version_id,
            project_id=project_id,
            version_number=new_version_number,
            parent_version_id=parent_version_row.id if parent_version_row else None,
            created_by=created_by,
            change_summary=change_summary,
            snapshot_json=snapshot_dict,
            created_at=utc_now()
        )
        session.add(new_version)
        session.flush()

        # 2. Synchronize active Sequence, Tracks and Clips
        seq = session.execute(
            select(Sequence).where(Sequence.project_id == project_id)
        ).scalar_one_or_none()

        if seq:
            seq.version_id = new_version_id
            seq.name = snapshot.name
            seq.fps_numerator = snapshot.fps_numerator
            seq.fps_denominator = snapshot.fps_denominator
            seq.width = snapshot.width
            seq.height = snapshot.height
            seq.sample_rate = snapshot.sample_rate
            seq.duration_frames = snapshot.duration_frames
        else:
            seq = Sequence(
                id=snapshot.id or str(uuid.uuid4()),
                project_id=project_id,
                version_id=new_version_id,
                name=snapshot.name,
                fps_numerator=snapshot.fps_numerator,
                fps_denominator=snapshot.fps_denominator,
                width=snapshot.width,
                height=snapshot.height,
                sample_rate=snapshot.sample_rate,
                duration_frames=snapshot.duration_frames,
                created_at=utc_now()
            )
            session.add(seq)
        session.flush()

        # Refresh relational tracks and clips
        existing_tracks = session.execute(
            select(Track).where(Track.sequence_id == seq.id)
        ).scalars().all()
        for t in existing_tracks:
            session.delete(t)
        session.flush()

        # Insert updated tracks and clips
        for t_schema in snapshot.tracks:
            t_row = Track(
                id=t_schema.id or str(uuid.uuid4()),
                sequence_id=seq.id,
                track_identifier=t_schema.track_identifier,
                track_type=t_schema.track_type,
                z_index=t_schema.z_index,
                is_muted=t_schema.is_muted,
                is_locked=t_schema.is_locked,
                volume_db=t_schema.volume_db,
                pan=t_schema.pan,
                created_at=utc_now()
            )
            session.add(t_row)
            session.flush()

            for c_schema in t_schema.clips:
                c_row = Clip(
                    id=c_schema.id or str(uuid.uuid4()),
                    track_id=t_row.id,
                    asset_id=c_schema.asset_id,
                    name=c_schema.name,
                    timeline_start_frame=c_schema.timeline_start_frame,
                    timeline_duration_frames=c_schema.timeline_duration_frames,
                    source_in_pts=c_schema.source_in_pts,
                    source_out_pts=c_schema.source_out_pts,
                    source_stream_timebase_num=c_schema.source_stream_timebase_num,
                    source_stream_timebase_den=c_schema.source_stream_timebase_den,
                    speed_rational_num=c_schema.speed_rational_num,
                    speed_rational_den=c_schema.speed_rational_den,
                    transform_pan_x=c_schema.transform.pan_x,
                    transform_pan_y=c_schema.transform.pan_y,
                    transform_scale=c_schema.transform.scale,
                    transform_rotation_deg=c_schema.transform.rotation_deg,
                    opacity=c_schema.transform.opacity,
                    blend_mode=c_schema.transform.blend_mode,
                    volume_db=c_schema.volume_db,
                    fade_in_frames=c_schema.fade_in_frames,
                    fade_out_frames=c_schema.fade_out_frames,
                    style_payload=c_schema.style_payload,
                    created_at=utc_now()
                )
                session.add(c_row)

        # 3. Update project current version
        project.current_version_number = new_version_number
        project.updated_at = utc_now()
        session.flush()

        return project, new_version

    @staticmethod
    def restore_version_checkpoint(
        session: Session,
        project_id: str,
        target_version_number: int,
        restored_by: str = "checkpoint_restore"
    ) -> Tuple[Project, ProjectVersion, SequenceSnapshot]:
        """
        Rolls back timeline state to an earlier version checkpoint.
        Strictly preserves append-only ledger history by creating a new version N+1.
        """
        target_version = TimelineRepository.get_project_version(session, project_id, target_version_number)
        if not target_version:
            raise ValueError(f"Version {target_version_number} does not exist for project {project_id}")

        snapshot = SequenceSnapshot(**target_version.snapshot_json)
        project, new_version = TimelineRepository.save_timeline_state(
            session=session,
            project_id=project_id,
            snapshot=snapshot,
            change_summary=f"Restored timeline from version {target_version_number}",
            created_by=restored_by
        )
        return project, new_version, snapshot

    @staticmethod
    def get_sequence_snapshot(
        session: Session,
        project_id: str,
        version_number: Optional[int] = None
    ) -> Optional[SequenceSnapshot]:
        """Retrieves the frozen, immutable sequence snapshot at a given version (or active)."""
        project = TimelineRepository.get_project(session, project_id)
        if not project:
            return None

        target_version = version_number or project.current_version_number
        pv = session.execute(
            select(ProjectVersion).where(
                and_(
                    ProjectVersion.project_id == project_id,
                    ProjectVersion.version_number == target_version
                )
            )
        ).scalar_one_or_none()

        if not pv:
            return None

        return SequenceSnapshot(**pv.snapshot_json)

    @staticmethod
    def apply_operation_batch(
        session: Session,
        project_id: str,
        request: OperationBatchRequest
    ) -> OperationBatchResponse:
        """
        Applies an atomic batch of timeline operations.
        Validates idempotency, optimistic version lock, generates inverses,
        increments project version, and creates an immutable snapshot.
        """
        # 1. Idempotency Check
        existing_mutation = session.execute(
            select(TimelineMutationLog).where(
                TimelineMutationLog.client_mutation_id == request.client_mutation_id
            )
        ).scalar_one_or_none()

        if existing_mutation:
            return OperationBatchResponse(**existing_mutation.response_payload)

        # 2. Project & Optimistic Lock Verification
        project = TimelineRepository.get_project(session, project_id)
        if not project:
            return OperationBatchResponse(
                status="conflict",
                applied_version=0,
                operations_count=0,
                applied_at=utc_now(),
                conflict_reason="Project not found or deleted"
            )

        if project.current_version_number != request.base_version:
            return OperationBatchResponse(
                status="conflict",
                applied_version=project.current_version_number,
                operations_count=0,
                applied_at=utc_now(),
                conflict_reason=f"Version mismatch: base is {request.base_version}, current is {project.current_version_number}"
            )

        # 3. Load active sequence and tracks
        sequence = session.execute(
            select(Sequence).where(Sequence.project_id == project_id)
        ).scalar_one()

        tracks = session.execute(
            select(Track).where(Track.sequence_id == sequence.id).order_by(Track.z_index.asc())
        ).scalars().all()
        track_map = {t.id: t for t in tracks}

        batch_id = str(uuid.uuid4())
        new_version_num = project.current_version_number + 1
        new_version_id = str(uuid.uuid4())

        # First insert the new ProjectVersion row so timeline_operations foreign key resolves
        parent_version_id = session.execute(
            select(ProjectVersion.id).where(
                and_(
                    ProjectVersion.project_id == project_id,
                    ProjectVersion.version_number == request.base_version
                )
            )
        ).scalar_one_or_none()

        version_row = ProjectVersion(
            id=new_version_id,
            project_id=project_id,
            version_number=new_version_num,
            parent_version_id=parent_version_id,
            created_by=request.operations[0].origin if request.operations else "user",
            change_summary=f"Applied batch {batch_id[:8]} with {len(request.operations)} operations",
            snapshot_json={},
            created_at=utc_now()
        )
        session.add(version_row)
        session.flush()

        # 4. Apply Operations to Entities
        for op in request.operations:
            TimelineRepository._apply_single_operation(session, op, track_map, sequence)

            # Record in timeline_operations table
            op_row = TimelineOperation(
                id=str(uuid.uuid4()),
                project_id=project_id,
                version_id=new_version_id,
                sequence_id=sequence.id,
                batch_id=batch_id,
                operation_type=op.type,
                target_entity_id=op.target_entity_id,
                parameters=op.parameters,
                inverse_parameters=op.inverse_parameters,
                origin=op.origin,
                created_at=utc_now()
            )
            session.add(op_row)

        session.flush()

        # 5. Recompute sequence duration and generate new frozen snapshot
        max_end_frame = 0
        all_track_schemas = []
        for t in tracks:
            t_clips = session.execute(
                select(Clip).where(Clip.track_id == t.id).order_by(Clip.timeline_start_frame.asc())
            ).scalars().all()

            clip_schemas = []
            for c in t_clips:
                clip_end = c.timeline_start_frame + c.timeline_duration_frames
                if clip_end > max_end_frame:
                    max_end_frame = clip_end

                clip_schemas.append(
                    ClipSchema(
                        id=c.id,
                        track_id=c.track_id,
                        asset_id=c.asset_id,
                        name=c.name,
                        timeline_start_frame=c.timeline_start_frame,
                        timeline_duration_frames=c.timeline_duration_frames,
                        source_in_pts=c.source_in_pts,
                        source_out_pts=c.source_out_pts,
                        source_stream_timebase_num=c.source_stream_timebase_num,
                        source_stream_timebase_den=c.source_stream_timebase_den,
                        speed_rational_num=c.speed_rational_num,
                        speed_rational_den=c.speed_rational_den,
                        transform=TransformProperties(
                            pan_x=c.transform_pan_x,
                            pan_y=c.transform_pan_y,
                            scale=c.transform_scale,
                            rotation_deg=c.transform_rotation_deg,
                            opacity=c.opacity,
                            blend_mode=c.blend_mode
                        ),
                        volume_db=c.volume_db,
                        fade_in_frames=c.fade_in_frames,
                        fade_out_frames=c.fade_out_frames,
                        style_payload=c.style_payload
                    )
                )

            all_track_schemas.append(
                TrackSchema(
                    id=t.id,
                    track_identifier=t.track_identifier,
                    track_type=t.track_type,
                    z_index=t.z_index,
                    is_muted=t.is_muted,
                    is_locked=t.is_locked,
                    volume_db=t.volume_db,
                    pan=t.pan,
                    clips=clip_schemas
                )
            )

        sequence.duration_frames = max_end_frame
        sequence.version_id = new_version_id

        new_snapshot = SequenceSnapshot(
            id=sequence.id,
            project_id=project_id,
            version_number=new_version_num,
            name=sequence.name,
            fps_numerator=sequence.fps_numerator,
            fps_denominator=sequence.fps_denominator,
            width=sequence.width,
            height=sequence.height,
            sample_rate=sequence.sample_rate,
            duration_frames=max_end_frame,
            tracks=all_track_schemas
        )

        # 6. Freeze final immutable snapshot into ProjectVersion
        version_row.snapshot_json = new_snapshot.model_dump()

        project.current_version_number = new_version_num
        project.updated_at = utc_now()

        # 7. Record Idempotency Log
        response = OperationBatchResponse(
            status="applied",
            applied_version=new_version_num,
            operations_count=len(request.operations),
            applied_at=utc_now(),
            sequence_snapshot=new_snapshot
        )

        mutation_log = TimelineMutationLog(
            client_mutation_id=request.client_mutation_id,
            project_id=project_id,
            applied_version_number=new_version_num,
            response_payload=response.model_dump(mode="json"),
            created_at=utc_now()
        )
        session.add(mutation_log)
        session.flush()

        return response

    @staticmethod
    def _apply_single_operation(
        session: Session,
        op: TimelineOperationSchema,
        track_map: Dict[str, Track],
        sequence: Sequence
    ):
        """Applies a primitive operation to SQLAlchemy clip models."""
        p = op.parameters

        if op.type == "insert_clip":
            target_track_id = p["track_id"]
            if target_track_id not in track_map:
                for tid, trk in track_map.items():
                    if trk.track_identifier.lower() == str(target_track_id).lower() or trk.track_type.lower() == str(target_track_id).lower():
                        target_track_id = tid
                        break
            clip = Clip(
                id=op.target_entity_id,
                track_id=target_track_id,
                asset_id=p.get("asset_id"),
                name=p.get("name", "Clip"),
                timeline_start_frame=p["timeline_start_frame"],
                timeline_duration_frames=p["timeline_duration_frames"],
                source_in_pts=p.get("source_in_pts", 0),
                source_out_pts=p.get("source_out_pts", 0),
                source_stream_timebase_num=p.get("source_stream_timebase_num", 1),
                source_stream_timebase_den=p.get("source_stream_timebase_den", 90000),
                speed_rational_num=p.get("speed_rational_num", 1),
                speed_rational_den=p.get("speed_rational_den", 1),
                volume_db=p.get("volume_db", 0.0),
                style_payload=p.get("style_payload"),
                created_at=utc_now()
            )
            session.add(clip)

        elif op.type == "delete_clip":
            clip = session.get(Clip, op.target_entity_id)
            if clip:
                session.delete(clip)

        elif op.type == "trim_clip":
            clip = session.get(Clip, op.target_entity_id)
            if clip:
                if "new_start_frame" in p:
                    clip.timeline_start_frame = p["new_start_frame"]
                if "new_duration_frames" in p:
                    clip.timeline_duration_frames = p["new_duration_frames"]
                if "new_source_in_pts" in p:
                    clip.source_in_pts = p["new_source_in_pts"]
                if "new_source_out_pts" in p:
                    clip.source_out_pts = p["new_source_out_pts"]

        elif op.type == "move_clip":
            clip = session.get(Clip, op.target_entity_id)
            if clip:
                if "new_start_frame" in p:
                    clip.timeline_start_frame = p["new_start_frame"]
                if "new_track_id" in p:
                    target_track_id = p["new_track_id"]
                    if target_track_id not in track_map:
                        for tid, trk in track_map.items():
                            if trk.track_identifier.lower() == str(target_track_id).lower() or trk.track_type.lower() == str(target_track_id).lower():
                                target_track_id = tid
                                break
                    clip.track_id = target_track_id

        elif op.type == "split_clip":
            # Cuts clip at split_frame into [clip1] and [clip2]
            orig_clip = session.get(Clip, op.target_entity_id)
            if orig_clip:
                split_frame = p["split_frame"]
                new_clip_id = p["new_clip_id"]

                offset_frames = split_frame - orig_clip.timeline_start_frame
                orig_duration = orig_clip.timeline_duration_frames

                # Adjust original clip duration
                orig_clip.timeline_duration_frames = offset_frames

                # Compute source PTS offset
                pts_delta = (
                    offset_frames
                    * sequence.fps_denominator
                    * orig_clip.source_stream_timebase_den
                ) // (sequence.fps_numerator * orig_clip.source_stream_timebase_num)

                split_pts = orig_clip.source_in_pts + pts_delta

                # Spawn second clip
                second_clip = Clip(
                    id=new_clip_id,
                    track_id=orig_clip.track_id,
                    asset_id=orig_clip.asset_id,
                    name=f"{orig_clip.name} (Part 2)",
                    timeline_start_frame=split_frame,
                    timeline_duration_frames=orig_duration - offset_frames,
                    source_in_pts=split_pts,
                    source_out_pts=orig_clip.source_out_pts,
                    source_stream_timebase_num=orig_clip.source_stream_timebase_num,
                    source_stream_timebase_den=orig_clip.source_stream_timebase_den,
                    speed_rational_num=orig_clip.speed_rational_num,
                    speed_rational_den=orig_clip.speed_rational_den,
                    volume_db=orig_clip.volume_db,
                    style_payload=orig_clip.style_payload,
                    created_at=utc_now()
                )
                orig_clip.source_out_pts = split_pts
                session.add(second_clip)

        elif op.type == "ripple_trim":
            # Modifies primary clip duration and shifts subsequent clips
            primary_clip = session.get(Clip, op.target_entity_id)
            if primary_clip:
                delta = p["frame_delta"] # e.g. -30 frames
                primary_clip.timeline_duration_frames += delta

                # Shift all subsequent clips on this track
                subsequent_clips = session.execute(
                    select(Clip).where(
                        and_(
                            Clip.track_id == primary_clip.track_id,
                            Clip.timeline_start_frame > primary_clip.timeline_start_frame,
                            Clip.id != primary_clip.id
                        )
                    )
                ).scalars().all()
                for c in subsequent_clips:
                    c.timeline_start_frame += delta

        elif op.type == "set_transform":
            clip = session.get(Clip, op.target_entity_id)
            if clip:
                if "pan_x" in p: clip.transform_pan_x = p["pan_x"]
                if "pan_y" in p: clip.transform_pan_y = p["pan_y"]
                if "scale" in p: clip.transform_scale = p["scale"]
                if "rotation_deg" in p: clip.transform_rotation_deg = p["rotation_deg"]
                if "opacity" in p: clip.opacity = p["opacity"]
                if "blend_mode" in p: clip.blend_mode = p["blend_mode"]

        elif op.type == "set_audio_volume":
            clip = session.get(Clip, op.target_entity_id)
            if clip:
                if "volume_db" in p: clip.volume_db = p["volume_db"]


class RenderJobRepository:
    """Manages distributed render job leases, heartbeats, and safe atomic promotion."""

    @staticmethod
    def create_render_job(
        session: Session,
        project_id: str,
        version_id: str,
        render_config: dict,
        user_id: Optional[str] = None
    ) -> RenderJob:
        """Enqueues a render job with a frozen snapshot of the target version."""
        pv = session.get(ProjectVersion, version_id)
        if not pv:
            raise ValueError(f"ProjectVersion {version_id} does not exist.")

        job_id = f"rnd-{uuid.uuid4().hex[:8]}"
        job = RenderJob(
            id=job_id,
            project_id=project_id,
            user_id=user_id,
            version_id=version_id,
            status="queued",
            progress_percent=0,
            current_stage="queued",
            timeline_snapshot=pv.snapshot_json,
            render_config=render_config,
            created_at=utc_now()
        )
        session.add(job)
        session.flush()
        return job

    @staticmethod
    def claim_worker_lease(
        session: Session,
        job_id: str,
        worker_id: str,
        lease_duration_seconds: int = 180
    ) -> Optional[str]:
        """
        Attempts to acquire an exclusive distributed worker lease.
        Returns the unique lease_token if successful, or None if already claimed.
        """
        lease_token = str(uuid.uuid4())
        now = utc_now()
        expires = now + timedelta(seconds=lease_duration_seconds)

        stmt = (
            update(RenderJob)
            .where(
                and_(
                    RenderJob.id == job_id,
                    or_(
                        RenderJob.status.in_(["queued", "retrying"]),
                        and_(
                            RenderJob.status == "running",
                            RenderJob.lease_expires_at != None,
                            RenderJob.lease_expires_at < now
                        )
                    )
                )
            )
            .values(
                status="running",
                locked_by_worker_id=worker_id,
                lease_token=lease_token,
                lease_expires_at=expires,
                started_at=now
            )
            .execution_options(synchronize_session=False)
        )
        res = session.execute(stmt)
        session.flush()

        if res.rowcount == 1:
            return lease_token
        return None

    @staticmethod
    def refresh_lease_heartbeat(
        session: Session,
        job_id: str,
        lease_token: str,
        extension_seconds: int = 180
    ) -> bool:
        """Worker daemon heartbeat extending lease during active execution."""
        expires = utc_now() + timedelta(seconds=extension_seconds)
        stmt = (
            update(RenderJob)
            .where(
                and_(
                    RenderJob.id == job_id,
                    RenderJob.lease_token == lease_token,
                    RenderJob.status == "running"
                )
            )
            .values(lease_expires_at=expires)
        )
        res = session.execute(stmt)
        session.flush()
        return res.rowcount == 1

    @staticmethod
    def complete_render_job(
        session: Session,
        job_id: str,
        lease_token: str,
        output_uri: str,
        actual_size_bytes: int
    ) -> bool:
        """
        Safely promotes an attempt-specific render to completed status.
        Guarantees that an expired lease worker cannot overwrite a newer attempt.
        """
        stmt = (
            update(RenderJob)
            .where(
                and_(
                    RenderJob.id == job_id,
                    RenderJob.lease_token == lease_token,
                    RenderJob.status == "running"
                )
            )
            .values(
                status="completed",
                output_uri=output_uri,
                actual_size_bytes=actual_size_bytes,
                progress_percent=100,
                current_stage="completed",
                completed_at=utc_now(),
                locked_by_worker_id=None,
                lease_token=None,
                lease_expires_at=None
            )
        )
        res = session.execute(stmt)
        session.flush()
        return res.rowcount == 1

    @staticmethod
    def list_user_render_jobs(
        session: Session,
        user_id: str,
        status_filter: Optional[str] = None,
        project_id: Optional[str] = None
    ) -> List[RenderJob]:
        """Lists all render jobs belonging to a user directly or through their projects."""
        user_proj_subq = select(Project.id).where(and_(Project.user_id == user_id, Project.deleted_at.is_(None)))
        conditions = [
            or_(
                RenderJob.user_id == user_id,
                RenderJob.project_id.in_(user_proj_subq)
            )
        ]
        if status_filter and status_filter.lower() != "all":
            conditions.append(RenderJob.status == status_filter.lower())
        if project_id:
            conditions.append(RenderJob.project_id == project_id)

        stmt = (
            select(RenderJob)
            .where(and_(*conditions))
            .order_by(desc(RenderJob.created_at))
        )
        return list(session.execute(stmt).scalars().all())

    @staticmethod
    def get_render_job(
        session: Session,
        job_id: str,
        user_id: Optional[str] = None
    ) -> Optional[RenderJob]:
        """Gets a render job by ID, optionally verifying ownership."""
        stmt = select(RenderJob).where(RenderJob.id == job_id)
        job = session.execute(stmt).scalar_one_or_none()
        if not job:
            return None
        if user_id:
            user_proj_ids = set(session.execute(
                select(Project.id).where(and_(Project.user_id == user_id, Project.deleted_at.is_(None)))
            ).scalars().all())
            if job.user_id != user_id and job.project_id not in user_proj_ids:
                return None
        return job

    @staticmethod
    def retry_render_job(
        session: Session,
        job_id: str,
        user_id: Optional[str] = None
    ) -> Optional[RenderJob]:
        """Resets a failed or cancelled render job to queued status."""
        job = RenderJobRepository.get_render_job(session, job_id, user_id)
        if not job:
            return None
        job.status = "queued"
        job.progress_percent = 0
        job.current_stage = "queued"
        job.error_message = None
        job.error_details = None
        job.started_at = None
        job.completed_at = None
        job.retry_count = (job.retry_count or 0) + 1
        job.locked_by_worker_id = None
        job.lease_token = None
        job.lease_expires_at = None
        session.flush()
        return job

    @staticmethod
    def cancel_render_job(
        session: Session,
        job_id: str,
        user_id: Optional[str] = None
    ) -> Optional[RenderJob]:
        """Cancels a pending or running render job."""
        job = RenderJobRepository.get_render_job(session, job_id, user_id)
        if not job:
            return None
        if job.status not in ("completed", "failed", "cancelled"):
            job.status = "cancelled"
            job.current_stage = "cancelled"
            job.completed_at = utc_now()
            job.locked_by_worker_id = None
            job.lease_token = None
            job.lease_expires_at = None
            session.flush()
        return job


class MediaAssetRepository:
    """Manages media asset persistence, representations, and source-stream intelligence."""

    @staticmethod
    def create_media_asset(
        session: Session,
        project_id: str,
        original_filename: str,
        content_sha256: str,
        file_size_bytes: int,
        duration_seconds: float,
        width: int = 1920,
        height: int = 1080,
        fps_num: int = 30,
        fps_den: int = 1,
        video_stream_timebase_num: int = 1,
        video_stream_timebase_den: int = 90000,
        audio_stream_timebase_num: Optional[int] = 1,
        audio_stream_timebase_den: Optional[int] = 48000,
        audio_sample_rate: Optional[int] = 48000,
        audio_channels: Optional[int] = 2,
        has_alpha: bool = False,
        user_id: Optional[str] = None
    ) -> MediaAsset:
        asset_id = str(uuid.uuid4())
        asset = MediaAsset(
            id=asset_id,
            project_id=project_id,
            user_id=user_id,
            original_filename=original_filename,
            content_sha256=content_sha256,
            file_size_bytes=file_size_bytes,
            duration_seconds=duration_seconds,
            width=width,
            height=height,
            fps_num=fps_num,
            fps_den=fps_den,
            video_stream_timebase_num=video_stream_timebase_num,
            video_stream_timebase_den=video_stream_timebase_den,
            audio_stream_timebase_num=audio_stream_timebase_num,
            audio_stream_timebase_den=audio_stream_timebase_den,
            audio_sample_rate=audio_sample_rate,
            audio_channels=audio_channels,
            has_alpha=has_alpha,
            indexing_status="ready",
            created_at=utc_now()
        )
        session.add(asset)
        session.flush()
        return asset

    @staticmethod
    def get_project_assets(session: Session, project_id: str) -> List[MediaAsset]:
        return list(
            session.execute(
                select(MediaAsset)
                .where(and_(MediaAsset.project_id == project_id, MediaAsset.deleted_at.is_(None)))
                .order_by(desc(MediaAsset.created_at))
            ).scalars().all()
        )

    @staticmethod
    def get_media_asset(session: Session, asset_id: str) -> Optional[MediaAsset]:
        return session.execute(
            select(MediaAsset).where(and_(MediaAsset.id == asset_id, MediaAsset.deleted_at.is_(None)))
        ).scalar_one_or_none()

    @staticmethod
    def get_user_media_assets(
        session: Session,
        user_id: str,
        search: Optional[str] = None,
        media_type: Optional[str] = None,
        sort_by: str = "created_at",
        sort_dir: str = "desc"
    ) -> List[MediaAsset]:
        """
        Retrieves all active media assets owned by user_id directly or
        through projects owned by the user.
        Supports search by filename, filter by media_type ('video', 'audio', 'image'),
        and sorting.
        """
        user_proj_subq = select(Project.id).where(and_(Project.user_id == user_id, Project.deleted_at.is_(None)))
        conditions = [
            MediaAsset.deleted_at.is_(None),
            or_(
                MediaAsset.user_id == user_id,
                MediaAsset.project_id.in_(user_proj_subq)
            )
        ]

        if search and search.strip():
            term = f"%{search.strip().lower()}%"
            conditions.append(func.lower(MediaAsset.original_filename).like(term))

        query = select(MediaAsset).where(and_(*conditions))

        # Sort order
        if sort_by == "original_filename":
            order_col = MediaAsset.original_filename
        elif sort_by == "file_size_bytes":
            order_col = MediaAsset.file_size_bytes
        elif sort_by == "duration_seconds":
            order_col = MediaAsset.duration_seconds
        else:
            order_col = MediaAsset.created_at

        if sort_dir.lower() == "asc":
            query = query.order_by(asc(order_col))
        else:
            query = query.order_by(desc(order_col))

        assets = list(session.execute(query).scalars().all())

        if media_type and media_type.lower() != "all":
            mt = media_type.lower()
            filtered = []
            for a in assets:
                fn = (a.original_filename or "").lower()
                is_img = any(fn.endswith(ext) for ext in [".png", ".jpg", ".jpeg", ".webp", ".svg", ".gif"]) or a.duration_seconds == 0
                is_audio = any(fn.endswith(ext) for ext in [".mp3", ".wav", ".aac", ".m4a", ".flac", ".ogg"]) or (a.width == 0 and a.height == 0 and a.duration_seconds > 0)
                is_video = not is_img and not is_audio
                
                if mt == "image" and is_img:
                    filtered.append(a)
                elif mt == "audio" and is_audio:
                    filtered.append(a)
                elif mt == "video" and is_video:
                    filtered.append(a)
            return filtered

        return assets

    @staticmethod
    def get_asset_project_references(
        session: Session,
        asset_id: str
    ) -> List[Dict[str, Any]]:
        """
        Queries all active projects whose timelines contain clips referencing this asset.
        """
        stmt = (
            select(
                Project.id,
                Project.title,
                func.count(Clip.id).label("clip_count")
            )
            .select_from(Clip)
            .join(Track, Clip.track_id == Track.id)
            .join(Sequence, Track.sequence_id == Sequence.id)
            .join(Project, Sequence.project_id == Project.id)
            .where(
                and_(
                    Clip.asset_id == asset_id,
                    Project.deleted_at.is_(None)
                )
            )
            .group_by(Project.id, Project.title)
        )
        rows = session.execute(stmt).all()
        return [
            {
                "project_id": r[0],
                "project_name": r[1],
                "clip_count": r[2]
            }
            for r in rows
        ]

    @staticmethod
    def safe_delete_media_asset(
        session: Session,
        asset_id: str,
        user_id: str,
        force: bool = False
    ) -> Tuple[bool, str, List[Dict[str, Any]]]:
        """
        Safely soft-deletes a media asset after checking for active project clip references.
        Returns (success: bool, message: str, referencing_projects: list).
        """
        asset = session.execute(
            select(MediaAsset).where(and_(MediaAsset.id == asset_id, MediaAsset.deleted_at.is_(None)))
        ).scalar_one_or_none()

        if not asset:
            return False, "Asset not found", []

        owns = False
        if asset.user_id == user_id:
            owns = True
        else:
            proj = session.execute(
                select(Project).where(and_(Project.id == asset.project_id, Project.user_id == user_id))
            ).scalar_one_or_none()
            if proj:
                owns = True

        if not owns:
            return False, "Not authorized to delete this asset", []

        references = MediaAssetRepository.get_asset_project_references(session, asset_id)
        if references and not force:
            return False, "Asset is referenced by active project(s)", references

        asset.deleted_at = utc_now()
        session.flush()
        return True, "Asset deleted successfully", references

    @staticmethod
    def get_user_storage_metrics(
        session: Session,
        user_id: str
    ) -> Dict[str, Any]:
        """
        Calculates user storage utilization across active media assets and completed render jobs.
        """
        user = session.get(User, user_id)
        quota_bytes = user.storage_quota_bytes if user else 5368709120

        user_proj_subq = select(Project.id).where(and_(Project.user_id == user_id, Project.deleted_at.is_(None)))
        asset_stmt = (
            select(
                func.count(MediaAsset.id).label("count"),
                func.coalesce(func.sum(MediaAsset.file_size_bytes), 0).label("size")
            )
            .where(
                and_(
                    MediaAsset.deleted_at.is_(None),
                    or_(
                        MediaAsset.user_id == user_id,
                        MediaAsset.project_id.in_(user_proj_subq)
                    )
                )
            )
        )
        asset_res = session.execute(asset_stmt).one()
        asset_count = int(asset_res[0])
        asset_size_bytes = int(asset_res[1])

        render_stmt = (
            select(
                func.count(RenderJob.id).label("count"),
                func.coalesce(func.sum(RenderJob.actual_size_bytes), 0).label("size")
            )
            .where(
                and_(
                    RenderJob.status == "completed",
                    or_(
                        RenderJob.user_id == user_id,
                        RenderJob.project_id.in_(user_proj_subq)
                    )
                )
            )
        )
        render_res = session.execute(render_stmt).one()
        render_count = int(render_res[0])
        render_size_bytes = int(render_res[1])

        total_used_bytes = asset_size_bytes + render_size_bytes
        available_bytes = max(0, quota_bytes - total_used_bytes)
        usage_percent = round((total_used_bytes / quota_bytes) * 100, 1) if quota_bytes > 0 else 0.0

        return {
            "quota_bytes": quota_bytes,
            "total_used_bytes": total_used_bytes,
            "available_bytes": available_bytes,
            "usage_percent": usage_percent,
            "asset_count": asset_count,
            "asset_storage_bytes": asset_size_bytes,
            "render_count": render_count,
            "render_storage_bytes": render_size_bytes
        }

    @staticmethod
    def add_representation(
        session: Session,
        asset_id: str,
        representation_type: str,
        storage_uri: str,
        file_size_bytes: int,
        checksum_sha256: str,
        width: Optional[int] = None,
        height: Optional[int] = None,
        codec: str = "h264",
        is_ready: bool = True
    ) -> MediaRepresentation:
        rep_id = str(uuid.uuid4())
        rep = MediaRepresentation(
            id=rep_id,
            asset_id=asset_id,
            representation_type=representation_type,
            storage_uri=storage_uri,
            file_size_bytes=file_size_bytes,
            checksum_sha256=checksum_sha256,
            width=width,
            height=height,
            codec=codec,
            is_ready=is_ready,
            created_at=utc_now()
        )
        session.add(rep)
        session.flush()
        return rep

    @staticmethod
    def add_transcript_words(
        session: Session,
        asset_id: str,
        words: List[Dict[str, Any]],
        segment_id: Optional[str] = None
    ) -> int:
        """
        Persists transcript word tokens anchored in source audio stream PTS.
        """
        import re
        count = 0
        for w in words:
            word_str = w.get("word", "").strip()
            cleaned = re.sub(r"[^\w\s]", "", word_str).lower().strip()
            tw = TranscriptWord(
                id=str(uuid.uuid4()),
                asset_id=asset_id,
                segment_id=segment_id,
                word=word_str,
                cleaned_word=cleaned,
                start_audio_pts=w.get("start_audio_pts", 0),
                end_audio_pts=w.get("end_audio_pts", 0),
                audio_timebase_num=w.get("audio_timebase_num", 1),
                audio_timebase_den=w.get("audio_timebase_den", 48000),
                confidence=w.get("confidence", 1.0),
                speaker_id=w.get("speaker_id", "SPEAKER_00")
            )
            session.add(tw)
            count += 1
        session.flush()
        return count

    @staticmethod
    def search_transcript_words(
        session: Session,
        project_id: str,
        query_term: str
    ) -> List[TranscriptSearchResult]:
        """
        Searches transcript words anchored in audio stream PTS, calculating
        exact start and end seconds using the asset's stream timebase.
        """
        import re
        cleaned_query = re.sub(r"[^\w\s]", "", query_term).lower().strip()
        stmt = (
            select(TranscriptWord)
            .join(MediaAsset, TranscriptWord.asset_id == MediaAsset.id)
            .where(
                and_(
                    MediaAsset.project_id == project_id,
                    TranscriptWord.cleaned_word == cleaned_query
                )
            )
            .order_by(TranscriptWord.start_audio_pts.asc())
        )
        words = session.execute(stmt).scalars().all()
        results = []
        for w in words:
            tb_num = w.audio_timebase_num or 1
            tb_den = w.audio_timebase_den or 48000
            start_sec = (w.start_audio_pts * tb_num) / tb_den
            end_sec = (w.end_audio_pts * tb_num) / tb_den
            results.append(
                TranscriptSearchResult(
                    asset_id=w.asset_id,
                    word=w.word,
                    cleaned_word=w.cleaned_word,
                    start_audio_pts=w.start_audio_pts,
                    end_audio_pts=w.end_audio_pts,
                    start_seconds=start_sec,
                    end_seconds=end_sec,
                    confidence=w.confidence,
                    speaker_id=w.speaker_id
                )
            )
        return results


class MediaProcessingJobRepository:
    """Manages persistent asynchronous media processing job lifecycles in PostgreSQL."""

    @staticmethod
    def create_job(
        session: Session,
        project_id: str,
        asset_id: str,
        job_type: str = "ingest_pipeline",
        celery_task_id: Optional[str] = None
    ) -> MediaProcessingJob:
        job = MediaProcessingJob(
            id=str(uuid.uuid4()),
            project_id=project_id,
            asset_id=asset_id,
            job_type=job_type,
            status="queued",
            progress_percent=0,
            current_stage="queued",
            celery_task_id=celery_task_id,
            retry_count=0,
            max_retries=3,
            logs_json=[
                {
                    "timestamp": utc_now().isoformat(),
                    "stage": "queued",
                    "message": "Job registered and queued for worker execution.",
                    "level": "info"
                }
            ],
            created_at=utc_now(),
            updated_at=utc_now()
        )
        session.add(job)
        session.flush()
        return job

    @staticmethod
    def get_job(session: Session, job_id: str) -> Optional[MediaProcessingJob]:
        return session.execute(
            select(MediaProcessingJob).where(MediaProcessingJob.id == job_id)
        ).scalar_one_or_none()

    @staticmethod
    def list_jobs(session: Session, project_id: str, limit: int = 50) -> List[MediaProcessingJob]:
        return list(
            session.execute(
                select(MediaProcessingJob)
                .where(MediaProcessingJob.project_id == project_id)
                .order_by(desc(MediaProcessingJob.created_at))
                .limit(limit)
            ).scalars().all()
        )

    @staticmethod
    def update_progress(
        session: Session,
        job_id: str,
        stage: str,
        progress_percent: int,
        log_message: Optional[str] = None,
        log_level: str = "info"
    ) -> bool:
        job = MediaProcessingJobRepository.get_job(session, job_id)
        if not job or job.status in ("completed", "cancelled"):
            return False

        job.status = "running"
        job.current_stage = stage
        job.progress_percent = min(100, max(0, progress_percent))
        job.updated_at = utc_now()

        if log_message:
            logs = list(job.logs_json)
            logs.append({
                "timestamp": utc_now().isoformat(),
                "stage": stage,
                "message": log_message,
                "level": log_level
            })
            job.logs_json = logs

        session.flush()
        return True

    @staticmethod
    def complete_job(
        session: Session,
        job_id: str,
        result_dict: Optional[Dict[str, Any]] = None
    ) -> bool:
        job = MediaProcessingJobRepository.get_job(session, job_id)
        if not job or job.status == "cancelled":
            return False

        job.status = "completed"
        job.current_stage = "ready"
        job.progress_percent = 100
        job.result_json = result_dict
        job.completed_at = utc_now()
        job.updated_at = utc_now()

        logs = list(job.logs_json)
        logs.append({
            "timestamp": utc_now().isoformat(),
            "stage": "ready",
            "message": "Media processing completed successfully. Artifacts ready.",
            "level": "success"
        })
        job.logs_json = logs
        session.flush()
        return True

    @staticmethod
    def fail_job(
        session: Session,
        job_id: str,
        error_message: str
    ) -> bool:
        job = MediaProcessingJobRepository.get_job(session, job_id)
        if not job or job.status == "cancelled":
            return False

        job.status = "failed"
        job.error_message = error_message
        job.updated_at = utc_now()

        logs = list(job.logs_json)
        logs.append({
            "timestamp": utc_now().isoformat(),
            "stage": job.current_stage,
            "message": f"Execution halted: {error_message}",
            "level": "error"
        })
        job.logs_json = logs
        session.flush()
        return True

    @staticmethod
    def cancel_job(session: Session, job_id: str) -> bool:
        job = MediaProcessingJobRepository.get_job(session, job_id)
        if not job or job.status == "completed":
            return False

        job.status = "cancelled"
        job.updated_at = utc_now()
        logs = list(job.logs_json)
        logs.append({
            "timestamp": utc_now().isoformat(),
            "stage": job.current_stage,
            "message": "Job cancelled by user request.",
            "level": "warn"
        })
        job.logs_json = logs
        session.flush()
        return True

    @staticmethod
    def retry_job(session: Session, job_id: str) -> bool:
        job = MediaProcessingJobRepository.get_job(session, job_id)
        if not job:
            return False
        if job.status not in ("failed", "cancelled"):
            return False
        if job.retry_count >= job.max_retries:
            return False

        job.status = "queued"
        job.current_stage = "queued"
        job.progress_percent = 0
        job.error_message = None
        job.retry_count += 1
        job.updated_at = utc_now()

        logs = list(job.logs_json)
        logs.append({
            "timestamp": utc_now().isoformat(),
            "stage": "queued",
            "message": f"Job re-queued for retry attempt {job.retry_count}/{job.max_retries}.",
            "level": "info"
        })
        job.logs_json = logs
        session.flush()
        return True


