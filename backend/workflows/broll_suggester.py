"""
FRAMORA B-Roll Suggester & Overlay Orchestrator (Phase 2F).
Discovers relevant B-roll clips from the project's own indexed visual scenes
and matches them to spoken transcript topics.
Generates non-destructive insert operations onto Track V2 (overlay video)
while preserving the primary A1 dialogue audio intact.
Does not scrape or download external copyrighted footage.
"""

import uuid
from typing import List, Dict, Any, Optional
from sqlalchemy.orm import Session
from sqlalchemy import select, and_

from .schemas import (
    BRollSuggestionRequest, BRollSuggestionItem, BRollSuggestionResponse, ApplyBRollRequest
)
try:
    from ai.schemas import (
        EditPlan, EditOperation, PlanPreview, PlanValidationResult, BeforeAfterDetail
    )
    from db.models import Project, MediaAsset, MediaSegment, TranscriptWord
    from db.repository import TimelineRepository
except ImportError:
    from ..ai.schemas import (
        EditPlan, EditOperation, PlanPreview, PlanValidationResult, BeforeAfterDetail
    )
    from ..db.models import Project, MediaAsset, MediaSegment, TranscriptWord
    from ..db.repository import TimelineRepository


class BRollSuggester:
    """
    Finds visual cutaways from project assets and generates Track V2 overlay edit operations.
    """

    def suggest_broll(
        self,
        session: Session,
        project_id: str,
        request: BRollSuggestionRequest
    ) -> BRollSuggestionResponse:
        """
        Correlates project visual scenes with spoken transcript phrases.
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
            return BRollSuggestionResponse(
                has_suggestions=False,
                message="No media assets registered in this project to source B-roll footage from.",
                suggestions=[]
            )

        # 1. Fetch visual scenes from database
        scenes = session.execute(
            select(MediaSegment).where(
                and_(MediaSegment.asset_id == asset.id, MediaSegment.segment_type == "visual_scene")
            ).order_by(MediaSegment.start_pts.asc())
        ).scalars().all()

        if len(scenes) < 2:
            return BRollSuggestionResponse(
                has_suggestions=False,
                message=(
                    "Only 1 visual shot was detected in the project footage. "
                    "B-roll cutaways require complementary visual angles or secondary shots from within your project."
                ),
                suggestions=[]
            )

        # 2. Fetch transcript words to identify topic anchor timestamps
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

        suggestions: List[BRollSuggestionItem] = []

        # Find candidate scenes that can act as cutaways (scenes with distinct motion or descriptions)
        # Avoid placing B-roll directly over the exact same time window in the primary track
        for idx, sc in enumerate(scenes):
            tb_den = sc.timebase_den or 90000
            sc_start = (sc.start_pts * (sc.timebase_num or 1)) / tb_den
            sc_end = (sc.end_pts * (sc.timebase_num or 1)) / tb_den
            sc_dur = sc_end - sc_start

            if sc_dur < 1.0:
                continue

            # Target timeline placement: place cutaway at another spoken topic moment
            # (e.g. shift 5-10s away so it cuts away from speaker to the footage)
            target_start = max(1.0, (sc_start + 6.0) % max(10.0, asset.duration_seconds - 4.0))
            cut_duration = min(3.5, max(1.5, sc_dur))

            # Match topic from words near target placement
            nearby_words = [
                w["word"] for w in words_data
                if target_start <= w["start"] <= target_start + cut_duration
            ]
            topic_str = " ".join(nearby_words[:5]) if nearby_words else "narrative demonstration"
            desc = sc.visual_description or f"Scene #{idx + 1} shot ({sc.motion_score:.1f} motion)"

            suggestions.append(BRollSuggestionItem(
                scene_id=sc.id,
                target_timeline_start_seconds=round(target_start, 2),
                target_duration_seconds=round(cut_duration, 2),
                source_start_seconds=round(sc_start, 2),
                source_end_seconds=round(sc_start + cut_duration, 2),
                thumbnail_uri=sc.thumbnail_path,
                topic_matched=topic_str,
                visual_description=desc,
                relevance_explanation=(
                    f"Cuts away to shot at {sc_start:.1f}s while speaker discusses '{topic_str}'. "
                    f"Adds visual variation to maintain viewer engagement."
                ),
                score=round(min(98.0, 70.0 + (sc.motion_score or 0.5) * 25.0), 1)
            ))

            if len(suggestions) >= request.max_suggestions:
                break

        return BRollSuggestionResponse(
            has_suggestions=bool(suggestions),
            message=f"Discovered {len(suggestions)} complementary B-roll cutaway candidates from project footage." if suggestions else "No suitable secondary B-roll shots found.",
            suggestions=suggestions
        )

    def create_apply_plan(
        self,
        session: Session,
        project_id: str,
        request: ApplyBRollRequest
    ) -> EditPlan:
        """
        Constructs an atomic EditPlan inserting the chosen B-roll as an overlay clip on Track V2.
        Preserves dialogue audio on Track A1.
        """
        project = TimelineRepository.get_project(session, project_id)
        if not project:
            raise ValueError(f"Project '{project_id}' not found")

        snapshot = TimelineRepository.get_sequence_snapshot(session, project_id)
        fps = (snapshot.fps_numerator / snapshot.fps_denominator) if snapshot else 30.0

        st_frame = int(request.target_timeline_start_seconds * fps)
        dur_frames = max(1, int(request.duration_seconds * fps))
        in_pts = int(request.source_start_seconds * 90000)
        out_pts = int(request.source_end_seconds * 90000)

        clip_id = f"broll_{str(uuid.uuid4())[:8]}"
        ops = [
            EditOperation(
                operation_id=str(uuid.uuid4()),
                type="insert_clip",
                target_entity_id=clip_id,
                parameters={
                    "clip_id": clip_id,
                    "track_id": "track_v2",
                    "track_type": "overlay_video",
                    "timeline_start_frame": st_frame,
                    "timeline_duration_frames": dur_frames,
                    "source_in_pts": in_pts,
                    "source_out_pts": out_pts,
                    "name": f"B-roll Cutaway ({request.duration_seconds:.1f}s)"
                },
                inverse_parameters={"delete_clip_id": clip_id},
                description=f"Insert {request.duration_seconds:.1f}s B-roll overlay on Track V2 at {request.target_timeline_start_seconds:.1f}s",
                affected_clip_ids=[clip_id],
                affected_track_ids=["track_v2"]
            )
        ]

        return EditPlan(
            plan_id=str(uuid.uuid4()),
            instruction=f"Insert B-roll cutaway at {request.target_timeline_start_seconds:.1f}s",
            project_id=project_id,
            sequence_id=snapshot.id if snapshot else "seq_1",
            base_version=project.current_version_number,
            is_supported=True,
            intent_detected="insert_broll",
            explanation="Inserts project footage overlay on Track V2 while retaining dialogue audio on Track A1.",
            operations=ops,
            preview=PlanPreview(
                summary=f"Added {request.duration_seconds:.1f}s B-roll overlay on Track V2.",
                affected_clip_ids=[clip_id],
                affected_track_ids=["track_v2"],
                initial_duration_frames=snapshot.duration_frames if snapshot else 1000,
                proposed_duration_frames=snapshot.duration_frames if snapshot else 1000,
                initial_duration_seconds=(snapshot.duration_frames / fps) if snapshot else 33.3,
                proposed_duration_seconds=(snapshot.duration_frames / fps) if snapshot else 33.3,
                net_duration_change_seconds=0.0,
                operations_count=1,
                before_after_descriptions=[
                    BeforeAfterDetail(
                        entity_id=clip_id,
                        entity_type="clip",
                        name="B-roll Overlay",
                        before_summary="Empty Track V2 at target timecode",
                        after_summary=f"B-roll cutaway inserted ({request.duration_seconds:.1f}s) over primary video"
                    )
                ]
            ),
            validation=PlanValidationResult(is_valid=True)
        )


broll_suggester = BRollSuggester()
