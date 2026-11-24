"""
FRAMORA AI Project & Timeline Context Builder (Phase 2D / Phase 2J.2).
Constructs rich, queryable contextual models of sequences, tracks, clips,
transcripts, silence intervals, and media intelligence for natural language AI planning.
"""

import re
from typing import List, Dict, Optional, Tuple, Any
from sqlalchemy.orm import Session
from sqlalchemy import select, and_

try:
    from db.models import (
        Project, Sequence, Track, Clip, MediaAsset, MediaSegment, TranscriptWord
    )
except ImportError:
    from ..db.models import (
        Project, Sequence, Track, Clip, MediaAsset, MediaSegment, TranscriptWord
    )


class TimelineClipContext:
    """Convenience wrapper around a Clip model with computed timing metrics."""
    def __init__(self, clip: Clip, fps_num: int, fps_den: int):
        self.raw = clip
        self.id = clip.id
        self.track_id = clip.track_id
        self.asset_id = clip.asset_id
        self.name = clip.name
        self.timeline_start_frame = clip.timeline_start_frame
        self.timeline_duration_frames = clip.timeline_duration_frames
        self.timeline_end_frame = clip.timeline_start_frame + clip.timeline_duration_frames
        self.source_in_pts = clip.source_in_pts
        self.source_out_pts = clip.source_out_pts
        self.source_stream_timebase_num = clip.source_stream_timebase_num
        self.source_stream_timebase_den = clip.source_stream_timebase_den
        self.volume_db = clip.volume_db

        self.fps_num = fps_num
        self.fps_den = fps_den

    @property
    def timeline_start_seconds(self) -> float:
        return (self.timeline_start_frame * self.fps_den) / self.fps_num

    @property
    def timeline_duration_seconds(self) -> float:
        return (self.timeline_duration_frames * self.fps_den) / self.fps_num

    @property
    def timeline_end_seconds(self) -> float:
        return (self.timeline_end_frame * self.fps_den) / self.fps_num

    @property
    def source_in_seconds(self) -> float:
        return (self.source_in_pts * self.source_stream_timebase_num) / self.source_stream_timebase_den

    @property
    def source_out_seconds(self) -> float:
        return (self.source_out_pts * self.source_stream_timebase_num) / self.source_stream_timebase_den


