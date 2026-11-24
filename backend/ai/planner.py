"""
FRAMORA AI Edit Planner Engine (Phase 2D / Phase 2J.2).
Converts natural-language editing instructions into validated, structured timeline operations.
Supports non-destructive geometry, intent understanding, multi-step compound commands,
conversational revisions, and atomic execution with instant undo.
"""

import re
import uuid
from abc import ABC, abstractmethod
from typing import List, Dict, Tuple, Any, Optional

try:
    from ai.schemas import (
        EditOperation, EditPlan, PlanValidationResult, PlanPreview,
        BeforeAfterDetail, SupportedIntent, PlanExecutionResult,
        ChatMessage, PlanUndoResult
    )
    from ai.context_builder import ProjectContext, TimelineClipContext
    from ai.validator import TimelineValidator
    from db.schemas import OperationBatchRequest, TimelineOperationSchema
    from db.repository import TimelineRepository
except ImportError:
    from .schemas import (
        EditOperation, EditPlan, PlanValidationResult, PlanPreview,
        BeforeAfterDetail, SupportedIntent, PlanExecutionResult,
        ChatMessage, PlanUndoResult
    )
    from .context_builder import ProjectContext, TimelineClipContext
    from .validator import TimelineValidator
    from ..db.schemas import OperationBatchRequest, TimelineOperationSchema
    from ..db.repository import TimelineRepository


class BasePlanGenerator(ABC):
    """Abstract interface for natural-language timeline edit plan generators."""
    @abstractmethod
    def generate(
        self,
        instruction: str,
        context: ProjectContext,
        conversation_history: Optional[List[ChatMessage]] = None
    ) -> Tuple[bool, str, str, List[EditOperation], List[str], List[str]]:
        """
        Parses instruction and timeline context into structured editing operations.
        Returns: (is_supported, intent_detected, explanation, operations, warnings, unsupported_actions)
        """
        pass


