"""
FRAMORA Timeline Plan Validator (Phase 2D).
Validates multi-operation AI plans against temporal invariants, source ranges,
track rules, base version locks, and sequential simulation before user approval.
"""

from typing import Dict, List, Set, Any, Optional
try:
    from ai.schemas import EditOperation, PlanValidationResult, EditPlan
    from ai.context_builder import ProjectContext
except ImportError:
    from .schemas import EditOperation, PlanValidationResult, EditPlan
    from .context_builder import ProjectContext


class SimulatedClip:
    """In-memory model of a clip during multi-operation sequential plan simulation."""
    def __init__(
        self,
        clip_id: str,
        track_id: str,
        name: str,
        timeline_start_frame: int,
        timeline_duration_frames: int,
        source_in_pts: int,
        source_out_pts: int,
        source_timebase_num: int,
        source_timebase_den: int,
        asset_id: Optional[str] = None
    ):
        self.id = clip_id
        self.track_id = track_id
        self.name = name
        self.timeline_start_frame = timeline_start_frame
        self.timeline_duration_frames = timeline_duration_frames
        self.source_in_pts = source_in_pts
        self.source_out_pts = source_out_pts
        self.source_timebase_num = source_timebase_num
        self.source_timebase_den = source_timebase_den
        self.asset_id = asset_id

    @property
    def timeline_end_frame(self) -> int:
        return self.timeline_start_frame + self.timeline_duration_frames