class ProjectContext:
    """
    Comprehensive snapshot of the project timeline and its media intelligence.
    Supplies the planner with semantic spatial & temporal coordinates.
    """
    def __init__(
        self,
        project: Project,
        sequence: Sequence,
        tracks: List[Track],
        clips: List[Clip],
        assets: List[MediaAsset],
        segments: List[MediaSegment],
        words: List[TranscriptWord]
    ):
        self.project = project
        self.sequence = sequence
        self.tracks = tracks
        self.raw_clips = clips
        self.assets = assets
        self.segments = segments
        self.words = words

        self.fps_num = sequence.fps_numerator or 30
        self.fps_den = sequence.fps_denominator or 1
        self.duration_frames = sequence.duration_frames
        self.version_number = project.current_version_number

        # Wrap clips
        self.clips: List[TimelineClipContext] = [
            TimelineClipContext(c, self.fps_num, self.fps_den) for c in clips
        ]
        self.clips_by_id: Dict[str, TimelineClipContext] = {c.id: c for c in self.clips}
        self.tracks_by_id: Dict[str, Track] = {t.id: t for t in tracks}

    @property
    def duration_seconds(self) -> float:
        return (self.duration_frames * self.fps_den) / self.fps_num

    def seconds_to_frames(self, sec: float) -> int:
        return round((sec * self.fps_num) / self.fps_den)

    def frames_to_seconds(self, frames: int) -> float:
        return (frames * self.fps_den) / self.fps_num

    def seconds_to_pts(self, sec: float, timebase_num: int = 1, timebase_den: int = 90000) -> int:
        return round((sec * timebase_den) / timebase_num)

    def pts_to_seconds(self, pts: int, timebase_num: int = 1, timebase_den: int = 90000) -> float:
        return (pts * timebase_num) / timebase_den

    def get_track_clips(self, track_id: str) -> List[TimelineClipContext]:
        """Returns chronological list of clips located on the specified track."""
        c_list = [c for c in self.clips if c.track_id == track_id]
        c_list.sort(key=lambda x: x.timeline_start_frame)
        return c_list

    def find_track(self, identifier: str) -> Optional[Track]:
        """Resolves track by UUID, identifier (V1, V2, A1, A2, CC1, G1), or track type."""
        clean = identifier.strip().lower()
        if clean in self.tracks_by_id:
            return self.tracks_by_id[clean]
        for t in self.tracks:
            if t.track_identifier.lower() == clean:
                return t
            if t.track_type.lower() == clean:
                return t
            if clean in ("video", "main", "primary", "v1") and t.track_identifier.upper() == "V1":
                return t
            if clean in ("overlay", "broll", "v2") and t.track_identifier.upper() == "V2":
                return t
            if clean in ("audio", "voice", "voiceover", "sound", "a1") and t.track_identifier.upper() == "A1":
                return t
            if clean in ("caption", "captions", "subtitles", "cc", "cc1") and t.track_identifier.upper() in ("CC", "CC1"):
                return t
        return None

    def find_clip(self, reference: str, preferred_track_id: Optional[str] = None) -> Optional[TimelineClipContext]:
        """
        Resolves clip by UUID, title match, or ordinal phrase
        (e.g., 'first clip', 'clip 1', 'second clip', 'last clip').
        """
        ref = reference.strip().lower()

        # 1. Exact ID
        if ref in self.clips_by_id:
            return self.clips_by_id[ref]

        # 2. Scope clips to preferred track or primary video track V1
        track = self.find_track(preferred_track_id or "V1")
        track_clips = self.get_track_clips(track.id) if track else sorted(self.clips, key=lambda x: x.timeline_start_frame)

        # 3. Ordinal checks
        if "first" in ref or ref in ("clip 1", "clip 0", "1st clip", "opening clip", "intro"):
            return track_clips[0] if track_clips else None
        if "second" in ref or ref in ("clip 2", "2nd clip"):
            return track_clips[1] if len(track_clips) > 1 else None
        if "third" in ref or ref in ("clip 3", "3rd clip"):
            return track_clips[2] if len(track_clips) > 2 else None
        if "fourth" in ref or ref in ("clip 4", "4th clip"):
            return track_clips[3] if len(track_clips) > 3 else None
        if "last" in ref or "outro" in ref or "final clip" in ref:
            return track_clips[-1] if track_clips else None

        # 4. Partial Name match
        for c in track_clips:
            if ref in c.name.lower():
                return c
        for c in self.clips:
            if ref in c.name.lower():
                return c

        return track_clips[0] if track_clips else None

    def get_speech_silences(self, max_time_seconds: Optional[float] = None, min_gap_seconds: float = 0.5) -> List[Tuple[float, float]]:
        """
        Identifies pauses in speech from recorded silence segments or transcript tokens longer than min_gap_seconds.
        Returns list of (start_seconds, end_seconds).
        """
        # 1. First check explicit silence segments recorded during Phase 2J.1
        silence_segs = [s for s in self.segments if s.segment_type == "silence"]
        if silence_segs:
            silences = []
            for s in silence_segs:
                tb_num = s.timebase_num or 1
                tb_den = s.timebase_den or 48000
                st = (s.start_pts * tb_num) / tb_den
                en = (s.end_pts * tb_num) / tb_den
                dur = en - st
                if dur >= min_gap_seconds:
                    if max_time_seconds is None or st < max_time_seconds:
                        silences.append((round(st, 3), round(min(en, max_time_seconds) if max_time_seconds else en, 3)))
            if silences:
                return silences

        # 2. Fallback to transcript token spacing
        if not self.words:
            return []

        sorted_words = sorted(self.words, key=lambda w: w.start_audio_pts)
        silences = []

        first_word = sorted_words[0]
        first_word_start = (first_word.start_audio_pts * first_word.audio_timebase_num) / first_word.audio_timebase_den
        if first_word_start >= min_gap_seconds:
            silences.append((0.0, round(first_word_start, 3)))

        for i in range(len(sorted_words) - 1):
            curr_w = sorted_words[i]
            next_w = sorted_words[i + 1]

            curr_end = (curr_w.end_audio_pts * curr_w.audio_timebase_num) / curr_w.audio_timebase_den
            next_start = (next_w.start_audio_pts * next_w.audio_timebase_num) / next_w.audio_timebase_den

            if next_start - curr_end >= min_gap_seconds:
                if max_time_seconds is None or curr_end < max_time_seconds:
                    end_bound = min(next_start, max_time_seconds) if max_time_seconds else next_start
                    silences.append((round(curr_end, 3), round(end_bound, 3)))

        return silences

    def get_filler_words(self) -> List[Dict[str, Any]]:
        """Identifies common speech disfluencies and filler words in transcript."""
        filler_patterns = {"um", "uh", "you know", "like", "so", "actually", "basically"}
        results = []
        for w in (self.words or []):
            clean = getattr(w, "cleaned_word", "").lower()
            if clean in filler_patterns:
                tb_num = getattr(w, "audio_timebase_num", 1) or 1
                tb_den = getattr(w, "audio_timebase_den", 48000) or 48000
                st_sec = (w.start_audio_pts * tb_num) / tb_den
                en_sec = (w.end_audio_pts * tb_num) / tb_den
                results.append({
                    "word": w.word,
                    "start_seconds": round(st_sec, 3),
                    "end_seconds": round(en_sec, 3),
                    "start_pts": w.start_audio_pts,
                    "end_pts": w.end_audio_pts,
                    "confidence": getattr(w, "confidence", 1.0)
                })
        return results

    def find_repeated_takes(self) -> List[Dict[str, Any]]:
        """Detects consecutive speech utterances with high n-gram overlap (false starts)."""
        speech_segs = [s for s in self.segments if s.segment_type in ("speech_phrase", "speaker_turn") and s.transcript_text]
        repeats = []
        for i in range(len(speech_segs) - 1):
            t1 = speech_segs[i].transcript_text.strip().lower()
            t2 = speech_segs[i + 1].transcript_text.strip().lower()

            words1 = set(t1.split()[:5])
            words2 = set(t2.split()[:5])
            if len(words1) >= 3 and len(words2) >= 3:
                overlap = len(words1.intersection(words2)) / min(len(words1), len(words2))
                if overlap >= 0.7:
                    tb_num = speech_segs[i].timebase_num or 1
                    tb_den = speech_segs[i].timebase_den or 48000
                    st = (speech_segs[i].start_pts * tb_num) / tb_den
                    en = (speech_segs[i].end_pts * tb_num) / tb_den
                    repeats.append({
                        "repeated_take_segment_id": speech_segs[i].id,
                        "start_seconds": round(st, 3),
                        "end_seconds": round(en, 3),
                        "transcript": speech_segs[i].transcript_text,
                        "succeeded_by": speech_segs[i + 1].transcript_text
                    })
        return repeats

    def get_intro_speech_boundary(self) -> float:
        """Finds the timestamp when actual speech starts in the sequence."""
        if not self.words:
            return 0.0
        sorted_words = sorted(self.words, key=lambda w: w.start_audio_pts)
        first_w = sorted_words[0]
        tb_num = first_w.audio_timebase_num or 1
        tb_den = first_w.audio_timebase_den or 48000
        return round((first_w.start_audio_pts * tb_num) / tb_den, 3)

    def get_best_opening_hook(self) -> Optional[Tuple[float, float, str]]:
        """
        Finds the highest-engagement moment for an opening hook based on
        scene motion complexity or dialogue excitement.
        Returns: (start_sec, end_sec, description)
        """
        scenes = self.get_visual_scenes()
        if scenes:
            top_scene = max(scenes, key=lambda s: getattr(s, "motion_score", 0.0) or 0.0)
            tb_num = top_scene.timebase_num or 1
            tb_den = top_scene.timebase_den or 90000
            st = (top_scene.start_pts * tb_num) / tb_den
            en = (top_scene.end_pts * tb_num) / tb_den
            desc = top_scene.visual_description or "High-energy visual moment"
            return (round(st, 3), round(en, 3), desc)
        return None

    def get_visual_scenes(self) -> List[MediaSegment]:
        """Returns all visual scene segments ordered by start_pts."""
        scenes = [s for s in self.segments if s.segment_type == "visual_scene"]
        scenes.sort(key=lambda s: s.start_pts)
        return scenes

    def get_most_visually_interesting_scenes(self, top_n: int = 3) -> List[MediaSegment]:
        """Returns top visual scenes ranked by motion score and confidence."""
        scenes = self.get_visual_scenes()
        scenes.sort(key=lambda s: (getattr(s, "motion_score", 0.0) or 0.0, getattr(s, "confidence_score", 0.0) or 0.0), reverse=True)
        return scenes[:top_n]

    def find_scenes_by_query(self, query: str) -> List[MediaSegment]:
        """Searches visual scenes whose tags or visual description match query terms."""
        tokens = set(re.findall(r'\w+', query.lower()))
        scenes = self.get_visual_scenes()
        matches = []
        for s in scenes:
            tags = [t.lower() for t in (s.visual_tags or [])]
            desc = (s.visual_description or "").lower()
            aligned = (s.transcript_text or "").lower()
            if any(tok in tags or any(tok in t for t in tags) or tok in desc or tok in aligned for tok in tokens):
                matches.append(s)
        return matches

    def find_transcript_moment(self, query: str) -> Optional[Tuple[float, float, str, str, int, int]]:
        """
        Searches transcript segments or word tokens for a semantic topic or phrase.
        Returns: (start_sec, end_sec, text, speaker_id, start_pts, end_pts)
        """
        tokens = [re.sub(r"[^\w\s]", "", t).lower().strip() for t in query.split() if t.strip()]
        if not tokens:
            return None

        # Search speaker turns / phrases first
        speech_segs = [s for s in self.segments if s.segment_type in ("speech_phrase", "speaker_turn", "visual_scene") and s.transcript_text]
        for seg in speech_segs:
            text_lower = seg.transcript_text.lower()
            if any(tok in text_lower for tok in tokens):
                tb_num = seg.timebase_num or 1
                tb_den = seg.timebase_den or 48000
                st_sec = (seg.start_pts * tb_num) / tb_den
                en_sec = (seg.end_pts * tb_num) / tb_den
                return (round(st_sec, 3), round(en_sec, 3), seg.transcript_text, seg.speaker_id, seg.start_pts, seg.end_pts)

        # Fallback to transcript words
        if self.words:
            for i, w in enumerate(self.words):
                if any(tok == w.cleaned_word for tok in tokens):
                    tb_num = w.audio_timebase_num or 1
                    tb_den = w.audio_timebase_den or 48000
                    start_idx = max(0, i - 2)
                    end_idx = min(len(self.words), i + 6)
                    window = self.words[start_idx:end_idx]
                    st_pts = window[0].start_audio_pts
                    en_pts = window[-1].end_audio_pts
                    st_sec = (st_pts * tb_num) / tb_den
                    en_sec = (en_pts * tb_num) / tb_den
                    phrase = " ".join(item.word for item in window)
                    speaker = getattr(w, "speaker_id", "Speaker 1")
                    return (round(st_sec, 3), round(en_sec, 3), phrase, speaker, st_pts, en_pts)

        return None

    def get_compact_context_for_prompt(self) -> Dict[str, Any]:
        """Produces a concise, non-bloated JSON snapshot of timeline context for planning."""
        clips_summary = [
            {
                "id": c.id,
                "name": c.name,
                "track": self.tracks_by_id[c.track_id].track_identifier if c.track_id in self.tracks_by_id else "V1",
                "start_seconds": round(c.timeline_start_seconds, 2),
                "duration_seconds": round(c.timeline_duration_seconds, 2),
                "volume_db": c.volume_db
            }
            for c in self.clips[:15]
        ]
        silence_summary = self.get_speech_silences(min_gap_seconds=0.6)[:5]
        scenes_summary = [
            {
                "index": idx + 1,
                "start_seconds": round((s.start_pts * (s.timebase_num or 1)) / (s.timebase_den or 90000), 2),
                "tags": (s.visual_tags or [])[:3],
                "dialogue_snippet": (s.transcript_text or "")[:40]
            }
            for idx, s in enumerate(self.get_visual_scenes()[:8])
        ]
        return {
            "project_id": self.project.id,
            "project_version": self.project.current_version_number,
            "duration_seconds": round(self.duration_seconds, 2),
            "fps": round(self.fps_num / self.fps_den, 2),
            "clips_count": len(self.clips),
            "primary_clips": clips_summary,
            "silence_intervals": silence_summary,
            "scenes": scenes_summary
        }


