"""
FRAMORA Contextual B-Roll & Creative Intelligence Engine (Phase 2J.4).
Discovers relevant B-roll cutaways from project and user library footage,
analyzes spoken dialogue context (actions, concepts, pacing, entities),
evaluates visual coverage gaps (uninterrupted talking heads >7.5s),
and orchestrates non-destructive Track V2 overlays while preserving A1 dialogue intact.
"""

import math
import re
import uuid
from typing import List, Dict, Any, Optional, Tuple, Set
from sqlalchemy.orm import Session
from sqlalchemy import select, and_, or_

from .schemas import (
    BRollSuggestionRequest,
    BRollSuggestionItem,
    BRollSuggestionResponse,
    ApplyBRollRequest,
    ContextualMatchBreakdown,
    BRollCoverageReport,
    BRollCoverageGap,
    BRollCoverageAnalysisRequest,
    BatchApplyBRollRequest,
    BatchApplyBRollResponse,
    BRollOperationRequest
)
try:
    from ai.schemas import (
        EditPlan, EditOperation, PlanPreview, PlanValidationResult, BeforeAfterDetail
    )
    from db.models import Project, MediaAsset, MediaSegment, TranscriptWord, Track, Clip
    from db.schemas import SequenceSnapshot, TrackSchema, ClipSchema, TransformProperties
    from db.repository import TimelineRepository
    from intelligence.visual_analyzer import visual_analyzer
except ImportError:
    from ..ai.schemas import (
        EditPlan, EditOperation, PlanPreview, PlanValidationResult, BeforeAfterDetail
    )
    from ..db.models import Project, MediaAsset, MediaSegment, TranscriptWord, Track, Clip
    from ..db.schemas import SequenceSnapshot, TrackSchema, ClipSchema, TransformProperties
    from ..db.repository import TimelineRepository
    from ..intelligence.visual_analyzer import visual_analyzer


# Key technical and visual domain concept vocabularies
TECH_ACTION_KEYWORDS = {
    "build", "compile", "render", "benchmark", "stream", "optimize", "accelerate",
    "speed", "draw", "animate", "calculate", "debug", "test", "measure", "load",
    "cache", "sync", "scale", "crop", "split", "decode", "process", "deploy", "design"
}

TECH_CONCEPT_KEYWORDS = {
    "neural", "network", "gpu", "hardware", "shader", "timeline", "pts", "frame",
    "canvas", "webcodecs", "audio", "video", "waveform", "memory", "cache", "proxy",
    "algorithm", "architecture", "database", "pipeline", "performance", "fps", "codec",
    "interface", "editor", "model", "server", "worker", "diagram", "code", "latency"
}