class TimelineValidator:
    """Validates structural and temporal invariants of proposed editing operations."""

    @staticmethod
    def validate_plan(
        operations: List[EditOperation],
        context: ProjectContext,
        base_version: int
    ) -> PlanValidationResult:
        errors: List[str] = []
        warnings: List[str] = []

        # 1. Base Version Lock
        if base_version != context.project.current_version_number:
            errors.append(
                f"Timeline base version mismatch: Plan was generated against version {base_version}, "
                f"but active project version is {context.project.current_version_number}. "
                f"Timeline has changed; please regenerate the edit plan."
            )

        if not operations:
            errors.append("Edit plan contains no operations.")
            return PlanValidationResult(is_valid=False, errors=errors, warnings=warnings)

        # 2. Track & Entity Existence
        valid_track_ids = set(context.tracks_by_id.keys())
        valid_track_identifiers = {t.track_identifier.lower(): t.id for t in context.tracks}
        valid_track_types = {t.track_type.lower(): t.id for t in context.tracks}

        def resolve_track(target: str) -> Optional[str]:
            clean = str(target).lower()
            if target in valid_track_ids:
                return target
            if clean in valid_track_identifiers:
                return valid_track_identifiers[clean]
            if clean in valid_track_types:
                return valid_track_types[clean]
            return None

        # 3. Initialize In-Memory Simulation
        simulated_clips: Dict[str, SimulatedClip] = {}
        for c in context.clips:
            simulated_clips[c.id] = SimulatedClip(
                clip_id=c.id,
                track_id=c.track_id,
                name=c.name,
                timeline_start_frame=c.timeline_start_frame,
                timeline_duration_frames=c.timeline_duration_frames,
                source_in_pts=c.source_in_pts,
                source_out_pts=c.source_out_pts,
                source_timebase_num=c.source_stream_timebase_num,
                source_timebase_den=c.source_stream_timebase_den,
                asset_id=c.asset_id
            )

        deleted_clip_ids: Set[str] = set()
        modified_properties: Dict[str, Set[str]] = {}

        # 4. Sequential Step-by-Step Simulation
        for idx, op in enumerate(operations, start=1):
            op_prefix = f"Operation {idx} ({op.type} on '{op.target_entity_id}'):"
            p = op.parameters

            # Check if operating on a deleted clip
            if op.target_entity_id in deleted_clip_ids and op.type != "insert_clip":
                errors.append(f"{op_prefix} Target clip '{op.target_entity_id}' has already been deleted earlier in this plan.")
                continue

            # Contradictory / duplicate check for identical property mutations
            if op.target_entity_id not in modified_properties:
                modified_properties[op.target_entity_id] = set()

            if op.type == "insert_clip":
                # Validate track assignment
                resolved_track = resolve_track(p.get("track_id", ""))
                if not resolved_track:
                    errors.append(f"{op_prefix} Target track '{p.get('track_id')}' does not exist on this timeline.")
                
                # Validate frame timing
                start_frame = p.get("timeline_start_frame", -1)
                duration_frames = p.get("timeline_duration_frames", 0)

                if start_frame < 0:
                    errors.append(f"{op_prefix} timeline_start_frame must be non-negative (received {start_frame}).")
                if duration_frames <= 0:
                    errors.append(f"{op_prefix} timeline_duration_frames must be strictly greater than 0 (received {duration_frames}).")

                # Validate source PTS
                src_in = p.get("source_in_pts", 0)
                src_out = p.get("source_out_pts", 0)
                if src_in < 0 or src_out < 0:
                    errors.append(f"{op_prefix} Source PTS timestamps cannot be negative (in={src_in}, out={src_out}).")
                if src_out > 0 and src_in > src_out:
                    errors.append(f"{op_prefix} source_in_pts ({src_in}) cannot exceed source_out_pts ({src_out}).")

                # Track assignment compatibility
                if resolved_track:
                    track_model = context.tracks_by_id.get(resolved_track)
                    if track_model:
                        style_payload = p.get("style_payload") or {}
                        is_caption = style_payload.get("is_caption") or "caption" in track_model.track_type.lower()
                        if track_model.track_type == "caption" and not is_caption:
                            warnings.append(f"{op_prefix} Inserting non-caption media onto caption track '{track_model.track_identifier}'.")

                # Register in simulation
                if not errors:
                    simulated_clips[op.target_entity_id] = SimulatedClip(
                        clip_id=op.target_entity_id,
                        track_id=resolved_track or p.get("track_id", ""),
                        name=p.get("name", "New Clip"),
                        timeline_start_frame=start_frame,
                        timeline_duration_frames=duration_frames,
                        source_in_pts=src_in,
                        source_out_pts=src_out,
                        source_timebase_num=p.get("source_stream_timebase_num", 1),
                        source_timebase_den=p.get("source_stream_timebase_den", 90000),
                        asset_id=p.get("asset_id")
                    )

            elif op.type == "delete_clip":
                if op.target_entity_id not in simulated_clips:
                    errors.append(f"{op_prefix} Cannot delete clip '{op.target_entity_id}' because it does not exist.")
                else:
                    deleted_clip_ids.add(op.target_entity_id)
                    simulated_clips.pop(op.target_entity_id, None)

            elif op.type == "trim_clip":
                clip = simulated_clips.get(op.target_entity_id)
                if not clip:
                    errors.append(f"{op_prefix} Target clip '{op.target_entity_id}' not found on timeline.")
                else:
                    if "trim" in modified_properties[op.target_entity_id]:
                        warnings.append(f"{op_prefix} Multiple trim operations target clip '{clip.name}'.")
                    modified_properties[op.target_entity_id].add("trim")

                    if "new_start_frame" in p:
                        if p["new_start_frame"] < 0:
                            errors.append(f"{op_prefix} new_start_frame cannot be negative ({p['new_start_frame']}).")
                        clip.timeline_start_frame = p["new_start_frame"]

                    if "new_duration_frames" in p:
                        if p["new_duration_frames"] <= 0:
                            errors.append(f"{op_prefix} new_duration_frames must be > 0 ({p['new_duration_frames']}).")
                        clip.timeline_duration_frames = p["new_duration_frames"]

                    if "new_source_in_pts" in p:
                        if p["new_source_in_pts"] < 0:
                            errors.append(f"{op_prefix} new_source_in_pts cannot be negative ({p['new_source_in_pts']}).")
                        clip.source_in_pts = p["new_source_in_pts"]

                    if "new_source_out_pts" in p:
                        if p["new_source_out_pts"] < 0:
                            errors.append(f"{op_prefix} new_source_out_pts cannot be negative ({p['new_source_out_pts']}).")
                        clip.source_out_pts = p["new_source_out_pts"]

                    if clip.source_out_pts > 0 and clip.source_in_pts > clip.source_out_pts:
                        errors.append(f"{op_prefix} new source_in_pts ({clip.source_in_pts}) exceeds source_out_pts ({clip.source_out_pts}).")

            elif op.type == "move_clip":
                clip = simulated_clips.get(op.target_entity_id)
                if not clip:
                    errors.append(f"{op_prefix} Target clip '{op.target_entity_id}' not found on timeline.")
                else:
                    if "move" in modified_properties[op.target_entity_id]:
                        warnings.append(f"{op_prefix} Clip '{clip.name}' is moved multiple times in this plan.")
                    modified_properties[op.target_entity_id].add("move")

                    if "new_start_frame" in p:
                        if p["new_start_frame"] < 0:
                            errors.append(f"{op_prefix} new_start_frame cannot be negative ({p['new_start_frame']}).")
                        clip.timeline_start_frame = p["new_start_frame"]

                    if "new_track_id" in p:
                        resolved_track = resolve_track(p["new_track_id"])
                        if not resolved_track:
                            errors.append(f"{op_prefix} Target track '{p['new_track_id']}' does not exist.")
                        else:
                            clip.track_id = resolved_track

            elif op.type == "split_clip":
                clip = simulated_clips.get(op.target_entity_id)
                if not clip:
                    errors.append(f"{op_prefix} Target clip '{op.target_entity_id}' not found on timeline.")
                else:
                    split_frame = p.get("split_frame")
                    new_clip_id = p.get("new_clip_id")

                    if split_frame is None or split_frame <= clip.timeline_start_frame or split_frame >= clip.timeline_end_frame:
                        errors.append(
                            f"{op_prefix} split_frame ({split_frame}) must lie strictly between clip boundaries "
                            f"[{clip.timeline_start_frame}, {clip.timeline_end_frame}]."
                        )
                    if not new_clip_id:
                        errors.append(f"{op_prefix} split_clip requires a unique new_clip_id string.")
                    elif new_clip_id in simulated_clips:
                        errors.append(f"{op_prefix} new_clip_id '{new_clip_id}' collides with an existing clip ID.")

                    if not errors and split_frame is not None and new_clip_id:
                        offset = split_frame - clip.timeline_start_frame
                        orig_duration = clip.timeline_duration_frames
                        clip.timeline_duration_frames = offset

                        # Spawn part 2 in simulation
                        simulated_clips[new_clip_id] = SimulatedClip(
                            clip_id=new_clip_id,
                            track_id=clip.track_id,
                            name=f"{clip.name} (Part 2)",
                            timeline_start_frame=split_frame,
                            timeline_duration_frames=orig_duration - offset,
                            source_in_pts=clip.source_in_pts + offset,
                            source_out_pts=clip.source_out_pts,
                            source_timebase_num=clip.source_timebase_num,
                            source_timebase_den=clip.source_timebase_den,
                            asset_id=clip.asset_id
                        )

            elif op.type == "ripple_trim":
                clip = simulated_clips.get(op.target_entity_id)
                if not clip:
                    errors.append(f"{op_prefix} Target clip '{op.target_entity_id}' not found on timeline.")
                else:
                    delta = p.get("frame_delta", 0)
                    if clip.timeline_duration_frames + delta <= 0:
                        errors.append(
                            f"{op_prefix} ripple_trim delta ({delta} frames) would result in a non-positive duration "
                            f"({clip.timeline_duration_frames + delta})."
                        )
                    else:
                        clip.timeline_duration_frames += delta
                        # Shift subsequent clips on same track
                        for other in simulated_clips.values():
                            if other.track_id == clip.track_id and other.timeline_start_frame > clip.timeline_start_frame and other.id != clip.id:
                                other.timeline_start_frame += delta

            elif op.type == "set_audio_volume":
                clip = simulated_clips.get(op.target_entity_id)
                if not clip:
                    errors.append(f"{op_prefix} Target clip '{op.target_entity_id}' not found on timeline.")
                else:
                    vol = p.get("volume_db")
                    if vol is not None and (vol < -60.0 or vol > 12.0):
                        warnings.append(f"{op_prefix} Volume {vol}dB is outside typical nominal broadcast range [-60dB, +12dB].")

            elif op.type == "set_transform":
                clip = simulated_clips.get(op.target_entity_id)
                if not clip:
                    errors.append(f"{op_prefix} Target clip '{op.target_entity_id}' not found on timeline.")
                else:
                    scale = p.get("scale")
                    if scale is not None and scale <= 0:
                        errors.append(f"{op_prefix} Transform scale must be positive ({scale}).")

        is_valid = len(errors) == 0
        return PlanValidationResult(is_valid=is_valid, errors=errors, warnings=warnings)
