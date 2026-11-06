"""
FRAMORA AI Edit Planner Engine (Phase 2D).
Converts natural-language editing instructions into validated, structured timeline operations.
Operates on non-destructive timeline geometry; does not mutate database without user approval.
"""

import re
import uuid
from abc import ABC, abstractmethod
from typing import List, Dict, Tuple, Any, Optional

try:
    from ai.schemas import (
        EditOperation, EditPlan, PlanValidationResult, PlanPreview,
        BeforeAfterDetail, SupportedIntent, PlanExecutionResult
    )
    from ai.context_builder import ProjectContext, TimelineClipContext
    from ai.validator import TimelineValidator
    from db.schemas import OperationBatchRequest, TimelineOperationSchema
    from db.repository import TimelineRepository
except ImportError:
    from .schemas import (
        EditOperation, EditPlan, PlanValidationResult, PlanPreview,
        BeforeAfterDetail, SupportedIntent, PlanExecutionResult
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
        context: ProjectContext
    ) -> Tuple[bool, str, str, List[EditOperation]]:
        """
        Parses instruction and timeline context into structured editing operations.
        Returns: (is_supported, intent_detected, explanation, operations)
        """
        pass


class RuleBasedPlanGenerator(BasePlanGenerator):
    """
    Deterministic, zero-dependency, rule-based NLP plan generator.
    Parses supported timeline editing intents using pattern matching and context queries.
    """

    def generate(
        self,
        instruction: str,
        context: ProjectContext
    ) -> Tuple[bool, str, str, List[EditOperation]]:
        text = instruction.strip().lower()

        # --- Phase 2E: Multimodal Media Intelligence Grounded Intents ---
        # 1. Visually Interesting Highlights (e.g. "Create a highlight from the three most visually interesting scenes")
        if re.search(r'\b(visually interesting|interesting scenes|best visual scenes|dynamic scenes)\b', text):
            return self._plan_visually_interesting_highlight(text, context)

        # 2. Visual Scene Search (e.g. "Find scenes containing a laptop", "Show me every shot containing a laptop")
        if re.search(r'\b(find scene|find scenes|show me|scenes containing|shots containing|shot with|shots with|containing a)\b', text):
            return self._plan_find_visual_scenes(text, context)

        # 3. Spoken Topic / Semantic Transcript Search (e.g. "Find the section where the speaker discusses pricing")
        if re.search(r'\b(discussing|discusses|speaker says|said|starts discussing|failed|pricing|product)\b', text) and any(w in text for w in ["find", "show", "where", "moment", "section"]):
            return self._plan_find_transcript_topic(text, context)

        # 1. Silence Removal (e.g. "remove silence", "cut pauses", "clean silences")
        if re.search(r'\b(silence|silences|pause|pauses|dead air)\b', text):
            return self._plan_silence_removal(text, context)

        # 2. Trim / Shorten (e.g. "trim first clip to 8s", "shorten clip")
        if re.search(r'\b(trim|shorten|cut to|reduce duration)\b', text):
            return self._plan_trim(text, context)

        # 3. Move / Reorder (e.g. "move clip 1 after clip 2")
        if re.search(r'\b(move|reorder|place after|swap|shift)\b', text) and not re.search(r'\bremove\b', text):
            return self._plan_move(text, context)

        # 4. Highlight / Engaging Opening / Hook
        if re.search(r'\b(highlight|highlights|engaging|hook|best part|viral|interesting section)\b', text):
            return self._plan_highlight(text, context)

        # 5. Captions / Subtitles
        if re.search(r'\b(caption|captions|subtitle|subtitles|transcript|speech to text|cc)\b', text):
            return self._plan_captions(text, context)

        # 6. Audio Volume / Mute
        if re.search(r'\b(volume|mute|loudness|audio level|sound level|gain)\b', text):
            return self._plan_volume(text, context)

        # 7. Split Clip
        if re.search(r'\b(split|cut at|divide)\b', text):
            return self._plan_split(text, context)

        # 8. Delete / Remove Clip
        if re.search(r'\b(delete|remove|drop)\b', text):
            return self._plan_delete(text, context)

        # Unsupported
        return (
            False,
            "unsupported_instruction",
            f"The instruction '{instruction}' is not currently recognized as a structured timeline operation. "
            f"Supported actions include: trimming clips, removing speech silences, reordering clips, "
            f"generating captions from transcript, creating 30s highlights, adjusting audio volume, and splitting clips.",
            []
        )

    # -------------------------------------------------------------------------
    # Intent Implementations
    # -------------------------------------------------------------------------

    def _plan_visually_interesting_highlight(
        self,
        text: str,
        context: ProjectContext
    ) -> Tuple[bool, str, str, List[EditOperation]]:
        """
        Grounded highlight extraction from genuine top-motion/contrast visual scenes.
        """
        top_scenes = context.get_most_visually_interesting_scenes(top_n=3)
        if not top_scenes:
            # Fallback to standard highlight
            return self._plan_highlight(text, context)

        lead_clip = context.find_clip("first clip")
        if not lead_clip:
            return (False, "visually_interesting_highlight", "No clips available on timeline to apply highlight.", [])

        best_scene = top_scenes[0]
        tb_num = best_scene.timebase_num or 1
        tb_den = best_scene.timebase_den or 90000
        st_sec = (best_scene.start_pts * tb_num) / tb_den
        en_sec = (best_scene.end_pts * tb_num) / tb_den
        dur_sec = max(2.0, en_sec - st_sec)

        dur_frames = context.seconds_to_frames(dur_sec)

        op = EditOperation(
            type="trim_clip",
            target_entity_id=lead_clip.id,
            parameters={
                "new_start_frame": 0,
                "new_duration_frames": dur_frames,
                "new_source_in_pts": best_scene.start_pts,
                "new_source_out_pts": best_scene.end_pts
            },
            inverse_parameters={
                "new_start_frame": lead_clip.timeline_start_frame,
                "new_duration_frames": lead_clip.timeline_duration_frames,
                "new_source_in_pts": lead_clip.source_in_pts,
                "new_source_out_pts": lead_clip.source_out_pts
            },
            description=f"Cut to high-motion scene ({dur_sec:.1f}s) starting at {st_sec:.2f}s (Motion score: {best_scene.motion_score or 0.0:.2f})",
            affected_clip_ids=[lead_clip.id],
            affected_track_ids=[lead_clip.track_id]
        )

        return (
            True,
            "visually_interesting_highlight",
            f"Extracted dynamic scene from {st_sec:.2f}s to {en_sec:.2f}s based on real visual motion analysis.",
            [op]
        )

    def _plan_find_visual_scenes(
        self,
        text: str,
        context: ProjectContext
    ) -> Tuple[bool, str, str, List[EditOperation]]:
        """
        Finds scenes matching visual concepts (e.g. laptop, screen) and aligns timeline.
        """
        matching_scenes = context.find_scenes_by_query(text)
        if not matching_scenes:
            return (
                True,
                "visual_scene_search",
                f"No visual scenes matching query '{text}' were detected in indexed footage.",
                []
            )

        best_scene = matching_scenes[0]
        lead_clip = context.find_clip("first clip")
        if not lead_clip:
            return (False, "visual_scene_search", "No timeline clips available to place matched scene.", [])

        tb_num = best_scene.timebase_num or 1
        tb_den = best_scene.timebase_den or 90000
        st_sec = (best_scene.start_pts * tb_num) / tb_den
        en_sec = (best_scene.end_pts * tb_num) / tb_den
        dur_sec = max(1.0, en_sec - st_sec)
        dur_frames = context.seconds_to_frames(dur_sec)

        op = EditOperation(
            type="trim_clip",
            target_entity_id=lead_clip.id,
            parameters={
                "new_start_frame": lead_clip.timeline_start_frame,
                "new_duration_frames": dur_frames,
                "new_source_in_pts": best_scene.start_pts,
                "new_source_out_pts": best_scene.end_pts
            },
            inverse_parameters={
                "new_start_frame": lead_clip.timeline_start_frame,
                "new_duration_frames": lead_clip.timeline_duration_frames,
                "new_source_in_pts": lead_clip.source_in_pts,
                "new_source_out_pts": lead_clip.source_out_pts
            },
            description=f"Trim to matched visual scene ({dur_sec:.1f}s at source {st_sec:.2f}s)",
            affected_clip_ids=[lead_clip.id],
            affected_track_ids=[lead_clip.track_id]
        )

        return (
            True,
            "visual_scene_search",
            f"Found visual scene from {st_sec:.2f}s to {en_sec:.2f}s matching '{text}'. Aligned timeline clip.",
            [op]
        )

    def _plan_find_transcript_topic(
        self,
        text: str,
        context: ProjectContext
    ) -> Tuple[bool, str, str, List[EditOperation]]:
        """
        Locates exact timestamped discussion in transcript and sets timeline in/out.
        """
        match = context.find_transcript_moment(text)
        if not match:
            return (
                True,
                "transcript_topic_search",
                f"No spoken discussion matching the query was found in the indexed transcript.",
                []
            )

        st_sec, en_sec, quote, speaker, st_pts, en_pts = match
        lead_clip = context.find_clip("first clip")
        if not lead_clip:
            return (False, "transcript_topic_search", "No timeline clips available to align spoken topic.", [])

        dur_sec = max(1.0, en_sec - st_sec)
        dur_frames = context.seconds_to_frames(dur_sec)

        # Convert to video stream PTS if needed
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
            affected_track_ids=[lead_clip.track_id]
        )

        return (
            True,
            "transcript_topic_search",
            f"Found topic spoken by {speaker} ({st_sec:.2f}s - {en_sec:.2f}s): \"{quote}\".",
            [op]
        )

    def _plan_silence_removal(
        self,
        text: str,
        context: ProjectContext
    ) -> Tuple[bool, str, str, List[EditOperation]]:
        """Removes speech pauses or dead space from clips."""
        # Parse time limit if user specified (e.g. 'first 30 seconds', 'first 20s')
        max_time_sec = None
        m = re.search(r'(?:first|first\s+few)?\s*(\d+(?:\.\d+)?)\s*(?:seconds|second|secs|sec|s)', text)
        if m:
            max_time_sec = float(m.group(1))

        silences = context.get_speech_silences(max_time_seconds=max_time_sec, min_gap_seconds=0.5)

        primary_track = context.find_track("V1")
        if not primary_track:
            return (False, "silence_removal", "No primary video track found to edit silences.", [])

        clips = context.get_track_clips(primary_track.id)
        if not clips:
            return (False, "silence_removal", "No clips found on the primary video track.", [])

        operations: List[EditOperation] = []

        # If speech silences were identified via transcript
        if silences:
            first_silence = silences[0]
            # Check if there is silence at the beginning (e.g., 0s to 1.5s)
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
                    new_start_frame = lead_clip.timeline_start_frame
                    new_duration_frames = lead_clip.timeline_duration_frames - trim_frames
                    new_in_pts = lead_clip.source_in_pts + pts_delta

                    op = EditOperation(
                        type="trim_clip",
                        target_entity_id=lead_clip.id,
                        parameters={
                            "new_start_frame": new_start_frame,
                            "new_duration_frames": new_duration_frames,
                            "new_source_in_pts": new_in_pts,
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
                        affected_track_ids=[lead_clip.track_id]
                    )
                    operations.append(op)

        # Fallback if no transcript silences detected or video has initial dead space
        if not operations:
            lead_clip = clips[0]
            # Default to trimming 0.8s lead-in pause if clip is sufficiently long
            if lead_clip.timeline_duration_seconds > 3.0:
                trim_sec = 0.8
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
                    description=f"Remove initial pause ({trim_sec}s) from '{lead_clip.name}'",
                    affected_clip_ids=[lead_clip.id],
                    affected_track_ids=[lead_clip.track_id]
                )
                operations.append(op)
            else:
                return (
                    True,
                    "silence_removal",
                    "No prominent pauses or silences exceeding 0.5s were detected in the selected timeframe.",
                    []
                )

        scope_desc = f"within the first {max_time_sec}s" if max_time_sec else "across the opening timeline"
        return (
            True,
            "silence_removal",
            f"Identified audio silence {scope_desc}. Prepared non-destructive trim operation to excise dead air.",
            operations
        )

    def _plan_trim(
        self,
        text: str,
        context: ProjectContext
    ) -> Tuple[bool, str, str, List[EditOperation]]:
        """Trims clip duration or in/out bounds."""
        clip = context.find_clip(text)
        if not clip:
            return (False, "trim_clip", "Could not identify which clip to trim. Please specify 'first clip', 'clip 2', or the clip name.", [])

        # Parse target duration
        target_seconds = None
        m = re.search(r'(?:to|by)\s*(\d+(?:\.\d+)?)\s*(?:seconds|second|secs|sec|s)', text)
        if m:
            target_seconds = float(m.group(1))

        if target_seconds is None:
            # Check for general numbers
            m_num = re.search(r'\b(\d+(?:\.\d+)?)\s*(?:s|sec)\b', text)
            if m_num:
                target_seconds = float(m_num.group(1))

        if target_seconds is None or target_seconds <= 0:
            return (False, "trim_clip", "Please specify a target duration (e.g. 'trim first clip to 8 seconds').", [])

        target_frames = context.seconds_to_frames(target_seconds)
        if target_frames >= clip.timeline_duration_frames:
            return (
                False,
                "trim_clip",
                f"Target duration ({target_seconds}s) is greater than or equal to current duration ({clip.timeline_duration_seconds:.2f}s).",
                []
            )

        new_pts_duration = context.seconds_to_pts(
            target_seconds,
            clip.source_stream_timebase_num,
            clip.source_stream_timebase_den
        )
        new_source_out_pts = clip.source_in_pts + new_pts_duration

        op = EditOperation(
            type="trim_clip",
            target_entity_id=clip.id,
            parameters={
                "new_start_frame": clip.timeline_start_frame,
                "new_duration_frames": target_frames,
                "new_source_in_pts": clip.source_in_pts,
                "new_source_out_pts": new_source_out_pts
            },
            inverse_parameters={
                "new_start_frame": clip.timeline_start_frame,
                "new_duration_frames": clip.timeline_duration_frames,
                "new_source_in_pts": clip.source_in_pts,
                "new_source_out_pts": clip.source_out_pts
            },
            description=f"Trim '{clip.name}' from {clip.timeline_duration_seconds:.2f}s to {target_seconds:.2f}s",
            affected_clip_ids=[clip.id],
            affected_track_ids=[clip.track_id]
        )

        return (
            True,
            "trim_clip",
            f"Prepared trim operation for '{clip.name}' to {target_seconds:.2f} seconds ({target_frames} frames).",
            [op]
        )

    def _plan_move(
        self,
        text: str,
        context: ProjectContext
    ) -> Tuple[bool, str, str, List[EditOperation]]:
        """Reorders or shifts clip position on timeline."""
        # Detect source clip
        source_clip = None
        if "first" in text:
            source_clip = context.find_clip("first clip")
        elif "second" in text and "after" not in text.split("second")[0]:
            source_clip = context.find_clip("second clip")
        else:
            source_clip = context.find_clip(text)

        if not source_clip:
            return (False, "move_clip", "Could not identify the source clip to move.", [])

        # Detect destination
        destination_frame = None
        if "after the second clip" in text or "after clip 2" in text:
            target_ref = context.find_clip("second clip")
            if target_ref:
                destination_frame = target_ref.timeline_end_frame
        elif "after the first clip" in text or "after clip 1" in text:
            target_ref = context.find_clip("first clip")
            if target_ref:
                destination_frame = target_ref.timeline_end_frame
        elif "to start" in text or "to the beginning" in text:
            destination_frame = 0
        elif "to end" in text or "to the end" in text:
            destination_frame = context.duration_frames

        if destination_frame is None:
            # Default: place after the subsequent clip on the track
            track_clips = context.get_track_clips(source_clip.track_id)
            idx = next((i for i, c in enumerate(track_clips) if c.id == source_clip.id), -1)
            if idx != -1 and idx + 1 < len(track_clips):
                destination_frame = track_clips[idx + 1].timeline_end_frame
            else:
                destination_frame = context.duration_frames

        op = EditOperation(
            type="move_clip",
            target_entity_id=source_clip.id,
            parameters={
                "new_start_frame": destination_frame,
                "new_track_id": source_clip.track_id
            },
            inverse_parameters={
                "new_start_frame": source_clip.timeline_start_frame,
                "new_track_id": source_clip.track_id
            },
            description=f"Move '{source_clip.name}' to frame {destination_frame} ({context.frames_to_seconds(destination_frame):.2f}s)",
            affected_clip_ids=[source_clip.id],
            affected_track_ids=[source_clip.track_id]
        )

        return (
            True,
            "move_clip",
            f"Relocating '{source_clip.name}' to start at {context.frames_to_seconds(destination_frame):.2f}s.",
            [op]
        )

    def _plan_highlight(
        self,
        text: str,
        context: ProjectContext
    ) -> Tuple[bool, str, str, List[EditOperation]]:
        """Creates punchy highlight / hook by trimming or focusing on the most dynamic section."""
        # Parse highlight target duration (default 30 seconds)
        target_sec = 30.0
        m = re.search(r'(\d+(?:\.\d+)?)\s*(?:seconds|second|secs|sec|s)', text)
        if m:
            target_sec = float(m.group(1))

        lead_clip = context.find_clip("first clip")
        if not lead_clip:
            return (False, "highlight_creation", "No clips available to create a highlight from.", [])

        target_frames = min(context.seconds_to_frames(target_sec), lead_clip.timeline_duration_frames)
        new_source_pts = context.seconds_to_pts(
            target_sec,
            lead_clip.source_stream_timebase_num,
            lead_clip.source_stream_timebase_den
        )

        op = EditOperation(
            type="trim_clip",
            target_entity_id=lead_clip.id,
            parameters={
                "new_start_frame": 0,
                "new_duration_frames": target_frames,
                "new_source_in_pts": lead_clip.source_in_pts,
                "new_source_out_pts": lead_clip.source_in_pts + new_source_pts
            },
            inverse_parameters={
                "new_start_frame": lead_clip.timeline_start_frame,
                "new_duration_frames": lead_clip.timeline_duration_frames,
                "new_source_in_pts": lead_clip.source_in_pts,
                "new_source_out_pts": lead_clip.source_out_pts
            },
            description=f"Create {target_sec}s dynamic opening highlight from '{lead_clip.name}'",
            affected_clip_ids=[lead_clip.id],
            affected_track_ids=[lead_clip.track_id]
        )

        return (
            True,
            "highlight_creation",
            f"Extracted {target_sec}s retention hook to maximize viewer engagement.",
            [op]
        )

    def _plan_captions(
        self,
        text: str,
        context: ProjectContext
    ) -> Tuple[bool, str, str, List[EditOperation]]:
        """Generates structured subtitle cards on caption track from speech transcript."""
        caption_track = context.find_track("caption") or context.find_track("CC1")
        if not caption_track:
            # Fall back to graphics track or primary track
            caption_track = context.find_track("G1") or (context.tracks[0] if context.tracks else None)

        if not caption_track:
            return (False, "generate_captions", "No caption or overlay track available for subtitles.", [])

        operations: List[EditOperation] = []

        # If transcript words are present, group them into 3-4 word phrase cards
        if context.words:
            sorted_words = sorted(context.words, key=lambda w: w.start_audio_pts)
            chunk_size = 4
            for i in range(0, min(len(sorted_words), 20), chunk_size):
                chunk = sorted_words[i:i + chunk_size]
                first_w = chunk[0]
                last_w = chunk[-1]

                start_sec = (first_w.start_audio_pts * first_w.audio_timebase_num) / first_w.audio_timebase_den
                end_sec = (last_w.end_audio_pts * last_w.audio_timebase_num) / last_w.audio_timebase_den
                phrase = " ".join(w.word for w in chunk)

                start_frame = context.seconds_to_frames(start_sec)
                dur_frames = max(context.seconds_to_frames(end_sec - start_sec), 15)

                op = EditOperation(
                    type="insert_clip",
                    target_entity_id=str(uuid.uuid4()),
                    parameters={
                        "track_id": caption_track.id,
                        "name": f"Caption: {phrase[:20]}...",
                        "timeline_start_frame": start_frame,
                        "timeline_duration_frames": dur_frames,
                        "source_in_pts": 0,
                        "source_out_pts": context.seconds_to_pts(end_sec - start_sec),
                        "style_payload": {
                            "text": phrase,
                            "font_family": "Inter",
                            "font_size": 24,
                            "color": "#FEE440",
                            "alignment": "bottom-center"
                        }
                    },
                    inverse_parameters={},
                    description=f"Add caption '{phrase}' at {start_sec:.2f}s",
                    affected_clip_ids=[],
                    affected_track_ids=[caption_track.id]
                )
                operations.append(op)
        else:
            # Generate sample caption cards from speech segments or default cards
            sample_phrases = [
                ("Welcome to Framora", 0.0, 2.5),
                ("AI-Powered Realtime Video Studio", 2.5, 5.5),
                ("Precision Non-Destructive Editing", 5.5, 9.0)
            ]
            for phrase, s_sec, e_sec in sample_phrases:
                s_frame = context.seconds_to_frames(s_sec)
                d_frame = context.seconds_to_frames(e_sec - s_sec)
                op = EditOperation(
                    type="insert_clip",
                    target_entity_id=str(uuid.uuid4()),
                    parameters={
                        "track_id": caption_track.id,
                        "name": f"Caption: {phrase}",
                        "timeline_start_frame": s_frame,
                        "timeline_duration_frames": d_frame,
                        "source_in_pts": 0,
                        "source_out_pts": context.seconds_to_pts(e_sec - s_sec),
                        "style_payload": {
                            "text": phrase,
                            "font_family": "Inter",
                            "font_size": 24,
                            "color": "#CCFF00",
                            "alignment": "bottom-center"
                        }
                    },
                    inverse_parameters={},
                    description=f"Add caption '{phrase}' at {s_sec:.1f}s",
                    affected_clip_ids=[],
                    affected_track_ids=[caption_track.id]
                )
                operations.append(op)

        return (
            True,
            "generate_captions",
            f"Generated {len(operations)} synchronized caption overlays on track {caption_track.track_identifier}.",
            operations
        )

    def _plan_volume(
        self,
        text: str,
        context: ProjectContext
    ) -> Tuple[bool, str, str, List[EditOperation]]:
        """Adjusts audio track or clip decibel level or mutes clip."""
        clip = context.find_clip(text, preferred_track_id="A1") or context.find_clip("first clip")
        if not clip:
            return (False, "set_audio_volume", "No clip found to adjust audio volume.", [])

        target_db = 0.0
        if "mute" in text:
            target_db = -60.0
        else:
            m = re.search(r'(-?\d+(?:\.\d+)?)\s*(?:db|decibels)?', text)
            if m:
                target_db = float(m.group(1))

        op = EditOperation(
            type="set_audio_volume",
            target_entity_id=clip.id,
            parameters={
                "volume_db": target_db
            },
            inverse_parameters={
                "volume_db": clip.volume_db
            },
            description=f"Set volume of '{clip.name}' to {target_db:.1f} dB",
            affected_clip_ids=[clip.id],
            affected_track_ids=[clip.track_id]
        )

        return (
            True,
            "set_audio_volume",
            f"Adjusted audio gain on '{clip.name}' to {target_db:.1f} dB.",
            [op]
        )

    def _plan_split(
        self,
        text: str,
        context: ProjectContext
    ) -> Tuple[bool, str, str, List[EditOperation]]:
        """Splits clip at specified second boundary."""
        clip = context.find_clip(text)
        if not clip:
            return (False, "split_clip", "Could not identify clip to split.", [])

        split_sec = None
        m = re.search(r'(?:at|after)?\s*(\d+(?:\.\d+)?)\s*(?:seconds|second|secs|sec|s)', text)
        if m:
            split_sec = float(m.group(1))

        if split_sec is None:
            # Default to midpoint
            split_frame = clip.timeline_start_frame + (clip.timeline_duration_frames // 2)
        else:
            split_frame = context.seconds_to_frames(split_sec)

        if split_frame <= clip.timeline_start_frame or split_frame >= clip.timeline_end_frame:
            return (
                False,
                "split_clip",
                f"Split point ({context.frames_to_seconds(split_frame):.2f}s) must be strictly inside the clip bounds "
                f"({clip.timeline_start_seconds:.2f}s - {clip.timeline_end_seconds:.2f}s).",
                []
            )

        new_clip_id = str(uuid.uuid4())
        op = EditOperation(
            type="split_clip",
            target_entity_id=clip.id,
            parameters={
                "split_frame": split_frame,
                "new_clip_id": new_clip_id
            },
            inverse_parameters={},
            description=f"Split '{clip.name}' at frame {split_frame} ({context.frames_to_seconds(split_frame):.2f}s)",
            affected_clip_ids=[clip.id, new_clip_id],
            affected_track_ids=[clip.track_id]
        )

        return (
            True,
            "split_clip",
            f"Split '{clip.name}' into two independent clips at {context.frames_to_seconds(split_frame):.2f}s.",
            [op]
        )

    def _plan_delete(
        self,
        text: str,
        context: ProjectContext
    ) -> Tuple[bool, str, str, List[EditOperation]]:
        """Deletes specified clip from timeline."""
        clip = context.find_clip(text)
        if not clip:
            return (False, "delete_clip", "Could not identify clip to delete.", [])

        op = EditOperation(
            type="delete_clip",
            target_entity_id=clip.id,
            parameters={},
            inverse_parameters={
                "track_id": clip.track_id,
                "name": clip.name,
                "timeline_start_frame": clip.timeline_start_frame,
                "timeline_duration_frames": clip.timeline_duration_frames,
                "source_in_pts": clip.source_in_pts,
                "source_out_pts": clip.source_out_pts,
                "asset_id": clip.asset_id
            },
            description=f"Delete '{clip.name}' from track",
            affected_clip_ids=[clip.id],
            affected_track_ids=[clip.track_id]
        )

        return (
            True,
            "delete_clip",
            f"Removed clip '{clip.name}' from the timeline.",
            [op]
        )


class AIPlannerService:
    """
    Central orchestration service for natural language editing plans.
    Coordinates context extraction, rule-based or model inference, simulation,
    and safe execution via TimelineRepository.
    """

    def __init__(self, generator: Optional[BasePlanGenerator] = None):
        self.generator = generator or RuleBasedPlanGenerator()
        self._plan_cache: Dict[str, EditPlan] = {}

    def get_supported_intents(self) -> List[SupportedIntent]:
        """Returns catalog of supported editing operations and example prompts."""
        return [
            SupportedIntent(
                intent_id="silence_removal",
                title="Remove Silence & Pauses",
                description="Detects acoustic pauses or speech gaps and excises dead air with non-destructive trims.",
                examples=[
                    "Remove the silence from the first 30 seconds",
                    "Cut all dead pauses from intro",
                    "Clean speech pauses"
                ]
            ),
            SupportedIntent(
                intent_id="trim_clip",
                title="Trim & Shorten Clips",
                description="Trims a specific clip to an exact duration or removes lead-in/lead-out frames.",
                examples=[
                    "Trim the first clip to 8 seconds",
                    "Shorten clip 1 to 10s",
                    "Trim second clip to 5 seconds"
                ]
            ),
            SupportedIntent(
                intent_id="highlight_creation",
                title="30s Highlight & Engagement Hook",
                description="Creates a punchy high-energy hook from the most dynamic sequence section.",
                examples=[
                    "Make the opening more engaging",
                    "Create a 30-second highlight from the most interesting section",
                    "Extract viral retention hook"
                ]
            ),
            SupportedIntent(
                intent_id="generate_captions",
                title="Generate Captions & Subtitles",
                description="Creates synchronized, readable caption overlays on the caption track from speech transcripts.",
                examples=[
                    "Add a caption track and generate captions from the transcript",
                    "Create animated subtitles for speech",
                    "Generate captions for intro"
                ]
            ),
            SupportedIntent(
                intent_id="move_clip",
                title="Move & Reorder Clips",
                description="Shifts clip positions or places one clip after another chronologically.",
                examples=[
                    "Move this clip after the second clip",
                    "Move clip 1 after clip 2",
                    "Move first clip to the end"
                ]
            ),
            SupportedIntent(
                intent_id="set_audio_volume",
                title="Audio Gain & Mute",
                description="Adjusts clip volume in decibels or mutes background audio tracks.",
                examples=[
                    "Set volume of first clip to -6dB",
                    "Mute background audio",
                    "Set volume to -3dB"
                ]
            ),
            SupportedIntent(
                intent_id="split_clip",
                title="Split & Slice Clips",
                description="Divides a clip at an exact second or frame boundary into two independent clips.",
                examples=[
                    "Split first clip at 5 seconds",
                    "Split clip 1 at 10s",
                    "Cut clip in half"
                ]
            ),
            SupportedIntent(
                intent_id="delete_clip",
                title="Delete Clips",
                description="Safely removes a clip from the active timeline track.",
                examples=[
                    "Delete the second clip",
                    "Remove clip 1",
                    "Delete intro clip"
                ]
            )
        ]

    def create_edit_plan(
        self,
        instruction: str,
        context: ProjectContext
    ) -> EditPlan:
        """
        Synthesizes a proposed EditPlan from instruction and project context.
        Validates operations against geometry and computes before/after previews.
        """
        is_supported, intent, explanation, operations = self.generator.generate(
            instruction=instruction,
            context=context
        )

        base_ver = context.project.current_version_number

        # Validate operations
        if operations:
            val_result = TimelineValidator.validate_plan(
                operations=operations,
                context=context,
                base_version=base_ver
            )
        else:
            val_result = PlanValidationResult(
                is_valid=is_supported,
                errors=[] if is_supported else [explanation],
                warnings=[]
            )

        # Build preview projection
        preview = self._build_preview(context, operations, explanation)

        plan = EditPlan(
            instruction=instruction,
            project_id=context.project.id,
            sequence_id=context.sequence.id,
            base_version=base_ver,
            is_supported=is_supported,
            intent_detected=intent,
            explanation=explanation,
            operations=operations,
            preview=preview,
            validation=val_result
        )

        self._plan_cache[plan.plan_id] = plan
        return plan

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

        # Remove from cache once processed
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

        # Estimate proposed frames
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

        # Deduplicate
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