def build_project_context(session: Session, project_id: str) -> Optional[ProjectContext]:
    """Loads all relevant relational entities for a project and builds ProjectContext."""
    project = session.get(Project, project_id)
    if not project:
        return None

    sequence = session.execute(
        select(Sequence).where(Sequence.project_id == project_id)
    ).scalar_one_or_none()
    if not sequence:
        return None

    tracks = session.execute(
        select(Track).where(Track.sequence_id == sequence.id).order_by(Track.z_index.asc())
    ).scalars().all()

    clips = session.execute(
        select(Clip)
        .join(Track, Clip.track_id == Track.id)
        .where(Track.sequence_id == sequence.id)
        .order_by(Clip.timeline_start_frame.asc())
    ).scalars().all()

    assets = session.execute(
        select(MediaAsset).where(MediaAsset.project_id == project_id)
    ).scalars().all()
    asset_ids = [a.id for a in assets]

    segments = []
    words = []
    if asset_ids:
        segments = session.execute(
            select(MediaSegment)
            .where(MediaSegment.asset_id.in_(asset_ids))
            .order_by(MediaSegment.start_pts.asc())
        ).scalars().all()

        words = session.execute(
            select(TranscriptWord)
            .where(TranscriptWord.asset_id.in_(asset_ids))
            .order_by(TranscriptWord.start_audio_pts.asc())
        ).scalars().all()

    return ProjectContext(
        project=project,
        sequence=sequence,
        tracks=tracks,
        clips=clips,
        assets=assets,
        segments=segments,
        words=words
    )
