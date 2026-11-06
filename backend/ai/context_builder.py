"""
FRAMORA AI Project & Timeline Context Builder.
Constructs rich, queryable contextual models of sequences, tracks, clips,
transcripts, and media analysis for deterministic AI planning.
"""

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
        """Resolves track by UUID, identifier (V1, A1, CC1, G1), or track type."""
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

    def get_speech_silences(self, max_time_seconds: Optional[float] = None, min_gap_seconds: float = 0.6) -> List[Tuple[float, float]]:
        """
        Identifies pauses in speech from transcript tokens longer than min_gap_seconds.
        Returns list of (start_seconds, end_seconds).
        """
        if not self.words:
            return []

        sorted_words = sorted(self.words, key=lambda w: w.start_audio_pts)
        silences: List[Tuple[float, float]] = []

        first_word = sorted_words[0]
        first_word_start = (first_word.start_audio_pts * first_word.audio_timebase_num) / first_word.audio_timebase_den
        if first_word_start >= min_gap_seconds:
            silences.append((0.0, first_word_start))

        for i in range(len(sorted_words) - 1):
            curr_w = sorted_words[i]
            next_w = sorted_words[i + 1]

            curr_end = (curr_w.end_audio_pts * curr_w.audio_timebase_num) / curr_w.audio_timebase_den
            next_start = (next_w.start_audio_pts * next_w.audio_timebase_num) / next_w.audio_timebase_den

            if next_start - curr_end >= min_gap_seconds:
                if max_time_seconds is None or curr_end < max_time_seconds:
                    end_bound = min(next_start, max_time_seconds) if max_time_seconds else next_start
                    silences.append((curr_end, end_bound))

        return silences

    def get_visual_scenes(self) -> List[MediaSegment]:
        """Returns all visual scene segments ordered by start_pts."""
        scenes = [s for s in self.segments if s.segment_type == "visual_scene"]
        scenes.sort(key=lambda s: s.start_pts)
        return scenes

    def find_scenes_by_query(self, query: str) -> List[MediaSegment]:
        """
        Searches visual scenes whose tags or visual description match query terms.
        Anchored in genuine media intelligence metadata.
        """
        import re
        tokens = set(re.findall(r'\w+', query.lower()))
        scenes = self.get_visual_scenes()
        matches = []
        for s in scenes:
            tags = [t.lower() for t in (s.visual_tags or [])]
            desc = (s.visual_description or "").lower()
            if any(tok in tags or any(tok in t for t in tags) or tok in desc for tok in tokens):
                matches.append(s)
        return matches

    def find_transcript_moment(self, query: str) -> Optional[Tuple[float, float, str, str, int, int]]:
        """
        Searches transcript segments or word tokens for a semantic topic or phrase.
        Returns: (start_sec, end_sec, text, speaker_id, start_pts, end_pts)
        """
        import re
        tokens = [re.sub(r"[^\w\s]", "", t).lower().strip() for t in query.split() if t.strip()]
        if not tokens:
            return None

        # Search speaker turns / phrases first
        speech_segs = [s for s in self.segments if s.segment_type in ("speech_phrase", "speaker_turn") and s.transcript_text]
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
                    # Expand context to 3 words before and 5 words after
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

    def get_most_visually_interesting_scenes(self, top_n: int = 3) -> List[MediaSegment]:
        """Returns top_n visual scenes sorted by motion complexity & visual dynamics."""
        scenes = self.get_visual_scenes()
        if not scenes:
            return []
        sorted_scenes = sorted(scenes, key=lambda s: getattr(s, "motion_score", 0.0) or 0.0, reverse=True)
        return sorted_scenes[:top_n]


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