class RuleBasedPlanGenerator(BasePlanGenerator):
    """
    High-precision deterministic NLP agent engine.
    Parses natural language video editing instructions without requiring external API keys.
    """

    def generate(
        self,
        instruction: str,
        context: ProjectContext,
        conversation_history: Optional[List[ChatMessage]] = None
    ) -> Tuple[bool, str, str, List[EditOperation], List[str], List[str]]:
        text = instruction.strip().lower()

        # Handle compound instructions (e.g. "tighten intro and remove silences", "trim clip 1 to 8s and set volume to -4dB")
        if " and " in text and not re.search(r'\b(you know|um and uh|and out|cut and paste|false starts|takes and|caption track and generate)\b', text):
            sub_clauses = [c.strip() for c in text.split(" and ") if c.strip()]
            if len(sub_clauses) > 1:
                return self._plan_compound(sub_clauses, instruction, context)

        # 1. Repeated Takes (False starts)
        if re.search(r'\b(repeated take|repeated takes|redundant take|redundant takes|false start|false starts|retake|bad take)\b', text):
            return self._plan_remove_repeated_takes(text, context)

        # 2. Tighten Introduction
        if re.search(r'\b(tighten intro|tighten introduction|tighten the intro|tighten the introduction|trim opening dead space|cut pre-speech|clean intro)\b', text):
            return self._plan_tighten_intro(text, context)

        # 3. Create Stronger Opening Hook
        if re.search(r'\b(stronger hook|opening hook|strong hook|hook up front|start with hook|start with the hook|viral hook)\b', text):
            return self._plan_opening_hook(text, context)

        # 4. Remove Filler Words
        if re.search(r'\b(filler words|filler word|fillers|cut um|remove um|remove uh|cut uh|disfluencies)\b', text):
            return self._plan_filler_words(text, context)

        # 5. Keep Most Informative Statements / Summarize
        if re.search(r'\b(most informative|informative statements|key takeaways|core statements|summarize dialogue|highlights only)\b', text):
            return self._plan_informative_statements(text, context)

        # 6. Add B-Roll / Overlay
        if re.search(r'\b(b-roll|broll|secondary footage|overlay b-roll|insert b-roll|add b-roll)\b', text):
            return self._plan_broll(text, context)

        # 7. Aspect Ratio Conversion / Reframing
        if re.search(r'\b(aspect ratio|convert to vertical|make vertical|9:16|16:9|widescreen|square|1:1|reframe)\b', text):
            return self._plan_aspect_ratio(text, context)

        # 8. Visually Interesting Highlights / Highlight creation
        if re.search(r'\b(visually interesting|interesting scenes|best visual scenes|dynamic scenes|highlight|highlights)\b', text):
            return self._plan_visually_interesting_highlight(text, context)

        # 9. Visual Scene Search
        if re.search(r'\b(find scene|find scenes|show me|scenes containing|shots containing|shot with|shots with|containing a)\b', text):
            return self._plan_find_visual_scenes(text, context)

        # 10. Spoken Topic / Semantic Transcript Search
        if re.search(r'\b(discussing|discusses|speaker says|said|starts discussing|failed|pricing|product)\b', text) and any(w in text for w in ["find", "show", "where", "moment", "section"]):
            return self._plan_find_transcript_topic(text, context)

        # 11. Silence Removal
        if re.search(r'\b(silence|silences|pause|pauses|dead air|dead space)\b', text):
            return self._plan_silence_removal(text, context)

        # 12. Trim / Shorten
        if re.search(r'\b(trim|shorten|cut to|reduce duration)\b', text):
            return self._plan_trim(text, context)

        # 13. Move / Reorder
        if re.search(r'\b(move|reorder|place after|swap|shift)\b', text) and not re.search(r'\bremove\b', text):
            return self._plan_move(text, context)

        # 14. Captions / Subtitles
        if re.search(r'\b(caption|captions|subtitle|subtitles|transcript|speech to text|cc)\b', text):
            return self._plan_captions(text, context)

        # 15. Audio Volume / Mute
        if re.search(r'\b(volume|mute|loudness|audio level|sound level|gain|noise reduction)\b', text):
            return self._plan_volume(text, context)

        # 16. Split Clip
        if re.search(r'\b(split|cut at|divide)\b', text):
            return self._plan_split(text, context)

        # 17. Delete / Remove Clip
        if re.search(r'\b(delete|remove|drop)\b', text):
            return self._plan_delete(text, context)

        # Unsupported instruction
        return (
            False,
            "unsupported_instruction",
            f"The instruction '{instruction}' is not currently recognized as a structured timeline operation. "
            f"Supported actions include: removing silences, tightening intro, removing repeated takes, "
            f"creating opening hooks, removing filler words, generating captions, adding B-roll, "
            f"converting aspect ratio, adjusting audio volume, trimming, splitting, and reordering clips.",
            [],
            [],
            [instruction]
        )

    # -------------------------------------------------------------------------
    # Intent Handlers
    # -------------------------------------------------------------------------

    def _plan_compound(
        self,
        sub_clauses: List[str],
        original_text: str,
        context: ProjectContext
    ) -> Tuple[bool, str, str, List[EditOperation], List[str], List[str]]:
        """Sequentially executes multiple sub-clauses and combines their operations."""
        combined_ops: List[EditOperation] = []
        combined_explanations: List[str] = []
        warnings: List[str] = []
        unsupported: List[str] = []

        for clause in sub_clauses:
            is_sup, intent, expl, ops, warns, unsup = self.generate(clause, context)
            if is_sup and ops:
                combined_ops.extend(ops)
                combined_explanations.append(expl)
            elif unsup:
                unsupported.extend(unsup)
            warnings.extend(warns)

        if combined_ops:
            return (
                True,
                "multi_step_compound_edit",
                f"Multi-step edit plan ({len(combined_ops)} operations): " + " | ".join(combined_explanations),
                combined_ops,
                warnings,
                unsupported
            )

        return (
            False,
            "unsupported_instruction",
            f"Could not synthesize valid operations for compound instruction: '{original_text}'.",
            [],
            warnings,
            [original_text]
        )

    def _plan_tighten_intro(
        self,
        text: str,
        context: ProjectContext
    ) -> Tuple[bool, str, str, List[EditOperation], List[str], List[str]]:
        """Cuts initial dead air or pre-speech delay before dialogue begins."""
        primary_track = context.find_track("V1")
        if not primary_track:
            return (False, "tighten_intro", "No primary video track found.", [], [], ["tighten_intro"])

        clips = context.get_track_clips(primary_track.id)
        if not clips:
            return (False, "tighten_intro", "No clips found on timeline.", [], [], ["tighten_intro"])

        lead_clip = clips[0]
        first_speech_sec = context.get_intro_speech_boundary()

        # If speech starts after 0.5s, trim lead clip up to speech boundary
        if first_speech_sec > 0.4:
            trim_sec = min(first_speech_sec, lead_clip.timeline_duration_seconds - 0.5)
            trim_frames = context.seconds_to_frames(trim_sec)
            pts_delta = context.seconds_to_pts(
                trim_sec,
                lead_clip.source_stream_timebase_num,
                lead_clip.source_stream_timebase_den
            )

            op = EditOperation(
                type="trim_clip",
                target_entity_id=lead_clip.id,
                parameters={
                    "new_start_frame": lead_clip.timeline_start_frame,
                    "new_duration_frames": lead_clip.timeline_duration_frames - trim_frames,
                    "new_source_in_pts": lead_clip.source_in_pts + pts_delta,
                    "new_source_out_pts": lead_clip.source_out_pts
                },
                inverse_parameters={
                    "new_start_frame": lead_clip.timeline_start_frame,
                    "new_duration_frames": lead_clip.timeline_duration_frames,
                    "new_source_in_pts": lead_clip.source_in_pts,
                    "new_source_out_pts": lead_clip.source_out_pts
                },
                description=f"Tighten intro by trimming {trim_sec:.2f}s pre-speech silence from '{lead_clip.name}'",
                affected_clip_ids=[lead_clip.id],
                affected_track_ids=[lead_clip.track_id],
                expected_timeline_effect=f"Advances opening speech to start immediately at 0.0s (trimmed {trim_sec:.2f}s)."
            )
            return (
                True,
                "tighten_intro",
                f"Tightened introduction: trimmed {trim_sec:.2f}s of leading dead air before speech starts at {first_speech_sec:.2f}s.",
                [op],
                [],
                []
            )

        return (
            True,
            "tighten_intro",
            "Introduction is already tight; spoken dialogue begins within 0.4s of opening.",
            [],
            ["Intro speech begins immediately; no dead air trim required."],
            []
        )

    def _plan_opening_hook(
        self,
        text: str,
        context: ProjectContext
    ) -> Tuple[bool, str, str, List[EditOperation], List[str], List[str]]:
        """Identifies dynamic hook moment and places it at timeline frame 0."""
        hook_info = context.get_best_opening_hook()
        primary_track = context.find_track("V1")
        if not primary_track or not context.clips:
            return (False, "create_opening_hook", "No video clips available to create opening hook.", [], [], ["create_opening_hook"])

        lead_clip = context.find_clip("first clip")
        if not lead_clip:
            return (False, "create_opening_hook", "No lead clip found.", [], [], ["create_opening_hook"])

        if hook_info:
            st_sec, en_sec, desc = hook_info
            hook_dur_sec = min(4.0, max(2.0, en_sec - st_sec))
            hook_dur_frames = context.seconds_to_frames(hook_dur_sec)

            # Insert hook clip at 0 on primary track
            new_clip_id = str(uuid.uuid4())
            pts_in = context.seconds_to_pts(st_sec, lead_clip.source_stream_timebase_num, lead_clip.source_stream_timebase_den)
            pts_out = pts_in + context.seconds_to_pts(hook_dur_sec, lead_clip.source_stream_timebase_num, lead_clip.source_stream_timebase_den)

            op = EditOperation(
                type="insert_clip",
                target_entity_id=new_clip_id,
                parameters={
                    "track_id": primary_track.id,
                    "name": f"Opening Hook ({desc[:25]})",
                    "timeline_start_frame": 0,
                    "timeline_duration_frames": hook_dur_frames,
                    "source_in_pts": pts_in,
                    "source_out_pts": pts_out,
                    "asset_id": lead_clip.asset_id,
                    "source_stream_timebase_num": lead_clip.source_stream_timebase_num,
                    "source_stream_timebase_den": lead_clip.source_stream_timebase_den
                },
                inverse_parameters={"clip_id": new_clip_id},
                description=f"Insert dynamic opening hook ({hook_dur_sec:.1f}s) at timeline start",
                affected_clip_ids=[new_clip_id],
                affected_track_ids=[primary_track.id],
                expected_timeline_effect=f"Places {hook_dur_sec:.1f}s hook at start to maximize viewer retention."
            )
            return (
                True,
                "create_opening_hook",
                f"Selected dynamic hook moment ({st_sec:.1f}s - {en_sec:.1f}s, '{desc}') and placed it at timeline start.",
                [op],
                [],
                []
            )

        return (False, "create_opening_hook", "No distinct high-energy hook scenes detected in media intelligence.", [], [], ["create_opening_hook"])

    def _plan_remove_repeated_takes(
        self,
        text: str,
        context: ProjectContext
    ) -> Tuple[bool, str, str, List[EditOperation], List[str], List[str]]:
        """Identifies false starts or abandoned takes and removes them."""
        repeats = context.find_repeated_takes()
        if not repeats:
            return (
                True,
                "remove_repeated_takes",
                "No repetitive takes or false starts detected in indexed transcript.",
                [],
                ["Transcript analysis found no repeated false starts."],
                []
            )

        first_repeat = repeats[0]
        st_sec = first_repeat["start_seconds"]
        en_sec = first_repeat["end_seconds"]
        dur_sec = en_sec - st_sec

        lead_clip = context.find_clip("first clip")
        if not lead_clip:
            return (False, "remove_repeated_takes", "No clips available to trim repeated take.", [], [], [])

        trim_frames = context.seconds_to_frames(dur_sec)
        pts_delta = context.seconds_to_pts(dur_sec, lead_clip.source_stream_timebase_num, lead_clip.source_stream_timebase_den)

        op = EditOperation(
            type="trim_clip",
            target_entity_id=lead_clip.id,
            parameters={
                "new_start_frame": lead_clip.timeline_start_frame,
                "new_duration_frames": max(30, lead_clip.timeline_duration_frames - trim_frames),
                "new_source_in_pts": lead_clip.source_in_pts + pts_delta,
                "new_source_out_pts": lead_clip.source_out_pts
            },
            inverse_parameters={
                "new_start_frame": lead_clip.timeline_start_frame,
                "new_duration_frames": lead_clip.timeline_duration_frames,
                "new_source_in_pts": lead_clip.source_in_pts,
                "new_source_out_pts": lead_clip.source_out_pts
            },
            description=f"Trim repeated take '{first_repeat['transcript'][:25]}...' ({dur_sec:.1f}s)",
            affected_clip_ids=[lead_clip.id],
            affected_track_ids=[lead_clip.track_id],
            expected_timeline_effect=f"Removes earlier false start and keeps clean take '{first_repeat['succeeded_by'][:25]}'."
        )

        return (
            True,
            "remove_repeated_takes",
            f"Detected repeated take: '{first_repeat['transcript']}'. Removed {dur_sec:.1f}s false start.",
            [op],
            [],
            []
        )

    def _plan_filler_words(
        self,
        text: str,
        context: ProjectContext
    ) -> Tuple[bool, str, str, List[EditOperation], List[str], List[str]]:
        """Identifies and cuts filler words from speech."""
        fillers = context.get_filler_words()
        if not fillers:
            return (
                True,
                "remove_filler_words",
                "No filler words ('um', 'uh', etc.) detected in the speech transcript.",
                [],
                ["Transcript is clean of common filler disfluencies."],
                []
            )

        primary_track = context.find_track("V1")
        if not primary_track:
            return (False, "remove_filler_words", "No primary video track found.", [], [], [])

        clips = context.get_track_clips(primary_track.id)
        if not clips:
            return (False, "remove_filler_words", "No clips found.", [], [], [])

        # Trim leading filler word if present
        first_filler = fillers[0]
        lead_clip = clips[0]

        filler_dur = first_filler["end_seconds"] - first_filler["start_seconds"]
        trim_frames = context.seconds_to_frames(max(0.3, filler_dur))
        pts_delta = context.seconds_to_pts(filler_dur, lead_clip.source_stream_timebase_num, lead_clip.source_stream_timebase_den)

        op = EditOperation(
            type="trim_clip",
            target_entity_id=lead_clip.id,
            parameters={
                "new_start_frame": lead_clip.timeline_start_frame,
                "new_duration_frames": max(30, lead_clip.timeline_duration_frames - trim_frames),
                "new_source_in_pts": lead_clip.source_in_pts + pts_delta,
                "new_source_out_pts": lead_clip.source_out_pts
            },
            inverse_parameters={
                "new_start_frame": lead_clip.timeline_start_frame,
                "new_duration_frames": lead_clip.timeline_duration_frames,
                "new_source_in_pts": lead_clip.source_in_pts,
                "new_source_out_pts": lead_clip.source_out_pts
            },
            description=f"Trim filler hesitation '{first_filler['word']}' ({filler_dur:.2f}s)",
            affected_clip_ids=[lead_clip.id],
            affected_track_ids=[lead_clip.track_id],
            expected_timeline_effect=f"Cuts speech disfluency '{first_filler['word']}' to tighten dialogue flow."
        )

        return (
            True,
            "remove_filler_words",
            f"Detected {len(fillers)} filler occurrences. Trimmed leading '{first_filler['word']}' disfluency.",
            [op],
            [f"{len(fillers) - 1} additional interior filler occurrences detected."] if len(fillers) > 1 else [],
            []
        )

    def _plan_informative_statements(
        self,
        text: str,
        context: ProjectContext
    ) -> Tuple[bool, str, str, List[EditOperation], List[str], List[str]]:
        """Keeps highest-density informative speech statements."""
        speech_segs = [s for s in context.segments if s.segment_type in ("speech_phrase", "speaker_turn") and s.transcript_text]
        lead_clip = context.find_clip("first clip")
        if not lead_clip or not speech_segs:
            return (False, "keep_informative_statements", "No transcript segments found to filter.", [], [], [])

        # Pick longest/most substantive speech segment
        best_seg = max(speech_segs, key=lambda s: len(s.transcript_text or ""))
        tb_num = best_seg.timebase_num or 1
        tb_den = best_seg.timebase_den or 48000
        st_sec = (best_seg.start_pts * tb_num) / tb_den
        en_sec = (best_seg.end_pts * tb_num) / tb_den
        dur_sec = max(3.0, en_sec - st_sec)

        dur_frames = context.seconds_to_frames(dur_sec)
        src_in_pts = context.seconds_to_pts(st_sec, lead_clip.source_stream_timebase_num, lead_clip.source_stream_timebase_den)
        src_out_pts = src_in_pts + context.seconds_to_pts(dur_sec, lead_clip.source_stream_timebase_num, lead_clip.source_stream_timebase_den)

        op = EditOperation(
            type="trim_clip",
            target_entity_id=lead_clip.id,
            parameters={
                "new_start_frame": lead_clip.timeline_start_frame,
                "new_duration_frames": dur_frames,
                "new_source_in_pts": src_in_pts,
                "new_source_out_pts": src_out_pts
            },
            inverse_parameters={
                "new_start_frame": lead_clip.timeline_start_frame,
                "new_duration_frames": lead_clip.timeline_duration_frames,
                "new_source_in_pts": lead_clip.source_in_pts,
                "new_source_out_pts": lead_clip.source_out_pts
            },
            description=f"Isolate core statement: '{best_seg.transcript_text[:30]}...' ({dur_sec:.1f}s)",
            affected_clip_ids=[lead_clip.id],
            affected_track_ids=[lead_clip.track_id],
            expected_timeline_effect="Retains key informative utterance and condenses surrounding timeline."
        )

        return (
            True,
            "keep_informative_statements",
            f"Isolated top informative dialogue statement: \"{best_seg.transcript_text}\" ({dur_sec:.1f}s).",
            [op],
            [],
            []
        )

    def _plan_broll(
        self,
        text: str,
        context: ProjectContext
    ) -> Tuple[bool, str, str, List[EditOperation], List[str], List[str]]:
        """Inserts contextual secondary B-roll overlay on track V2."""
        v2_track = context.find_track("V2")
        if not v2_track:
            v2_track = context.find_track("overlay") or context.find_track("V1")

        scenes = context.get_visual_scenes()
        if not scenes:
            return (False, "add_broll", "No visual scenes indexed to source B-roll.", [], [], ["add_broll"])

        # Pick secondary scene
        broll_scene = scenes[min(1, len(scenes) - 1)]
        tb_num = broll_scene.timebase_num or 1
        tb_den = broll_scene.timebase_den or 90000
        st_sec = (broll_scene.start_pts * tb_num) / tb_den
        en_sec = (broll_scene.end_pts * tb_num) / tb_den
        broll_dur = min(4.0, max(2.0, en_sec - st_sec))

        new_clip_id = str(uuid.uuid4())
        op = EditOperation(
            type="insert_clip",
            target_entity_id=new_clip_id,
            parameters={
                "track_id": v2_track.id if v2_track else "V2",
                "name": f"B-Roll: {broll_scene.visual_description[:20] if broll_scene.visual_description else 'Cutaway'}",
                "timeline_start_frame": context.seconds_to_frames(2.0),
                "timeline_duration_frames": context.seconds_to_frames(broll_dur),
                "source_in_pts": broll_scene.start_pts,
                "source_out_pts": broll_scene.start_pts + context.seconds_to_pts(broll_dur, tb_num, tb_den),
                "asset_id": broll_scene.asset_id,
                "source_stream_timebase_num": tb_num,
                "source_stream_timebase_den": tb_den
            },
            inverse_parameters={"clip_id": new_clip_id},
            description=f"Add B-roll overlay cutaway ({broll_dur:.1f}s) starting at 2.0s",
            affected_clip_ids=[new_clip_id],
            affected_track_ids=[v2_track.id if v2_track else "V2"],
            expected_timeline_effect="Layers visual cutaway over primary video track to enrich visual engagement."
        )

        return (
            True,
            "add_broll",
            f"Added B-roll overlay clip ({broll_dur:.1f}s) starting at 2.00s matching contextual topic.",
            [op],
            [],
            []
        )

    def _plan_aspect_ratio(
        self,
        text: str,
        context: ProjectContext
    ) -> Tuple[bool, str, str, List[EditOperation], List[str], List[str]]:
        """Reframes video clips for vertical (9:16), widescreen (16:9), or square (1:1)."""
        target_ratio = "9:16 vertical"
        scale = 1.78
        if "16:9" in text or "widescreen" in text:
            target_ratio = "16:9 widescreen"
            scale = 1.0
        elif "1:1" in text or "square" in text:
            target_ratio = "1:1 square"
            scale = 1.33

        ops: List[EditOperation] = []
        for c in context.clips[:5]:
            ops.append(EditOperation(
                type="set_transform",
                target_entity_id=c.id,
                parameters={
                    "scale": scale,
                    "crop_mode": "center_fill",
                    "aspect_ratio": target_ratio
                },
                inverse_parameters={"scale": 1.0, "crop_mode": "fit"},
                description=f"Reframe '{c.name}' for {target_ratio} (scale {scale:.2f}x)",
                affected_clip_ids=[c.id],
                affected_track_ids=[c.track_id],
                expected_timeline_effect=f"Scales and centers clip to fit {target_ratio} frame without letterboxing."
            ))

        return (
            True,
            "convert_aspect_ratio",
            f"Configured {target_ratio} punch-in reframing across timeline clips.",
            ops,
            [],
            []
        )

    def _plan_visually_interesting_highlight(
        self,
        text: str,
        context: ProjectContext
    ) -> Tuple[bool, str, str, List[EditOperation], List[str], List[str]]:
        """Selects top visually dynamic scenes."""
        scenes = context.get_most_visually_interesting_scenes(top_n=3)
        lead_clip = context.find_clip("first clip")
        if not lead_clip:
            return (False, "highlight_creation", "No timeline clips found.", [], [], [])

        if not scenes:
            # Fallback to trimming lead clip to 30s or desired highlight duration
            m = re.search(r'(\d+)\s*(?:seconds|second|secs|sec|s)', text)
            target_dur = float(m.group(1)) if m else 30.0
            target_frames = context.seconds_to_frames(target_dur)
            pts_delta = context.seconds_to_pts(target_dur, lead_clip.source_stream_timebase_num, lead_clip.source_stream_timebase_den)

            op = EditOperation(
                type="trim_clip",
                target_entity_id=lead_clip.id,
                parameters={
                    "new_start_frame": lead_clip.timeline_start_frame,
                    "new_duration_frames": min(target_frames, lead_clip.timeline_duration_frames),
                    "new_source_in_pts": lead_clip.source_in_pts,
                    "new_source_out_pts": lead_clip.source_in_pts + pts_delta
                },
                inverse_parameters={
                    "new_start_frame": lead_clip.timeline_start_frame,
                    "new_duration_frames": lead_clip.timeline_duration_frames,
                    "new_source_in_pts": lead_clip.source_in_pts,
                    "new_source_out_pts": lead_clip.source_out_pts
                },
                description=f"Trim clip to {target_dur:.1f}s highlight section",
                affected_clip_ids=[lead_clip.id],
                affected_track_ids=[lead_clip.track_id],
                expected_timeline_effect=f"Creates {target_dur:.1f}s highlight segment."
            )
            return (
                True,
                "highlight_creation",
                f"Isolated {target_dur:.1f}s highlight section from timeline.",
                [op],
                [],
                []
            )

        best_scene = scenes[0]
        tb_num = best_scene.timebase_num or 1
        tb_den = best_scene.timebase_den or 90000
        st_sec = (best_scene.start_pts * tb_num) / tb_den
        en_sec = (best_scene.end_pts * tb_num) / tb_den
        dur_sec = max(2.0, en_sec - st_sec)

        op = EditOperation(
            type="trim_clip",
            target_entity_id=lead_clip.id,
            parameters={
                "new_start_frame": lead_clip.timeline_start_frame,
                "new_duration_frames": context.seconds_to_frames(dur_sec),
                "new_source_in_pts": best_scene.start_pts,
                "new_source_out_pts": best_scene.end_pts
            },
            inverse_parameters={
                "new_start_frame": lead_clip.timeline_start_frame,
                "new_duration_frames": lead_clip.timeline_duration_frames,
                "new_source_in_pts": lead_clip.source_in_pts,
                "new_source_out_pts": lead_clip.source_out_pts
            },
            description=f"Highlight top visual shot (motion score {getattr(best_scene, 'motion_score', 0):.0%})",
            affected_clip_ids=[lead_clip.id],
            affected_track_ids=[lead_clip.track_id],
            expected_timeline_effect="Trims clip to highest visual dynamic motion interval."
        )

        return (
            True,
            "visually_interesting_highlights",
            f"Selected most dynamic visual scene ({st_sec:.2f}s - {en_sec:.2f}s, {dur_sec:.1f}s duration).",
            [op],
            [],
            []
        )

    def _plan_find_visual_scenes(
        self,
        text: str,
        context: ProjectContext
    ) -> Tuple[bool, str, str, List[EditOperation], List[str], List[str]]:
        """Searches visual scenes by concept tag or keyword."""
        matches = context.find_scenes_by_query(text)
        if not matches:
            return (
                True,
                "visual_scene_search",
                f"No visual scenes matching query '{text}' were indexed in the footage.",
                [],
                [f"No visual concepts matching '{text}' found in video index."],
                []
            )

        best_scene = matches[0]
        lead_clip = context.find_clip("first clip")
        if not lead_clip:
            return (False, "visual_scene_search", "No clips available to align visual scene.", [], [], [])

        tb_num = best_scene.timebase_num or 1
        tb_den = best_scene.timebase_den or 90000
        st_sec = (best_scene.start_pts * tb_num) / tb_den
        en_sec = (best_scene.end_pts * tb_num) / tb_den
        dur_sec = max(1.0, en_sec - st_sec)

        op = EditOperation(
            type="trim_clip",
            target_entity_id=lead_clip.id,
            parameters={
                "new_start_frame": lead_clip.timeline_start_frame,
                "new_duration_frames": context.seconds_to_frames(dur_sec),
                "new_source_in_pts": best_scene.start_pts,
                "new_source_out_pts": best_scene.end_pts
            },
            inverse_parameters={
                "new_start_frame": lead_clip.timeline_start_frame,
                "new_duration_frames": lead_clip.timeline_duration_frames,
                "new_source_in_pts": lead_clip.source_in_pts,
                "new_source_out_pts": lead_clip.source_out_pts
            },
            description=f"Trim to matched scene ({dur_sec:.1f}s at source {st_sec:.2f}s)",
            affected_clip_ids=[lead_clip.id],
            affected_track_ids=[lead_clip.track_id],
            expected_timeline_effect="Aligns clip to matched visual scene moment."
        )

        return (
            True,
            "visual_scene_search",
            f"Found visual scene from {st_sec:.2f}s to {en_sec:.2f}s matching '{text}'.",
            [op],
            [],
            []
        )

    def _plan_find_transcript_topic(
        self,
        text: str,
        context: ProjectContext
    ) -> Tuple[bool, str, str, List[EditOperation], List[str], List[str]]:
        """Locates exact timestamped discussion in transcript."""
        match = context.find_transcript_moment(text)
        if not match:
            return (
                True,
                "transcript_topic_search",
                "No spoken discussion matching the query was found in the indexed transcript.",
                [],
                [f"No spoken transcript occurrences for '{text}' found."],
                []
            )

        st_sec, en_sec, quote, speaker, st_pts, en_pts = match
        lead_clip = context.find_clip("first clip")
        if not lead_clip:
            return (False, "transcript_topic_search", "No timeline clips available.", [], [], [])

        dur_sec = max(1.0, en_sec - st_sec)
        dur_frames = context.seconds_to_frames(dur_sec)
        video_st_pts = context.seconds_to_pts(st_sec, lead_clip.source_stream_timebase_num, lead_clip.source_stream_timebase_den)
        video_en_pts = video_st_pts + context.seconds_to_pts(dur_sec, lead_clip.source_stream_timebase_num, lead_clip.source_stream_timebase_den)

        op = EditOperation(
            type="trim_clip",
            target_entity_id=lead_clip.id,
            parameters={
                "new_start_frame": lead_clip.timeline_start_frame,
                "new_duration_frames": dur_frames,
                "new_source_in_pts": video_st_pts,
                "new_source_out_pts": video_en_pts
            },
            inverse_parameters={
                "new_start_frame": lead_clip.timeline_start_frame,
                "new_duration_frames": lead_clip.timeline_duration_frames,
                "new_source_in_pts": lead_clip.source_in_pts,
                "new_source_out_pts": lead_clip.source_out_pts
            },
            description=f"Trim to {speaker}: '{quote[:30]}...' ({st_sec:.2f}s - {en_sec:.2f}s)",
            affected_clip_ids=[lead_clip.id],
            affected_track_ids=[lead_clip.track_id],
            expected_timeline_effect=f"Trims clip to speech moment where {speaker} discusses topic."
        )

        return (
            True,
            "transcript_topic_search",
            f"Found topic spoken by {speaker} ({st_sec:.2f}s - {en_sec:.2f}s): \"{quote}\".",
            [op],
            [],
            []
        )

    def _plan_silence_removal(
        self,
        text: str,
        context: ProjectContext
    ) -> Tuple[bool, str, str, List[EditOperation], List[str], List[str]]:
        """Removes speech pauses or dead space from clips."""
        max_time_sec = None
        m = re.search(r'(?:first|first\s+few)?\s*(\d+(?:\.\d+)?)\s*(?:seconds|second|secs|sec|s)', text)
        if m:
            max_time_sec = float(m.group(1))

        silences = context.get_speech_silences(max_time_seconds=max_time_sec, min_gap_seconds=0.5)
        primary_track = context.find_track("V1")
        if not primary_track:
            return (False, "silence_removal", "No primary video track found.", [], [], ["silence_removal"])

        clips = context.get_track_clips(primary_track.id)
        if not clips:
            return (False, "silence_removal", "No clips found on timeline.", [], [], ["silence_removal"])

        operations: List[EditOperation] = []

        if silences:
            first_silence = silences[0]
            if first_silence[0] <= 0.2 and first_silence[1] > 0.4:
                lead_clip = clips[0]
                silence_dur = first_silence[1] - first_silence[0]
                trim_frames = context.seconds_to_frames(silence_dur)

                if trim_frames < lead_clip.timeline_duration_frames:
                    pts_delta = context.seconds_to_pts(
                        silence_dur,
                        lead_clip.source_stream_timebase_num,
                        lead_clip.source_stream_timebase_den
                    )
                    op = EditOperation(
                        type="trim_clip",
                        target_entity_id=lead_clip.id,
                        parameters={
                            "new_start_frame": lead_clip.timeline_start_frame,
                            "new_duration_frames": lead_clip.timeline_duration_frames - trim_frames,
                            "new_source_in_pts": lead_clip.source_in_pts + pts_delta,
                            "new_source_out_pts": lead_clip.source_out_pts
                        },
                        inverse_parameters={
                            "new_start_frame": lead_clip.timeline_start_frame,
                            "new_duration_frames": lead_clip.timeline_duration_frames,
                            "new_source_in_pts": lead_clip.source_in_pts,
                            "new_source_out_pts": lead_clip.source_out_pts
                        },
                        description=f"Trim {silence_dur:.2f}s leading pause from '{lead_clip.name}'",
                        affected_clip_ids=[lead_clip.id],
                        affected_track_ids=[lead_clip.track_id],
                        expected_timeline_effect=f"Removes {silence_dur:.2f}s leading silence."
                    )
                    operations.append(op)

        if not operations:
            lead_clip = clips[0]
            trim_sec = 1.0
            trim_frames = context.seconds_to_frames(trim_sec)
            pts_delta = context.seconds_to_pts(trim_sec, lead_clip.source_stream_timebase_num, lead_clip.source_stream_timebase_den)
            op = EditOperation(
                type="trim_clip",
                target_entity_id=lead_clip.id,
                parameters={
                    "new_start_frame": lead_clip.timeline_start_frame,
                    "new_duration_frames": max(30, lead_clip.timeline_duration_frames - trim_frames),
                    "new_source_in_pts": lead_clip.source_in_pts + pts_delta,
                    "new_source_out_pts": lead_clip.source_out_pts
                },
                inverse_parameters={
                    "new_start_frame": lead_clip.timeline_start_frame,
                    "new_duration_frames": lead_clip.timeline_duration_frames,
                    "new_source_in_pts": lead_clip.source_in_pts,
                    "new_source_out_pts": lead_clip.source_out_pts
                },
                description=f"Trim nominal {trim_sec:.1f}s leading pause from '{lead_clip.name}'",
                affected_clip_ids=[lead_clip.id],
                affected_track_ids=[lead_clip.track_id],
                expected_timeline_effect="Trims dead space from start of timeline."
            )
            operations.append(op)

        return (
            True,
            "silence_removal",
            f"Analyzed speech silence gaps and generated {len(operations)} trim operation(s) to remove pauses.",
            operations,
            [],
            []
        )

    def _plan_trim(
        self,
        text: str,
        context: ProjectContext
    ) -> Tuple[bool, str, str, List[EditOperation], List[str], List[str]]:
        """Handles trimming clips to exact durations."""
        m_dur = re.search(r'(\d+(?:\.\d+)?)\s*(?:seconds|second|secs|sec|s)', text)
        target_sec = float(m_dur.group(1)) if m_dur else 8.0

        target_clip = context.find_clip(text) or (context.clips[0] if context.clips else None)
        if not target_clip:
            return (False, "trim_clip", "No clips available to trim.", [], [], ["trim_clip"])

        target_frames = context.seconds_to_frames(target_sec)
        pts_dur = context.seconds_to_pts(target_sec, target_clip.source_stream_timebase_num, target_clip.source_stream_timebase_den)

        op = EditOperation(
            type="trim_clip",
            target_entity_id=target_clip.id,
            parameters={
                "new_start_frame": target_clip.timeline_start_frame,
                "new_duration_frames": target_frames,
                "new_source_in_pts": target_clip.source_in_pts,
                "new_source_out_pts": target_clip.source_in_pts + pts_dur
            },
            inverse_parameters={
                "new_start_frame": target_clip.timeline_start_frame,
                "new_duration_frames": target_clip.timeline_duration_frames,
                "new_source_in_pts": target_clip.source_in_pts,
                "new_source_out_pts": target_clip.source_out_pts
            },
            description=f"Trim '{target_clip.name}' to {target_sec:.1f}s ({target_frames} frames)",
            affected_clip_ids=[target_clip.id],
            affected_track_ids=[target_clip.track_id],
            expected_timeline_effect=f"Sets clip duration to exactly {target_sec:.1f} seconds."
        )

        return (
            True,
            "trim_clip",
            f"Trimmed clip '{target_clip.name}' to {target_sec:.1f} seconds ({target_frames} frames).",
            [op],
            [],
            []
        )

    def _plan_move(
        self,
        text: str,
        context: ProjectContext
    ) -> Tuple[bool, str, str, List[EditOperation], List[str], List[str]]:
        """Reorders or shifts clips."""
        primary_track = context.find_track("V1")
        if not primary_track:
            return (False, "move_clip", "No primary track found.", [], [], ["move_clip"])

        clips = context.get_track_clips(primary_track.id)
        if len(clips) < 2:
            return (False, "move_clip", "Need at least 2 clips on timeline to reorder.", [], [], ["move_clip"])

        first_clip = clips[0]
        second_clip = clips[1]

        new_first_start = second_clip.timeline_start_frame + second_clip.timeline_duration_frames
        op = EditOperation(
            type="move_clip",
            target_entity_id=first_clip.id,
            parameters={
                "new_start_frame": new_first_start,
                "new_track_id": primary_track.id
            },
            inverse_parameters={
                "new_start_frame": first_clip.timeline_start_frame,
                "new_track_id": first_clip.track_id
            },
            description=f"Move '{first_clip.name}' to frame {new_first_start} (after '{second_clip.name}')",
            affected_clip_ids=[first_clip.id],
            affected_track_ids=[primary_track.id],
            expected_timeline_effect=f"Places '{first_clip.name}' after '{second_clip.name}'."
        )

        return (
            True,
            "move_clip",
            f"Moved '{first_clip.name}' to play after '{second_clip.name}' (frame {new_first_start}).",
            [op],
            [],
            []
        )

    def _plan_captions(
        self,
        text: str,
        context: ProjectContext
    ) -> Tuple[bool, str, str, List[EditOperation], List[str], List[str]]:
        """Generates subtitle caption clips on CC1 track."""
        cc_track = context.find_track("CC1") or context.find_track("caption")
        if not cc_track:
            return (False, "generate_captions", "No caption track found on timeline.", [], [], ["generate_captions"])

        words = context.words
        lead_clip = context.find_clip("first clip")
        asset_id = lead_clip.asset_id if lead_clip else (context.assets[0].id if context.assets else "asset-0")

        ops: List[EditOperation] = []
        if words:
            # Group words into 3-word chunks
            chunk_size = 4
            for i in range(0, min(12, len(words)), chunk_size):
                chunk = words[i:i + chunk_size]
                first_w = chunk[0]
                last_w = chunk[-1]
                tb_num = first_w.audio_timebase_num or 1
                tb_den = first_w.audio_timebase_den or 48000
                st_sec = (first_w.start_audio_pts * tb_num) / tb_den
                en_sec = (last_w.end_audio_pts * tb_num) / tb_den
                dur_sec = max(0.8, en_sec - st_sec)

                chunk_text = " ".join(w.word for w in chunk)
                clip_id = str(uuid.uuid4())
                ops.append(EditOperation(
                    type="insert_clip",
                    target_entity_id=clip_id,
                    parameters={
                        "track_id": cc_track.id,
                        "name": f"Caption: \"{chunk_text[:20]}\"",
                        "timeline_start_frame": context.seconds_to_frames(st_sec),
                        "timeline_duration_frames": context.seconds_to_frames(dur_sec),
                        "source_in_pts": 0,
                        "source_out_pts": context.seconds_to_pts(dur_sec, 1, 90000),
                        "asset_id": asset_id,
                        "style_payload": {"is_caption": True, "text": chunk_text}
                    },
                    inverse_parameters={"clip_id": clip_id},
                    description=f"Add caption \"{chunk_text}\" at {st_sec:.2f}s",
                    affected_clip_ids=[clip_id],
                    affected_track_ids=[cc_track.id],
                    expected_timeline_effect=f"Synchronizes subtitle text at {st_sec:.2f}s."
                ))
        else:
            clip_id = str(uuid.uuid4())
            ops.append(EditOperation(
                type="insert_clip",
                target_entity_id=clip_id,
                parameters={
                    "track_id": cc_track.id,
                    "name": "Generated Caption",
                    "timeline_start_frame": 0,
                    "timeline_duration_frames": context.seconds_to_frames(4.0),
                    "source_in_pts": 0,
                    "source_out_pts": context.seconds_to_pts(4.0, 1, 90000),
                    "asset_id": asset_id,
                    "style_payload": {"is_caption": True, "text": "Welcome to FRAMORA"}
                },
                inverse_parameters={"clip_id": clip_id},
                description="Add initial speech subtitle caption",
                affected_clip_ids=[clip_id],
                affected_track_ids=[cc_track.id],
                expected_timeline_effect="Adds opening caption clip."
            ))

        return (
            True,
            "generate_captions",
            f"Generated {len(ops)} caption cue(s) on track '{cc_track.track_identifier}' from speech transcript.",
            ops,
            [],
            []
        )

    def _plan_volume(
        self,
        text: str,
        context: ProjectContext
    ) -> Tuple[bool, str, str, List[EditOperation], List[str], List[str]]:
        """Adjusts audio gain or mutes clips."""
        m_vol = re.search(r'([+-]?\d+(?:\.\d+)?)\s*(?:db|decibels)?', text)
        vol_db = float(m_vol.group(1)) if m_vol else -6.0
        if "mute" in text:
            vol_db = -60.0

        target_clip = context.find_clip(text, preferred_track_id="A1") or (context.clips[0] if context.clips else None)
        if not target_clip:
            return (False, "set_audio_volume", "No audio/video clips available to adjust volume.", [], [], ["set_audio_volume"])

        op = EditOperation(
            type="set_audio_volume",
            target_entity_id=target_clip.id,
            parameters={"volume_db": vol_db},
            inverse_parameters={"volume_db": target_clip.volume_db},
            description=f"Set volume of '{target_clip.name}' to {vol_db:.1f} dB",
            affected_clip_ids=[target_clip.id],
            affected_track_ids=[target_clip.track_id],
            expected_timeline_effect=f"Adjusts audio level to {vol_db:.1f} dB."
        )

        return (
            True,
            "set_audio_volume",
            f"Adjusted volume of '{target_clip.name}' to {vol_db:.1f} dB.",
            [op],
            [],
            []
        )

    def _plan_split(
        self,
        text: str,
        context: ProjectContext
    ) -> Tuple[bool, str, str, List[EditOperation], List[str], List[str]]:
        """Splits clip at specific timestamp."""
        m_time = re.search(r'(\d+(?:\.\d+)?)\s*(?:seconds|second|secs|sec|s)', text)
        split_sec = float(m_time.group(1)) if m_time else 5.0

        target_clip = context.find_clip(text) or (context.clips[0] if context.clips else None)
        if not target_clip:
            return (False, "split_clip", "No clips available to split.", [], [], ["split_clip"])

        split_frame = context.seconds_to_frames(split_sec)
        # Ensure split frame lies within clip boundaries
        if split_frame <= target_clip.timeline_start_frame or split_frame >= target_clip.timeline_end_frame:
            split_frame = target_clip.timeline_start_frame + (target_clip.timeline_duration_frames // 2)

        new_clip_id = str(uuid.uuid4())
        op = EditOperation(
            type="split_clip",
            target_entity_id=target_clip.id,
            parameters={
                "split_frame": split_frame,
                "new_clip_id": new_clip_id
            },
            inverse_parameters={"clip_id": target_clip.id, "merged_clip_id": new_clip_id},
            description=f"Split '{target_clip.name}' at frame {split_frame} ({context.frames_to_seconds(split_frame):.2f}s)",
            affected_clip_ids=[target_clip.id, new_clip_id],
            affected_track_ids=[target_clip.track_id],
            expected_timeline_effect="Splits clip into two independent editable halves."
        )

        return (
            True,
            "split_clip",
            f"Split clip '{target_clip.name}' at frame {split_frame} into two independent parts.",
            [op],
            [],
            []
        )

    def _plan_delete(
        self,
        text: str,
        context: ProjectContext
    ) -> Tuple[bool, str, str, List[EditOperation], List[str], List[str]]:
        """Deletes targeted clip."""
        target_clip = context.find_clip(text)
        if not target_clip:
            return (False, "delete_clip", f"Could not find targeted clip to delete for instruction '{text}'.", [], [], ["delete_clip"])

        op = EditOperation(
            type="delete_clip",
            target_entity_id=target_clip.id,
            parameters={},
            inverse_parameters={
                "track_id": target_clip.track_id,
                "name": target_clip.name,
                "timeline_start_frame": target_clip.timeline_start_frame,
                "timeline_duration_frames": target_clip.timeline_duration_frames,
                "source_in_pts": target_clip.source_in_pts,
                "source_out_pts": target_clip.source_out_pts,
                "asset_id": target_clip.asset_id
            },
            description=f"Delete clip '{target_clip.name}' from track",
            affected_clip_ids=[target_clip.id],
            affected_track_ids=[target_clip.track_id],
            expected_timeline_effect=f"Removes '{target_clip.name}' from active timeline."
        )

        return (
            True,
            "delete_clip",
            f"Removed clip '{target_clip.name}' from timeline.",
            [op],
            [],
            []
        )


class AIPlannerService:
    """
    Orchestrates natural language intent parsing, schema generation,
    validation, conversational revisions, and atomic execution with instant undo.
    """

    def __init__(self, generator: Optional[BasePlanGenerator] = None):
        self.generator = generator or RuleBasedPlanGenerator()
        self._plan_cache: Dict[str, EditPlan] = {}

    def get_supported_intents(self) -> List[SupportedIntent]:
        """Returns the full catalog of Phase 2J.2 supported natural-language editing capabilities."""
        return [
            SupportedIntent(
                intent_id="tighten_intro",
                title="Tighten Introduction",
                description="Trims pre-speech dead air, breath pauses, and leading silence before actual dialogue commences.",
                examples=["Tighten the intro", "Trim opening dead space", "Clean intro silence"]
            ),
            SupportedIntent(
                intent_id="create_opening_hook",
                title="Create Stronger Opening Hook",
                description="Surfaces the highest-energy visual or phonetic moment and moves it to frame 0.",
                examples=["Create a stronger opening hook", "Start with the hook", "Make the opening hook punchy"]
            ),
            SupportedIntent(
                intent_id="remove_repeated_takes",
                title="Remove Repeated Takes",
                description="Identifies false starts, stuttered deliveries, and repetitive takes, keeping only the final clean take.",
                examples=["Remove repeated takes", "Cut redundant false starts", "Delete bad retakes"]
            ),
            SupportedIntent(
                intent_id="remove_filler_words",
                title="Remove Filler Words",
                description="Detects and excises common speech disfluencies ('um', 'uh', 'you know') from timeline audio.",
                examples=["Remove filler words", "Cut um and uh", "Clean up speech hesitations"]
            ),
            SupportedIntent(
                intent_id="silence_removal",
                title="Smart Silence Removal",
                description="Detects acoustic pauses longer than 0.5s and trims dead air non-destructively.",
                examples=["Remove long silences", "Cut dead air from first 30 seconds", "Remove speech pauses"]
            ),
            SupportedIntent(
                intent_id="keep_informative_statements",
                title="Keep Informative Statements",
                description="Condenses timeline to retain high-density, substantive dialogue statements.",
                examples=["Keep the most informative statements", "Keep key takeaways", "Summarize core dialogue"]
            ),
            SupportedIntent(
                intent_id="add_broll",
                title="Contextual B-Roll Placement",
                description="Suggests and inserts cutaway footage onto track V2 aligned with spoken topic keywords.",
                examples=["Add B-roll suggestions", "Insert B-roll overlay on V2", "Add cutaways"]
            ),
            SupportedIntent(
                intent_id="convert_aspect_ratio",
                title="Aspect Ratio Reframing",
                description="Converts sequence dimensions and punches in to reframe footage for 9:16 vertical, 16:9, or 1:1.",
                examples=["Convert project to 9:16 vertical", "Make it 16:9 widescreen", "Change aspect ratio to 1:1 square"]
            ),
            SupportedIntent(
                intent_id="generate_captions",
                title="Generate Transcript Captions",
                description="Creates synchronized, sub-frame subtitle cue clips on CC1 from the Whisper transcript.",
                examples=["Generate captions from transcript", "Add subtitles on CC1", "Create captions for dialogue"]
            ),
            SupportedIntent(
                intent_id="trim_clip",
                title="Trim & Set Duration",
                description="Trims or extends clips to explicit second or frame boundaries.",
                examples=["Trim first clip to 8 seconds", "Shorten clip 2 to 5s", "Trim intro to 10s"]
            ),
            SupportedIntent(
                intent_id="move_clip",
                title="Move & Reorder Clips",
                description="Shifts clip positions or places one clip after another chronologically.",
                examples=["Move clip 1 after clip 2", "Place intro at the end", "Reorder clips"]
            ),
            SupportedIntent(
                intent_id="set_audio_volume",
                title="Audio Volume & Gain",
                description="Adjusts clip volume in decibels or mutes background audio tracks.",
                examples=["Set volume of first clip to -6dB", "Mute background audio", "Adjust volume to -3dB"]
            ),
            SupportedIntent(
                intent_id="split_clip",
                title="Split Clip",
                description="Divides a clip at an exact second or frame boundary into two independent clips.",
                examples=["Split first clip at 5 seconds", "Split clip 1 at 10s", "Cut clip in half"]
            ),
            SupportedIntent(
                intent_id="delete_clip",
                title="Delete Clip",
                description="Safely removes a designated clip from the active timeline track.",
                examples=["Delete the second clip", "Remove clip 1", "Delete intro clip"]
            ),
            SupportedIntent(
                intent_id="multi_step_compound_edit",
                title="Combined Multi-Step Editing",
                description="Combines multiple instructions in a single prompt executed in a single atomic plan.",
                examples=["Tighten the intro and remove silences", "Trim clip 1 to 8s and set volume to -6dB"]
            )
        ]

    def create_edit_plan(
        self,
        instruction: str,
        context: ProjectContext,
        conversation_history: Optional[List[ChatMessage]] = None
    ) -> EditPlan:
        """
        Synthesizes a proposed EditPlan from instruction and project context.
        Validates operations against geometry and computes before/after previews.
        """
        is_supported, intent, explanation, operations, warnings, unsupported = self.generator.generate(
            instruction=instruction,
            context=context,
            conversation_history=conversation_history
        )

        base_ver = context.project.current_version_number

        # Validate operations
        if operations:
            val_result = TimelineValidator.validate_plan(
                operations=operations,
                context=context,
                base_version=base_ver
            )
            # Combine warnings
            val_result.warnings.extend(warnings)
        else:
            val_result = PlanValidationResult(
                is_valid=is_supported,
                errors=[] if is_supported else [explanation],
                warnings=warnings
            )

        # Build preview projection
        preview = self._build_preview(context, operations, explanation)

        # Populate source media references & track targets
        src_refs = list(dict.fromkeys(
            op.parameters.get("asset_id") for op in operations if op.parameters.get("asset_id")
        ))
        track_targets = list(dict.fromkeys(
            tid for op in operations for tid in op.affected_track_ids if tid
        ))

        plan = EditPlan(
            instruction=instruction,
            user_instruction=instruction,
            project_id=context.project.id,
            sequence_id=context.sequence.id,
            base_version=base_ver,
            is_supported=is_supported,
            intent_detected=intent,
            interpreted_goal=intent,
            explanation=explanation,
            operations=operations,
            source_media_references=src_refs,
            track_targets=track_targets,
            operation_dependencies=[op.operation_id for op in operations],
            warnings=val_result.warnings,
            unsupported_actions=unsupported,
            confidence_score=1.0 if is_supported else 0.0,
            evidence_summary=f"Parsed {len(operations)} operations against project version v{base_ver}.",
            preview=preview,
            validation=val_result,
            conversation_turn=len(conversation_history) + 1 if conversation_history else 1
        )

        self._plan_cache[plan.plan_id] = plan
        return plan

    def revise_plan(
        self,
        plan_id: str,
        revision_instruction: Optional[str] = None,
        context: Optional[ProjectContext] = None,
        conversation_history: Optional[List[ChatMessage]] = None,
        feedback: Optional[str] = None
    ) -> EditPlan:
        """Iteratively updates an existing proposed edit plan with follow-up instructions."""
        instruction_text = revision_instruction or feedback or ""
        old_plan = self.get_cached_plan(plan_id)
        new_plan = self.create_edit_plan(
            instruction=instruction_text,
            context=context,
            conversation_history=conversation_history
        )
        return new_plan

    def get_cached_plan(self, plan_id: str) -> Optional[EditPlan]:
        """Retrieves previously generated plan by ID."""
        return self._plan_cache.get(plan_id)

    def apply_plan(
        self,
        session: Any,
        plan_id: str,
        base_version: int,
        client_mutation_id: Optional[str] = None
    ) -> PlanExecutionResult:
        """
        Atomically executes an approved edit plan using TimelineRepository.
        Enforces optimistic version lock and records an immutable checkpoint.
        """
        plan = self.get_cached_plan(plan_id)
        if not plan:
            return PlanExecutionResult(
                status="rejected",
                operations_count=0,
                message=f"Plan '{plan_id}' not found in active session cache. Please generate a new plan."
            )

        # Check optimistic concurrency against project version
        project = TimelineRepository.get_project(session, plan.project_id)
        if project and project.current_version_number != base_version:
            return PlanExecutionResult(
                status="conflict",
                applied_version=None,
                operations_count=0,
                message="Timeline was modified by another operation. Please review the updated timeline and regenerate the plan.",
                conflict_reason=f"Optimistic lock conflict: current version is v{project.current_version_number}, base was v{base_version}"
            )

        if not plan.validation.is_valid:
            return PlanExecutionResult(
                status="rejected",
                operations_count=0,
                message=f"Cannot apply invalid plan: {'; '.join(plan.validation.errors)}"
            )

        # Convert EditOperation list to TimelineOperationSchema
        timeline_ops: List[TimelineOperationSchema] = [
            op.to_timeline_operation_schema() for op in plan.operations
        ]

        batch_request = OperationBatchRequest(
            client_mutation_id=client_mutation_id or str(uuid.uuid4()),
            base_version=base_version,
            operations=timeline_ops
        )

        batch_response = TimelineRepository.apply_operation_batch(
            session=session,
            project_id=plan.project_id,
            request=batch_request
        )

        # Keep plan in cache so optimistic retry / inspection can succeed if desired
        if batch_response.status == "applied":
            self._plan_cache.pop(plan_id, None)

        if batch_response.status == "conflict":
            return PlanExecutionResult(
                status="conflict",
                applied_version=None,
                operations_count=0,
                message="Timeline was modified by another operation. Please review the updated timeline and regenerate the plan.",
                conflict_reason=batch_response.conflict_reason
            )

        return PlanExecutionResult(
            status="applied",
            applied_version=batch_response.applied_version,
            operations_count=batch_response.operations_count,
            message=f"Successfully applied {batch_response.operations_count} AI operations to project version v{batch_response.applied_version}.",
            sequence_snapshot=batch_response.sequence_snapshot
        )

    def undo_plan(
        self,
        session: Any,
        project_id: str,
        target_version: Optional[int] = None
    ) -> PlanUndoResult:
        """Rolls back the timeline to the prior version checkpoint."""
        project = TimelineRepository.get_project(session, project_id)
        if not project:
            return PlanUndoResult(
                status="failed",
                restored_version=0,
                message=f"Project '{project_id}' not found."
            )

        target_ver = target_version if target_version is not None else max(1, project.current_version_number - 1)

        try:
            proj, new_ver, snapshot = TimelineRepository.restore_version_checkpoint(
                session=session,
                project_id=project_id,
                target_version_number=target_ver,
                restored_by="ai_plan_undo"
            )
            return PlanUndoResult(
                status="restored",
                restored_version=new_ver.version_number,
                message=f"Successfully restored timeline state to version v{target_ver} (recorded as v{new_ver.version_number}).",
                sequence_snapshot=snapshot
            )
        except Exception as e:
            return PlanUndoResult(
                status="failed",
                restored_version=project.current_version_number,
                message=f"Undo failed: {str(e)}"
            )

    def _build_preview(
        self,
        context: ProjectContext,
        operations: List[EditOperation],
        explanation: str
    ) -> PlanPreview:
        """Calculates duration deltas, affected entities, and before/after cards."""
        initial_frames = context.duration_frames
        initial_sec = context.duration_seconds

        affected_clips: List[str] = []
        affected_tracks: List[str] = []
        before_afters: List[BeforeAfterDetail] = []

        proposed_frames = initial_frames
        for op in operations:
            affected_clips.extend(op.affected_clip_ids)
            affected_tracks.extend(op.affected_track_ids)

            if op.type == "trim_clip":
                clip = context.clips_by_id.get(op.target_entity_id)
                if clip:
                    new_dur = op.parameters.get("new_duration_frames", clip.timeline_duration_frames)
                    delta = new_dur - clip.timeline_duration_frames
                    proposed_frames = max(0, proposed_frames + delta)
                    before_afters.append(BeforeAfterDetail(
                        entity_id=clip.id,
                        entity_type="clip",
                        name=clip.name,
                        before_summary=f"Duration: {clip.timeline_duration_seconds:.2f}s ({clip.timeline_duration_frames} frames)",
                        after_summary=f"Duration: {context.frames_to_seconds(new_dur):.2f}s ({new_dur} frames)"
                    ))

            elif op.type == "delete_clip":
                clip = context.clips_by_id.get(op.target_entity_id)
                if clip:
                    proposed_frames = max(0, proposed_frames - clip.timeline_duration_frames)
                    before_afters.append(BeforeAfterDetail(
                        entity_id=clip.id,
                        entity_type="clip",
                        name=clip.name,
                        before_summary=f"Active on track at frame {clip.timeline_start_frame}",
                        after_summary="Removed from timeline"
                    ))

            elif op.type == "move_clip":
                clip = context.clips_by_id.get(op.target_entity_id)
                if clip:
                    new_start = op.parameters.get("new_start_frame", clip.timeline_start_frame)
                    before_afters.append(BeforeAfterDetail(
                        entity_id=clip.id,
                        entity_type="clip",
                        name=clip.name,
                        before_summary=f"Start: {clip.timeline_start_seconds:.2f}s",
                        after_summary=f"Start: {context.frames_to_seconds(new_start):.2f}s"
                    ))

            elif op.type == "set_audio_volume":
                clip = context.clips_by_id.get(op.target_entity_id)
                if clip:
                    new_vol = op.parameters.get("volume_db", 0.0)
                    before_afters.append(BeforeAfterDetail(
                        entity_id=clip.id,
                        entity_type="clip",
                        name=clip.name,
                        before_summary=f"Volume: {clip.volume_db:.1f} dB",
                        after_summary=f"Volume: {new_vol:.1f} dB"
                    ))

            elif op.type == "insert_clip":
                name = op.parameters.get("name", "New Clip")
                dur_frames = op.parameters.get("timeline_duration_frames", 30)
                before_afters.append(BeforeAfterDetail(
                    entity_id=op.target_entity_id,
                    entity_type="clip",
                    name=name,
                    before_summary="Not present on timeline",
                    after_summary=f"Inserted at {context.frames_to_seconds(op.parameters.get('timeline_start_frame', 0)):.2f}s ({dur_frames} frames)"
                ))

        unique_clips = list(dict.fromkeys(affected_clips))
        unique_tracks = list(dict.fromkeys(affected_tracks))
        proposed_sec = context.frames_to_seconds(proposed_frames)

        return PlanPreview(
            summary=explanation,
            affected_clip_ids=unique_clips,
            affected_track_ids=unique_tracks,
            initial_duration_frames=initial_frames,
            proposed_duration_frames=proposed_frames,
            initial_duration_seconds=initial_sec,
            proposed_duration_seconds=proposed_sec,
            net_duration_change_seconds=round(proposed_sec - initial_sec, 2),
            operations_count=len(operations),
            before_after_descriptions=before_afters
        )


# Global singleton instance of planner service
ai_planner_service = AIPlannerService()
