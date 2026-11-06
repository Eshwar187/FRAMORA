"""
FRAMORA Silence & Dead-Air Removal Engine (Phase 2F).
Detects pauses and silent intervals using sub-frame transcript word boundaries.
Preserves natural breathing rhythm buffers (~120ms padding) to prevent syllable clipping.
Produces structured, non-destructive ripple trim operations requiring explicit user approval.
"""

import uuid
from typing import List, Dict, Any, Optional
from sqlalchemy.orm import Session
from sqlalchemy import select, and_

from .schemas import (
    SilenceDetectionRequest, SilenceInterval, SilenceDetectionResponse
)
try:
    from ai.schemas import (
        EditPlan, EditOperation, PlanPreview, PlanValidationResult, BeforeAfterDetail
    )
    from db.models import Project, MediaAsset, TranscriptWord
    from db.schemas import SequenceSnapshot
    from db.repository import TimelineRepository
except ImportError:
    from ..ai.schemas import (
        EditPlan, EditOperation, PlanPreview, PlanValidationResult, BeforeAfterDetail
    )
    from ..db.models import Project, MediaAsset, TranscriptWord
    from ..db.schemas import SequenceSnapshot
    from ..db.repository import TimelineRepository


class SilenceRemover:
    """
    Identifies unnatural dead air and generates non-destructive timeline edit operations.
    """

    def detect_silence(
        self,
        session: Session,
        project_id: str,
        request: SilenceDetectionRequest
    ) -> SilenceDetectionResponse:
        """
        Scans consecutive transcript word tokens to detect silent intervals exceeding threshold.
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

        words_db = session.execute(
            select(TranscriptWord).where(TranscriptWord.asset_id == asset.id).order_by(TranscriptWord.start_audio_pts.asc())
        ).scalars().all()

        if not words_db:
            return SilenceDetectionResponse(
                initial_duration_seconds=asset.duration_seconds,
                total_silence_seconds=0.0,
                projected_duration_seconds=asset.duration_seconds,
                intervals_count=0,
                intervals=[]
            )

        # Convert to seconds
        words: List[Dict[str, Any]] = []
        for w in words_db:
            tb_den = w.audio_timebase_den or 48000
            words.append({
                "word": w.word,
                "start": (w.start_audio_pts * (w.audio_timebase_num or 1)) / tb_den,
                "end": (w.end_audio_pts * (w.audio_timebase_num or 1)) / tb_den
            })

        threshold_sec = request.threshold_seconds
        pad_sec = request.padding_ms / 1000.0

        intervals: List[SilenceInterval] = []
        total_silence = 0.0

        # Check initial gap before first word
        first_word_start = words[0]["start"]
        if first_word_start > threshold_sec + pad_sec:
            cut_start = 0.0
            cut_end = max(0.0, first_word_start - pad_sec)
            dur = cut_end - cut_start
            if dur >= 0.2:
                intervals.append(SilenceInterval(
                    start_seconds=0.0,
                    end_seconds=first_word_start,
                    duration_seconds=round(dur, 3),
                    preceding_word=None,
                    next_word=words[0]["word"],
                    safe_cut_start=round(cut_start, 3),
                    safe_cut_end=round(cut_end, 3)
                ))
                total_silence += dur

        # Check gaps between consecutive words
        for i in range(len(words) - 1):
            w_curr = words[i]
            w_next = words[i + 1]

            gap = w_next["start"] - w_curr["end"]
            if gap >= threshold_sec:
                # Add breath padding
                cut_start = w_curr["end"] + pad_sec
                cut_end = w_next["start"] - pad_sec
                dur = cut_end - cut_start

                if dur >= 0.15:
                    intervals.append(SilenceInterval(
                        start_seconds=round(w_curr["end"], 3),
                        end_seconds=round(w_next["start"], 3),
                        duration_seconds=round(dur, 3),
                        preceding_word=w_curr["word"],
                        next_word=w_next["word"],
                        safe_cut_start=round(cut_start, 3),
                        safe_cut_end=round(cut_end, 3)
                    ))
                    total_silence += dur

        # Check ending gap after last word
        last_word_end = words[-1]["end"]
        if asset.duration_seconds - last_word_end > threshold_sec + pad_sec:
            cut_start = last_word_end + pad_sec
            cut_end = asset.duration_seconds
            dur = cut_end - cut_start
            if dur >= 0.2:
                intervals.append(SilenceInterval(
                    start_seconds=round(last_word_end, 3),
                    end_seconds=round(asset.duration_seconds, 3),
                    duration_seconds=round(dur, 3),
                    preceding_word=words[-1]["word"],
                    next_word=None,
                    safe_cut_start=round(cut_start, 3),
                    safe_cut_end=round(cut_end, 3)
                ))
                total_silence += dur

        projected_duration = max(0.5, asset.duration_seconds - total_silence)

        # Synthesize proposed EditPlan for preview & approval
        plan = self._build_silence_edit_plan(
            session=session,
            project_id=project_id,
            intervals=intervals,
            initial_duration=asset.duration_seconds,
            total_silence=total_silence,
            threshold_sec=threshold_sec
        )

        return SilenceDetectionResponse(
            initial_duration_seconds=round(asset.duration_seconds, 2),
            total_silence_seconds=round(total_silence, 2),
            projected_duration_seconds=round(projected_duration, 2),
            intervals_count=len(intervals),
            intervals=intervals,
            proposed_plan=plan
        )

    def _build_silence_edit_plan(
        self,
        session: Session,
        project_id: str,
        intervals: List[SilenceInterval],
        initial_duration: float,
        total_silence: float,
        threshold_sec: float
    ) -> Optional[EditPlan]:
        """Constructs an atomic EditPlan with ripple-trim operations to excise dead air."""
        if not intervals:
            return None

        snapshot = TimelineRepository.get_sequence_snapshot(session, project_id)
        if not snapshot:
            return None

        project = TimelineRepository.get_project(session, project_id)
        base_ver = project.current_version_number if project else 1
        fps = snapshot.fps_numerator / snapshot.fps_denominator

        ops: List[EditOperation] = []
        for idx, inv in enumerate(intervals):
            in_frame = int(inv.safe_cut_start * fps)
            out_frame = int(inv.safe_cut_end * fps)
            ops.append(EditOperation(
                operation_id=str(uuid.uuid4()),
                type="ripple_trim",
                target_entity_id="clip_v1_001",
                parameters={
                    "cut_start_frame": in_frame,
                    "cut_end_frame": out_frame,
                    "cut_start_seconds": inv.safe_cut_start,
                    "cut_end_seconds": inv.safe_cut_end
                },
                inverse_parameters={
                    "restore_start_frame": in_frame,
                    "restore_end_frame": out_frame
                },
                description=f"Remove {inv.duration_seconds:.2f}s silence between '{inv.preceding_word or 'start'}' and '{inv.next_word or 'end'}'",
                affected_clip_ids=["clip_v1_001"],
                affected_track_ids=["track_v1", "track_a1"]
            ))

        new_duration = max(0.5, initial_duration - total_silence)
        preview = PlanPreview(
            summary=f"Remove {len(intervals)} dead-air pauses (threshold: {threshold_sec:.1f}s). Total trimmed: {total_silence:.2f}s.",
            affected_clip_ids=["clip_v1_001"],
            affected_track_ids=["track_v1", "track_a1"],
            initial_duration_frames=int(initial_duration * fps),
            proposed_duration_frames=int(new_duration * fps),
            initial_duration_seconds=round(initial_duration, 2),
            proposed_duration_seconds=round(new_duration, 2),
            net_duration_change_seconds=round(-total_silence, 2),
            operations_count=len(ops),
            before_after_descriptions=[
                BeforeAfterDetail(
                    entity_id="clip_v1_001",
                    entity_type="clip",
                    name="Master Timeline Audio/Video",
                    before_summary=f"Continuous timeline with {len(intervals)} awkward pauses ({total_silence:.2f}s dead air)",
                    after_summary=f"Tightened conversational flow with natural ~120ms breathing buffers"
                )
            ]
        )

        return EditPlan(
            plan_id=str(uuid.uuid4()),
            instruction=f"Remove {len(intervals)} pauses ({total_silence:.1f}s dead air)",
            project_id=project_id,
            sequence_id=snapshot.id,
            base_version=base_ver,
            is_supported=True,
            intent_detected="remove_silence",
            explanation=f"Identified {len(intervals)} pauses exceeding {threshold_sec:.1f}s. Trims dead air while preserving natural speech rhythm.",
            operations=ops,
            preview=preview,
            validation=PlanValidationResult(is_valid=True)
        )


silence_remover = SilenceRemover()