class BRollSuggester:
    """
    Contextual B-roll discovery, coverage gap analysis, and Track V2 overlay placement engine.
    """

    def suggest_broll(
        self,
        session: Session,
        project_id: str,
        request: BRollSuggestionRequest
    ) -> BRollSuggestionResponse:
        """
        Analyzes dialogue context and searches user media assets to rank contextual B-roll cutaways.
        """
        project = session.execute(
            select(Project).where(and_(Project.id == project_id, Project.deleted_at.is_(None)))
        ).scalar_one_or_none()
        if not project:
            raise ValueError(f"Project '{project_id}' not found")

        # 1. Fetch project primary asset and optional user library assets
        asset_conditions = [MediaAsset.project_id == project_id]
        if request.include_user_library and project.user_id:
            asset_conditions.append(MediaAsset.user_id == project.user_id)

        assets = session.execute(
            select(MediaAsset).where(
                and_(or_(*asset_conditions), MediaAsset.deleted_at.is_(None))
            )
        ).scalars().all()

        if not assets:
            return BRollSuggestionResponse(
                has_suggestions=False,
                message="No media assets registered to source B-roll footage from.",
                suggestions=[],
                analyzed_dialogue_topics=[]
            )

        asset_map = {a.id: a for a in assets}
        primary_asset = next((a for a in assets if a.project_id == project_id), assets[0])

        # 2. Fetch transcript words for the primary asset (or active timeline)
        words_db = session.execute(
            select(TranscriptWord)
            .where(TranscriptWord.asset_id == primary_asset.id)
            .order_by(TranscriptWord.start_audio_pts.asc())
        ).scalars().all()

        words_data: List[Dict[str, Any]] = []
        for w in words_db:
            tb_den = w.audio_timebase_den or 48000
            words_data.append({
                "word": w.word,
                "start": (w.start_audio_pts * (w.audio_timebase_num or 1)) / tb_den,
                "end": (w.end_audio_pts * (w.audio_timebase_num or 1)) / tb_den,
                "confidence": getattr(w, "confidence", 0.95)
            })

        # 3. Fetch visual scenes across all eligible assets
        asset_ids = list(asset_map.keys())
        scenes_db = session.execute(
            select(MediaSegment).where(
                and_(
                    MediaSegment.asset_id.in_(asset_ids),
                    MediaSegment.segment_type == "visual_scene"
                )
            ).order_by(MediaSegment.start_pts.asc())
        ).scalars().all()

        if not scenes_db:
            return BRollSuggestionResponse(
                has_suggestions=False,
                message="No visual scene segments indexed in media library. Ingest footage with visual indexing to enable B-roll recommendations.",
                suggestions=[],
                analyzed_dialogue_topics=[]
            )

        # 4. Group spoken transcript into topical windows
        dialogue_windows = self._extract_dialogue_windows(
            words=words_data,
            source_duration=primary_asset.duration_seconds,
            range_start=request.target_timeline_range_start,
            range_end=request.target_timeline_range_end,
            topic_filter=request.dialogue_topic_filter
        )

        analyzed_topics = [w["topic_label"] for w in dialogue_windows if w.get("topic_label")]
        suggestions: List[BRollSuggestionItem] = []
        used_scene_ids: Set[str] = set()

        # 5. Evaluate scenes for each dialogue window
        for win in dialogue_windows:
            win_start = win["start"]
            win_end = win["end"]
            win_topic = win["topic_label"]
            win_text = win["text"]
            win_actions = win["actions"]
            win_concepts = win["concepts"]
            win_entities = win["entities"]

            best_candidate_for_window: Optional[BRollSuggestionItem] = None
            best_composite_score = -1.0

            for sc in scenes_db:
                tb_num = sc.timebase_num or 1
                tb_den = sc.timebase_den or 90000
                sc_start = (sc.start_pts * tb_num) / tb_den
                sc_end = (sc.end_pts * tb_num) / tb_den
                sc_dur = sc_end - sc_start

                if sc_dur < request.min_cutaway_duration:
                    continue

                # Anti-self-overlap: Do not place the same scene if it's currently on primary track at this exact time
                if sc.asset_id == primary_asset.id and abs(sc_start - win_start) < 2.5:
                    continue

                # Determine cutaway duration (clamp between min/max request bounds)
                cut_dur = min(request.max_cutaway_duration, max(request.min_cutaway_duration, sc_dur))
                source_end = sc_start + cut_dur

                # Score contextual match
                score_res = self._score_contextual_match(
                    dialogue_text=win_text,
                    dialogue_actions=win_actions,
                    dialogue_concepts=win_concepts,
                    scene=sc,
                    cutaway_duration=cut_dur,
                    is_already_used=(sc.id in used_scene_ids)
                )

                if score_res.composite_score > best_composite_score:
                    best_composite_score = score_res.composite_score
                    parent_asset = asset_map.get(sc.asset_id)
                    parent_name = parent_asset.original_filename if parent_asset else "Library Footage"

                    # Determine evidence type honestly
                    evidence_type = "visual_tag_match"
                    if getattr(visual_analyzer, "open_clip_available", False) and sc.visual_embeddings:
                        evidence_type = "neural_embedding"
                    elif win_actions and any(a in (sc.visual_description or "").lower() for a in win_actions):
                        evidence_type = "semantic_concept"
                    elif sc.visual_tags and any(t in win_text.lower() for t in sc.visual_tags):
                        evidence_type = "visual_tag_match"
                    elif sc.transcript_text and win_topic.lower() in sc.transcript_text.lower():
                        evidence_type = "aligned_dialogue"
                    else:
                        evidence_type = "motion_heuristic"

                    limitations_note = None
                    if not getattr(visual_analyzer, "open_clip_available", False):
                        limitations_note = "Computed via local lexical topic matching, action keywords and motion heuristics (open_clip neural vector unavailable)."

                    # Match explanation
                    desc_summary = sc.visual_description or f"Scene with {sc.motion_score:.2f} motion"
                    explanation = (
                        f"Contextual cutaway: '{desc_summary[:45]}' complements dialogue topic '{win_topic}'. "
                        f"Maintains viewer engagement while speech continues on Track A1."
                    )

                    best_candidate_for_window = BRollSuggestionItem(
                        suggestion_id=str(uuid.uuid4()),
                        scene_id=sc.id,
                        source_asset_id=sc.asset_id,
                        source_asset_name=parent_name,
                        target_timeline_start_seconds=round(win_start, 2),
                        target_duration_seconds=round(cut_dur, 2),
                        source_start_seconds=round(sc_start, 2),
                        source_end_seconds=round(source_end, 2),
                        source_in_pts=int(sc_start * 90000),
                        source_out_pts=int(source_end * 90000),
                        thumbnail_uri=sc.thumbnail_path,
                        topic_matched=win_topic,
                        extracted_entities=win_entities[:5],
                        visual_description=desc_summary,
                        relevance_explanation=explanation,
                        evidence_type=evidence_type,
                        known_limitations=limitations_note,
                        scoring_breakdown=score_res,
                        score=round(score_res.composite_score, 1)
                    )

            if best_candidate_for_window and best_candidate_for_window.score >= 50.0:
                suggestions.append(best_candidate_for_window)
                used_scene_ids.add(best_candidate_for_window.scene_id)

            if len(suggestions) >= request.max_suggestions:
                break

        # Sort suggestions by composite score descending
        suggestions.sort(key=lambda s: s.score, reverse=True)

        return BRollSuggestionResponse(
            has_suggestions=bool(suggestions),
            message=(
                f"Discovered {len(suggestions)} contextual B-roll cutaway candidates matched to dialogue."
                if suggestions else "No suitable secondary B-roll shots found for the specified dialogue window."
            ),
            suggestions=suggestions,
            analyzed_dialogue_topics=list(dict.fromkeys(analyzed_topics))
        )

    def analyze_coverage(
        self,
        session: Session,
        project_id: str,
        request: BRollCoverageAnalysisRequest
    ) -> BRollCoverageReport:
        """
        Scans sequence timeline tracks to detect uninterrupted talking heads and coverage gaps.
        Returns actionable recommendations with pre-matched candidate B-roll.
        """
        project = TimelineRepository.get_project(session, project_id)
        if not project:
            raise ValueError(f"Project '{project_id}' not found")

        snapshot = TimelineRepository.get_sequence_snapshot(session, project_id)
        if not snapshot:
            raise ValueError(f"No active timeline sequence snapshot found for project '{project_id}'")

        fps = (snapshot.fps_numerator / snapshot.fps_denominator) if snapshot else 30.0
        total_duration_sec = snapshot.duration_seconds if snapshot.duration_seconds > 0 else 30.0

        # Locate tracks V1 and V2
        track_v1 = next((t for t in snapshot.tracks if t.track_identifier == "V1" or t.track_type == "exclusive_video"), None)
        track_v2 = next((t for t in snapshot.tracks if t.track_identifier == "V2" or t.track_type == "overlay_video"), None)

        # Collect occupied intervals on Track V2 (overlay B-roll)
        broll_intervals: List[Tuple[float, float]] = []
        if track_v2:
            for clip in track_v2.clips:
                c_st = clip.timeline_start_frame / fps
                c_dur = clip.timeline_duration_frames / fps
                broll_intervals.append((c_st, c_st + c_dur))
        broll_intervals.sort(key=lambda x: x[0])

        # Merge overlapping B-roll intervals
        merged_broll: List[Tuple[float, float]] = []
        for st, en in broll_intervals:
            if not merged_broll or st > merged_broll[-1][1]:
                merged_broll.append((st, en))
            else:
                merged_broll[-1] = (merged_broll[-1][0], max(merged_broll[-1][1], en))

        total_broll_sec = sum(en - st for st, en in merged_broll)
        total_talking_head_sec = max(0.0, total_duration_sec - total_broll_sec)
        coverage_pct = round((total_broll_sec / max(1.0, total_duration_sec)) * 100.0, 1)

        # Compute gaps: talking-head segments where V1 is running without V2 overlay
        gaps: List[BRollCoverageGap] = []
        pointer = 0.0
        longest_stretch = 0.0

        threshold = request.max_talking_head_threshold_seconds

        all_empty_intervals: List[Tuple[float, float]] = []
        for b_st, b_en in merged_broll:
            if b_st > pointer:
                all_empty_intervals.append((pointer, b_st))
            pointer = max(pointer, b_en)
        if pointer < total_duration_sec:
            all_empty_intervals.append((pointer, total_duration_sec))

        # Fetch transcript words for topic matching inside gaps
        primary_asset = session.execute(
            select(MediaAsset).where(and_(MediaAsset.project_id == project_id, MediaAsset.deleted_at.is_(None)))
        ).scalars().first()

        words_data: List[Dict[str, Any]] = []
        if primary_asset:
            words_db = session.execute(
                select(TranscriptWord)
                .where(TranscriptWord.asset_id == primary_asset.id)
                .order_by(TranscriptWord.start_audio_pts.asc())
            ).scalars().all()
            for w in words_db:
                tb_den = w.audio_timebase_den or 48000
                words_data.append({
                    "word": w.word,
                    "start": (w.start_audio_pts * (w.audio_timebase_num or 1)) / tb_den,
                    "end": (w.end_audio_pts * (w.audio_timebase_num or 1)) / tb_den
                })

        for gap_st, gap_en in all_empty_intervals:
            gap_dur = gap_en - gap_st
            if gap_dur > longest_stretch:
                longest_stretch = gap_dur

            if gap_dur >= threshold:
                # Spoken words in gap
                gap_words = [w["word"] for w in words_data if gap_st <= w["start"] <= gap_en]
                spoken_text = " ".join(gap_words) if gap_words else "Continuous talking head dialogue."
                topic = " ".join(gap_words[:6]) if gap_words else "Monologue explanation"

                urgency = "high" if gap_dur >= 12.0 else "medium"
                action_text = f"Insert a {min(4.5, gap_dur * 0.5):.1f}s cutaway shot between {gap_st:.1f}s and {gap_en:.1f}s to break up visual monotony."

                # Fetch candidate for this specific gap
                rec_res = self.suggest_broll(
                    session=session,
                    project_id=project_id,
                    request=BRollSuggestionRequest(
                        max_suggestions=1,
                        target_timeline_range_start=gap_st,
                        target_timeline_range_end=gap_en,
                        include_user_library=request.include_user_library
                    )
                )
                recommended = rec_res.suggestions[0] if rec_res.suggestions else None

                gaps.append(BRollCoverageGap(
                    gap_id=str(uuid.uuid4()),
                    timeline_start_seconds=round(gap_st, 2),
                    timeline_end_seconds=round(gap_en, 2),
                    duration_seconds=round(gap_dur, 2),
                    dialogue_topic=topic,
                    spoken_text=spoken_text[:120] + ("..." if len(spoken_text) > 120 else ""),
                    issue_type="uninterrupted_talking_head",
                    urgency=urgency,
                    suggested_action=action_text,
                    recommended_suggestion=recommended
                ))

        # Overall pacing assessment
        if coverage_pct >= 35.0 and longest_stretch <= 8.0:
            assessment = "Excellent visual variety. Cutaways are well-spaced with minimal talking-head fatigue."
            diversity_score = 92.0
        elif coverage_pct >= 20.0:
            assessment = "Good pacing, but contains several unbroken monologue segments that could benefit from contextual overlays."
            diversity_score = 75.0
        else:
            assessment = "High visual fatigue risk. Long stretches of talking-head video with little or no B-roll coverage."
            diversity_score = max(25.0, 45.0 - (len(gaps) * 5.0))

        return BRollCoverageReport(
            project_id=project_id,
            timeline_duration_seconds=round(total_duration_sec, 2),
            talking_head_duration_seconds=round(total_talking_head_sec, 2),
            broll_duration_seconds=round(total_broll_sec, 2),
            broll_coverage_percentage=coverage_pct,
            talking_head_longest_stretch_seconds=round(longest_stretch, 2),
            total_gaps_count=len(gaps),
            gaps=gaps,
            overall_pacing_assessment=assessment,
            visual_diversity_score=round(diversity_score, 1)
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
                    "asset_id": request.source_asset_id,
                    "track_id": request.track_id or "V2",
                    "track_type": "overlay_video",
                    "timeline_start_frame": st_frame,
                    "timeline_duration_frames": dur_frames,
                    "source_in_pts": in_pts,
                    "source_out_pts": out_pts,
                    "pan_x": request.pan_x,
                    "pan_y": request.pan_y,
                    "scale": request.scale,
                    "opacity": request.opacity,
                    "name": f"B-roll Cutaway ({request.duration_seconds:.1f}s)"
                },
                inverse_parameters={"delete_clip_id": clip_id},
                description=f"Insert {request.duration_seconds:.1f}s B-roll overlay on Track {request.track_id or 'V2'} at {request.target_timeline_start_seconds:.1f}s",
                affected_clip_ids=[clip_id],
                affected_track_ids=[request.track_id or "V2", "track_v2"]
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
            explanation="Inserts footage overlay on Track V2 while retaining primary dialogue audio on Track A1.",
            operations=ops,
            preview=PlanPreview(
                summary=f"Added {request.duration_seconds:.1f}s B-roll overlay on Track V2.",
                affected_clip_ids=[clip_id],
                affected_track_ids=[request.track_id or "V2", "track_v2"],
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
                        before_summary="Primary video without overlay cutaway",
                        after_summary=f"B-roll cutaway inserted ({request.duration_seconds:.1f}s) on Track V2"
                    )
                ]
            ),
            validation=PlanValidationResult(is_valid=True)
        )

    def batch_apply_broll(
        self,
        session: Session,
        project_id: str,
        request: BatchApplyBRollRequest
    ) -> BatchApplyBRollResponse:
        """
        Applies multiple accepted B-roll recommendations in a single atomic update.
        Guarantees that Track V2 exists, places clips, and increments version checkpoint.
        """
        project = TimelineRepository.get_project(session, project_id)
        if not project:
            raise ValueError(f"Project '{project_id}' not found")

        snapshot = TimelineRepository.get_sequence_snapshot(session, project_id)
        if not snapshot:
            raise ValueError(f"No active timeline sequence snapshot found for project '{project_id}'")

        fps = (snapshot.fps_numerator / snapshot.fps_denominator) if snapshot else 30.0

        # Find or create Track V2
        tracks_copy: List[TrackSchema] = [t.model_copy(deep=True) for t in snapshot.tracks]
        track_v2 = next((t for t in tracks_copy if t.track_identifier == "V2"), None)
        if not track_v2:
            track_v2 = TrackSchema(
                id=str(uuid.uuid4()),
                track_identifier="V2",
                track_type="overlay_video",
                z_index=2,
                clips=[]
            )
            tracks_copy.append(track_v2)

        applied_count = 0
        ops_list: List[EditOperation] = []

        for item in request.items:
            st_frame = int(item.target_timeline_start_seconds * fps)
            dur_frames = max(1, int(item.duration_seconds * fps))
            in_pts = int(item.source_start_seconds * 90000)
            out_pts = int(item.source_end_seconds * 90000)
            clip_id = f"broll_{str(uuid.uuid4())[:8]}"

            new_clip = ClipSchema(
                id=clip_id,
                track_id=track_v2.id,
                asset_id=item.source_asset_id,
                name=f"B-Roll ({item.duration_seconds:.1f}s)",
                timeline_start_frame=st_frame,
                timeline_duration_frames=dur_frames,
                source_in_pts=in_pts,
                source_out_pts=out_pts,
                source_stream_timebase_num=1,
                source_stream_timebase_den=90000,
                transform=TransformProperties(
                    pan_x=item.pan_x,
                    pan_y=item.pan_y,
                    scale=item.scale,
                    opacity=item.opacity
                )
            )
            track_v2.clips.append(new_clip)
            applied_count += 1

            ops_list.append(EditOperation(
                operation_id=str(uuid.uuid4()),
                type="insert_clip",
                target_entity_id=clip_id,
                parameters={
                    "clip_id": clip_id,
                    "track_id": track_v2.id,
                    "timeline_start_frame": st_frame,
                    "timeline_duration_frames": dur_frames,
                    "source_in_pts": in_pts,
                    "source_out_pts": out_pts
                },
                inverse_parameters={"delete_clip_id": clip_id},
                description=f"Batch placed B-roll at {item.target_timeline_start_seconds:.1f}s ({item.duration_seconds:.1f}s)",
                affected_clip_ids=[clip_id],
                affected_track_ids=[track_v2.id]
            ))

        # Sort Track V2 clips by timeline_start_frame
        track_v2.clips.sort(key=lambda c: c.timeline_start_frame)

        # Update snapshot and persist to database
        new_snapshot = SequenceSnapshot(
            id=snapshot.id,
            project_id=project_id,
            version_number=project.current_version_number + 1,
            name=snapshot.name,
            fps_numerator=snapshot.fps_numerator,
            fps_denominator=snapshot.fps_denominator,
            width=snapshot.width,
            height=snapshot.height,
            sample_rate=snapshot.sample_rate,
            duration_frames=snapshot.duration_frames,
            tracks=tracks_copy
        )

        proj, new_ver = TimelineRepository.save_timeline_state(
            session=session,
            project_id=project_id,
            snapshot=new_snapshot,
            change_summary=f"Batch applied {applied_count} B-roll cutaway placements onto Track V2",
            created_by="broll_creative_intelligence"
        )

        plan = EditPlan(
            plan_id=str(uuid.uuid4()),
            instruction=f"Batch applied {applied_count} contextual B-roll cutaways",
            project_id=project_id,
            sequence_id=snapshot.id,
            base_version=project.current_version_number,
            is_supported=True,
            intent_detected="batch_broll",
            explanation=f"Applied {applied_count} non-destructive B-roll cutaways to Track V2.",
            operations=ops_list,
            preview=PlanPreview(
                summary=f"Batch placed {applied_count} B-roll overlays.",
                affected_clip_ids=[op.target_entity_id for op in ops_list],
                affected_track_ids=[track_v2.id],
                initial_duration_frames=snapshot.duration_frames,
                proposed_duration_frames=snapshot.duration_frames,
                initial_duration_seconds=snapshot.duration_seconds,
                proposed_duration_seconds=snapshot.duration_seconds,
                net_duration_change_seconds=0.0,
                operations_count=applied_count,
                before_after_descriptions=[]
            ),
            validation=PlanValidationResult(is_valid=True)
        )

        return BatchApplyBRollResponse(
            project_id=project_id,
            applied_count=applied_count,
            sequence_id=snapshot.id,
            version_number=new_ver.version_number,
            edit_plan=plan
        )

    def execute_broll_operation(
        self,
        session: Session,
        project_id: str,
        request: BRollOperationRequest
    ) -> EditPlan:
        """
        Executes interactive visual B-roll operations: insert, replace, trim, adjust_transform, remove.
        """
        project = TimelineRepository.get_project(session, project_id)
        if not project:
            raise ValueError(f"Project '{project_id}' not found")

        snapshot = TimelineRepository.get_sequence_snapshot(session, project_id)
        if not snapshot:
            raise ValueError(f"Snapshot not found for project '{project_id}'")

        fps = (snapshot.fps_numerator / snapshot.fps_denominator) if snapshot else 30.0
        target_track = request.target_track_id or "V2"

        ops: List[EditOperation] = []

        if request.operation == "insert":
            if not request.replacement_suggestion:
                raise ValueError("replacement_suggestion required for insert operation")
            return self.create_apply_plan(session, project_id, request.replacement_suggestion)

        elif request.operation == "replace":
            if not request.clip_id or not request.replacement_suggestion:
                raise ValueError("clip_id and replacement_suggestion required for replace operation")
            item = request.replacement_suggestion
            in_pts = int(item.source_start_seconds * 90000)
            out_pts = int(item.source_end_seconds * 90000)

            ops.append(EditOperation(
                operation_id=str(uuid.uuid4()),
                type="trim_clip",
                target_entity_id=request.clip_id,
                parameters={
                    "clip_id": request.clip_id,
                    "asset_id": item.source_asset_id,
                    "source_in_pts": in_pts,
                    "source_out_pts": out_pts,
                    "name": f"B-Roll: {item.topic_matched[:20]}"
                },
                description=f"Replaced B-roll clip {request.clip_id} with scene {item.scene_id}",
                affected_clip_ids=[request.clip_id],
                affected_track_ids=[target_track]
            ))

        elif request.operation == "trim":
            if not request.clip_id:
                raise ValueError("clip_id required for trim operation")
            params: Dict[str, Any] = {"clip_id": request.clip_id}
            if request.new_timeline_start_seconds is not None:
                params["timeline_start_frame"] = int(request.new_timeline_start_seconds * fps)
            if request.new_duration_seconds is not None:
                params["timeline_duration_frames"] = int(request.new_duration_seconds * fps)

            ops.append(EditOperation(
                operation_id=str(uuid.uuid4()),
                type="trim_clip",
                target_entity_id=request.clip_id,
                parameters=params,
                description=f"Trimmed B-roll clip {request.clip_id}",
                affected_clip_ids=[request.clip_id],
                affected_track_ids=[target_track]
            ))

        elif request.operation == "adjust_transform":
            if not request.clip_id:
                raise ValueError("clip_id required for adjust_transform operation")
            trans_params = {
                "clip_id": request.clip_id,
                "pan_x": request.pan_x if request.pan_x is not None else 0.0,
                "pan_y": request.pan_y if request.pan_y is not None else 0.0,
                "scale": request.scale if request.scale is not None else 1.0,
                "opacity": request.opacity if request.opacity is not None else 1.0
            }
            ops.append(EditOperation(
                operation_id=str(uuid.uuid4()),
                type="set_transform",
                target_entity_id=request.clip_id,
                parameters=trans_params,
                description=f"Adjusted transform for B-roll clip {request.clip_id} (scale={trans_params['scale']}, opacity={trans_params['opacity']})",
                affected_clip_ids=[request.clip_id],
                affected_track_ids=[target_track]
            ))

        elif request.operation == "remove":
            if not request.clip_id:
                raise ValueError("clip_id required for remove operation")
            ops.append(EditOperation(
                operation_id=str(uuid.uuid4()),
                type="delete_clip",
                target_entity_id=request.clip_id,
                parameters={"clip_id": request.clip_id, "track_id": target_track},
                description=f"Removed B-roll clip {request.clip_id} from {target_track}",
                affected_clip_ids=[request.clip_id],
                affected_track_ids=[target_track]
            ))

        return EditPlan(
            plan_id=str(uuid.uuid4()),
            instruction=f"Execute {request.operation} on B-roll",
            project_id=project_id,
            sequence_id=snapshot.id,
            base_version=project.current_version_number,
            is_supported=True,
            intent_detected=f"broll_{request.operation}",
            explanation=f"Executed {request.operation} on Track {target_track}.",
            operations=ops,
            preview=PlanPreview(
                summary=f"B-roll {request.operation} staged for execution.",
                affected_clip_ids=[request.clip_id] if request.clip_id else [],
                affected_track_ids=[target_track],
                initial_duration_frames=snapshot.duration_frames,
                proposed_duration_frames=snapshot.duration_frames,
                initial_duration_seconds=snapshot.duration_seconds,
                proposed_duration_seconds=snapshot.duration_seconds,
                net_duration_change_seconds=0.0,
                operations_count=len(ops),
                before_after_descriptions=[]
            ),
            validation=PlanValidationResult(is_valid=True)
        )

    # -------------------------------------------------------------------------
    # Internal Scoring & Natural Language Helper Methods
    # -------------------------------------------------------------------------

    def _extract_dialogue_windows(
        self,
        words: List[Dict[str, Any]],
        source_duration: float,
        range_start: Optional[float] = None,
        range_end: Optional[float] = None,
        topic_filter: Optional[str] = None
    ) -> List[Dict[str, Any]]:
        """
        Groups transcript words into cohesive semantic dialogue blocks (approx 4.0 - 8.0s).
        Extracts key action verbs, concepts, and named entities.
        """
        if not words:
            # Fallback when transcript is missing: split timeline into synthetic windows
            win_dur = 6.0
            total_sec = max(10.0, source_duration)
            synthetic = []
            curr = 0.0
            while curr < total_sec:
                synthetic.append({
                    "start": curr,
                    "end": min(total_sec, curr + win_dur),
                    "text": "Visual demonstration sequence",
                    "topic_label": "Visual Overview",
                    "actions": ["demonstrate", "present"],
                    "concepts": ["overview", "workflow"],
                    "entities": ["presentation"]
                })
                curr += win_dur
            return synthetic

        # Filter by requested range if provided
        filtered_words = [
            w for w in words
            if (range_start is None or w["end"] >= range_start) and
               (range_end is None or w["start"] <= range_end)
        ]
        if not filtered_words:
            filtered_words = words

        windows: List[Dict[str, Any]] = []
        current_chunk: List[Dict[str, Any]] = []
        chunk_start = filtered_words[0]["start"]

        for w in filtered_words:
            current_chunk.append(w)
            dur = w["end"] - chunk_start
            # Split on punctuation or duration threshold
            has_punc = any(w["word"].endswith(p) for p in [".", "?", "!", ";"])
            if (dur >= 4.0 and has_punc) or dur >= 8.5:
                w_text = " ".join([cw["word"] for cw in current_chunk])
                actions, concepts, entities = self._extract_concepts(w_text)
                topic = self._generate_topic_label(w_text, concepts, actions)

                if not topic_filter or topic_filter.lower() in w_text.lower():
                    windows.append({
                        "start": chunk_start,
                        "end": w["end"],
                        "text": w_text,
                        "topic_label": topic,
                        "actions": actions,
                        "concepts": concepts,
                        "entities": entities
                    })
                current_chunk = []
                chunk_start = w["end"]

        # Remaining words
        if current_chunk:
            w_text = " ".join([cw["word"] for cw in current_chunk])
            actions, concepts, entities = self._extract_concepts(w_text)
            topic = self._generate_topic_label(w_text, concepts, actions)
            if not topic_filter or topic_filter.lower() in w_text.lower():
                windows.append({
                    "start": chunk_start,
                    "end": current_chunk[-1]["end"],
                    "text": w_text,
                    "topic_label": topic,
                    "actions": actions,
                    "concepts": concepts,
                    "entities": entities
                })

        return windows

    def _extract_concepts(self, text: str) -> Tuple[List[str], List[str], List[str]]:
        """Extracts actions, concepts, and capitalized entities from text."""
        tokens = re.findall(r'\b[A-Za-z0-9_-]+\b', text)
        clean_tokens = [t.lower() for t in tokens]

        actions = [t for t in clean_tokens if t in TECH_ACTION_KEYWORDS]
        concepts = [t for t in clean_tokens if t in TECH_CONCEPT_KEYWORDS]
        entities = [t for t in tokens if len(t) > 2 and t[0].isupper() and t.lower() not in {"the", "this", "that", "there", "then", "when", "why", "how", "what", "first", "next"}]

        return list(dict.fromkeys(actions)), list(dict.fromkeys(concepts)), list(dict.fromkeys(entities))

    def _generate_topic_label(self, text: str, concepts: List[str], actions: List[str]) -> str:
        """Synthesizes a short, human-readable dialogue topic label."""
        if concepts and actions:
            return f"{actions[0].capitalize()} {concepts[0].capitalize()}"
        elif concepts:
            return f"{concepts[0].capitalize()} Architecture"
        elif actions:
            return f"{actions[0].capitalize()} Demonstration"
        else:
            words = text.split()
            return " ".join(words[:4]).capitalize() if words else "Discussion Topic"

    def _score_contextual_match(
        self,
        dialogue_text: str,
        dialogue_actions: List[str],
        dialogue_concepts: List[str],
        scene: Any,
        cutaway_duration: float,
        is_already_used: bool
    ) -> ContextualMatchBreakdown:
        """
        Evaluates contextual relevance across semantic, action, motion, pacing, and freshness facets.
        """
        # 1. Semantic relevance
        desc = (scene.visual_description or "").lower()
        tags = [t.lower() for t in (scene.visual_tags or [])]
        dialogue_lower = dialogue_text.lower()

        matched_concepts = [c for c in dialogue_concepts if c in desc or any(c in t for t in tags)]
        concept_ratio = len(matched_concepts) / max(1, len(dialogue_concepts)) if dialogue_concepts else 0.5
        semantic_score = min(100.0, 50.0 + (concept_ratio * 45.0))

        # Vector similarity boost if open_clip is available
        if getattr(visual_analyzer, "open_clip_available", False) and scene.visual_embeddings:
            query_vec = visual_analyzer.generate_text_embedding(dialogue_text[:120])
            emb_vec = scene.visual_embeddings[0].embedding
            cos_sim = visual_analyzer.compute_cosine_similarity(query_vec, emb_vec)
            semantic_score = round(max(semantic_score, cos_sim * 100.0), 1)

        # 2. Action concept score
        matched_actions = [a for a in dialogue_actions if a in desc or any(a in t for t in tags)]
        action_score = 70.0 if not dialogue_actions else min(100.0, 40.0 + (len(matched_actions) * 30.0))

        # 3. Visual motion score (dynamic scenes reward B-roll cutaway value)
        motion_raw = getattr(scene, "motion_score", 0.5) or 0.5
        visual_motion_score = min(100.0, max(20.0, motion_raw * 100.0))

        # 4. Shot pacing score (ideal duration is 2.5s to 4.5s)
        if 2.0 <= cutaway_duration <= 4.5:
            pacing_score = 95.0
        elif cutaway_duration < 2.0:
            pacing_score = max(50.0, 95.0 - (2.0 - cutaway_duration) * 30.0)
        else:
            pacing_score = max(50.0, 95.0 - (cutaway_duration - 4.5) * 15.0)

        # 5. Freshness score (penalize if footage is repeated)
        freshness_score = 40.0 if is_already_used else 100.0

        # Composite score
        composite = (
            (semantic_score * 0.35) +
            (action_score * 0.25) +
            (visual_motion_score * 0.20) +
            (pacing_score * 0.10) +
            (freshness_score * 0.10)
        )
        composite = min(100.0, max(0.0, composite))

        return ContextualMatchBreakdown(
            semantic_relevance_score=round(semantic_score, 1),
            action_concept_score=round(action_score, 1),
            visual_motion_score=round(visual_motion_score, 1),
            shot_pacing_score=round(pacing_score, 1),
            freshness_score=round(freshness_score, 1),
            composite_score=round(composite, 1)
        )


broll_suggester = BRollSuggester()
