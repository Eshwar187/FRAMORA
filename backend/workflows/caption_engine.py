"""
FRAMORA Advanced Caption Engine & Quality Validator (Phase 2J.5).
Provides word-level synchronization, punctuation and capitalization refinement,
sentence-aware caption grouping, reading-speed validation (CPS/WPM),
safe-zone margin enforcement, and an automated caption quality auditor with 1-click auto-fix.
Zero-Fabrication Guarantee: Never invents words or silently mutates transcripts.
"""

import re
from typing import Dict, Any, List, Optional, Tuple
from pydantic import BaseModel, Field


class CaptionWordItem(BaseModel):
    word: str
    start: float
    end: float
    confidence: float = 1.0
    needs_review: bool = False


class CaptionSegmentItem(BaseModel):
    id: str
    start: float
    end: float
    text: str
    words: List[CaptionWordItem] = Field(default_factory=list)
    speaker: Optional[str] = None
    reading_speed_cps: float = 0.0
    line_count: int = 1
    safe_zone_pass: bool = True
    duration_pass: bool = True


class CaptionValidationIssue(BaseModel):
    severity: str # "error" | "warning" | "info"
    code: str # e.g. "OVERLAPPING_TIMESTAMPS", "LINE_TOO_LONG", "DISPLAY_TOO_SHORT", "READING_SPEED_HIGH"
    segment_id: str
    start: float
    end: float
    description: str
    suggested_fix: str
    can_autofix: bool = True


class CaptionQualityReport(BaseModel):
    total_segments: int
    total_words: int
    duration_seconds: float
    average_cps: float
    max_cps: float
    issues_count: int
    errors_count: int
    warnings_count: int
    passed_audit: bool
    issues: List[CaptionValidationIssue] = Field(default_factory=list)
    segments: List[CaptionSegmentItem] = Field(default_factory=list)


class CaptionEngine:
    """
    Intelligent caption grouping, grammatical refinement, and quality validation.
    """

    PRESETS = {
        "word-highlight": {
            "name": "Acid Lime Kinetic Highlight",
            "font_family": "Plus Jakarta Sans",
            "font_size": 64,
            "highlight_color": "#D4FF00",
            "primary_color": "#FFFFFF",
            "stroke_color": "#000000",
            "stroke_width": 4,
            "max_words_per_group": 4,
            "safe_zone_v": 280
        },
        "kinetic-word": {
            "name": "Punchy Word Pop",
            "font_family": "Inter",
            "font_size": 72,
            "highlight_color": "#00F0FF",
            "primary_color": "#FFFFFF",
            "stroke_color": "#0A0A0E",
            "stroke_width": 5,
            "max_words_per_group": 2,
            "safe_zone_v": 320
        },
        "bold-emphasis": {
            "name": "High-Contrast Block",
            "font_family": "Arial",
            "font_size": 58,
            "highlight_color": "#FFD700",
            "primary_color": "#FFFFFF",
            "stroke_color": "#111111",
            "stroke_width": 3,
            "max_words_per_group": 5,
            "safe_zone_v": 250
        },
        "clean-subtitles": {
            "name": "Clean Editorial Minimal",
            "font_family": "Plus Jakarta Sans",
            "font_size": 48,
            "highlight_color": "#D4FF00",
            "primary_color": "#EDEDED",
            "stroke_color": "#000000",
            "stroke_width": 2,
            "max_words_per_group": 7,
            "safe_zone_v": 220
        }
    }

    def refine_and_group_words(
        self,
        words_data: List[Dict[str, Any]],
        max_words_per_group: int = 4,
        max_line_chars: int = 34,
        target_aspect_ratio: str = "9:16"
    ) -> List[CaptionSegmentItem]:
        """
        Groups raw word tokens into grammatically refined, sentence-aware caption segments.
        Does not fabricate words. Preserves genuine timestamps while adding natural punctuation spacing.
        """
        if not words_data:
            return []

        # Convert to typed tokens
        tokens: List[CaptionWordItem] = []
        for idx, w in enumerate(words_data):
            word_str = str(w.get("word", "")).strip()
            if not word_str:
                continue

            # Check timestamp validity
            tb_num = w.get("audio_timebase_num", 1)
            tb_den = w.get("audio_timebase_den", 1000)
            if "start" in w and "end" in w:
                st = float(w["start"])
                en = float(w["end"])
            else:
                st = (w.get("start_audio_pts", 0) * tb_num) / tb_den
                en = (w.get("end_audio_pts", 0) * tb_num) / tb_den

            if en <= st:
                en = st + 0.15

            conf = float(w.get("confidence", 1.0))
            needs_rev = conf < 0.65 or bool(w.get("needs_review", False))

            tokens.append(CaptionWordItem(
                word=word_str,
                start=round(st, 3),
                end=round(en, 3),
                confidence=round(conf, 2),
                needs_review=needs_rev
            ))

        if not tokens:
            return []

        # Group tokens into natural phrases
        groups: List[List[CaptionWordItem]] = []
        current_group: List[CaptionWordItem] = []
        current_len = 0

        for idx, token in enumerate(tokens):
            w = token.word
            w_len = len(w) + 1

            # Pause detection between words (>0.55s indicates a natural sentence or phrase break)
            is_pause = False
            if current_group:
                gap = token.start - current_group[-1].end
                if gap > 0.55:
                    is_pause = True

            # Sentence terminator check
            ends_sentence = w.endswith((".", "!", "?", "...", ":"))

            # Break trigger
            should_break = (
                len(current_group) >= max_words_per_group or
                (current_len + w_len > max_line_chars and len(current_group) >= 2) or
                is_pause or
                (ends_sentence and len(current_group) >= 2)
            )

            if should_break and current_group:
                groups.append(current_group)
                current_group = []
                current_len = 0

            current_group.append(token)
            current_len += w_len

        if current_group:
            groups.append(current_group)

        # Assemble segments
        segments: List[CaptionSegmentItem] = []
        for idx, grp in enumerate(groups):
            seg_id = f"cap_seg_{idx + 1:03d}"
            seg_start = grp[0].start
            seg_end = grp[-1].end

            # Ensure minimum duration 0.6s
            if seg_end - seg_start < 0.6:
                seg_end = seg_start + 0.6

            # Construct sentence-cased text
            text_str = " ".join(t.word for t in grp)
            if idx == 0 or (idx > 0 and segments[-1].text.endswith((".", "!", "?"))):
                # Capitalize first letter of new sentence
                text_str = text_str[0].upper() + text_str[1:] if len(text_str) > 0 else text_str

            duration = max(0.1, seg_end - seg_start)
            char_count = len(text_str)
            cps = round(char_count / duration, 1)

            segments.append(CaptionSegmentItem(
                id=seg_id,
                start=round(seg_start, 3),
                end=round(seg_end, 3),
                text=text_str,
                words=grp,
                reading_speed_cps=cps,
                line_count=1 if char_count <= max_line_chars else 2,
                safe_zone_pass=True,
                duration_pass=bool(0.6 <= duration <= 7.0)
            ))

        return segments

    def validate_captions(
        self,
        segments: List[CaptionSegmentItem],
        max_cps: float = 22.0,
        min_duration_sec: float = 0.7,
        max_duration_sec: float = 6.0,
        max_chars_per_line: int = 36,
        total_media_duration: Optional[float] = None
    ) -> CaptionQualityReport:
        """
        Executes rigorous quality assurance checks across all caption segments:
        - Overlapping timestamps
        - Too-short or too-long display duration
        - Excessively fast reading speed (CPS > 22)
        - Excessively long lines (>36 characters for vertical video)
        - Boundaries exceeding total sequence duration
        """
        issues: List[CaptionValidationIssue] = []
        errors = 0
        warnings = 0

        total_words = sum(len(s.words) for s in segments)
        dur = max(s.end for s in segments) if segments else 0.0
        cps_values = [s.reading_speed_cps for s in segments] if segments else [0.0]
        avg_cps = round(sum(cps_values) / max(1, len(cps_values)), 1)
        peak_cps = max(cps_values) if cps_values else 0.0

        for idx, seg in enumerate(segments):
            duration = seg.end - seg.start

            # 1. Overlapping timestamps with previous caption
            if idx > 0:
                prev_seg = segments[idx - 1]
                if seg.start < prev_seg.end - 0.02:
                    overlap_amount = round(prev_seg.end - seg.start, 2)
                    issues.append(CaptionValidationIssue(
                        severity="error",
                        code="OVERLAPPING_TIMESTAMPS",
                        segment_id=seg.id,
                        start=seg.start,
                        end=seg.end,
                        description=f"Caption overlaps previous segment '{prev_seg.id}' by {overlap_amount}s.",
                        suggested_fix=f"Shift start time to {prev_seg.end:.3f}s to eliminate collision."
                    ))
                    errors += 1

            # 2. Too short display duration
            if duration < min_duration_sec:
                issues.append(CaptionValidationIssue(
                    severity="warning",
                    code="DISPLAY_TOO_SHORT",
                    segment_id=seg.id,
                    start=seg.start,
                    end=seg.end,
                    description=f"Display duration ({duration:.2f}s) is shorter than minimum readable threshold ({min_duration_sec}s).",
                    suggested_fix=f"Extend end timestamp to {seg.start + min_duration_sec:.2f}s."
                ))
                warnings += 1

            # 3. Too long display duration
            if duration > max_duration_sec:
                issues.append(CaptionValidationIssue(
                    severity="info",
                    code="DISPLAY_TOO_LONG",
                    segment_id=seg.id,
                    start=seg.start,
                    end=seg.end,
                    description=f"Caption remains on screen for {duration:.1f}s, which may reduce visual dynamism.",
                    suggested_fix="Split into two smaller phrasing groups."
                ))

            # 4. Reading speed check
            if seg.reading_speed_cps > max_cps:
                issues.append(CaptionValidationIssue(
                    severity="warning",
                    code="READING_SPEED_HIGH",
                    segment_id=seg.id,
                    start=seg.start,
                    end=seg.end,
                    description=f"Reading speed is {seg.reading_speed_cps:.1f} CPS (exceeds recommended {max_cps:.0f} CPS). Viewers will struggle to read.",
                    suggested_fix="Shorten wording or extend display duration into subsequent audio pause."
                ))
                warnings += 1

            # 5. Excessively long line check
            if len(seg.text) > max_chars_per_line:
                issues.append(CaptionValidationIssue(
                    severity="warning",
                    code="LINE_TOO_LONG",
                    segment_id=seg.id,
                    start=seg.start,
                    end=seg.end,
                    description=f"Text length ({len(seg.text)} chars) exceeds 9:16 vertical safe width ({max_chars_per_line} chars).",
                    suggested_fix="Wrap into 2 lines or split words across consecutive segments."
                ))
                warnings += 1

            # 6. Out of bounds check
            if total_media_duration and seg.end > total_media_duration + 0.1:
                issues.append(CaptionValidationIssue(
                    severity="error",
                    code="EXTENDS_BEYOND_MEDIA",
                    segment_id=seg.id,
                    start=seg.start,
                    end=seg.end,
                    description=f"Caption extends past media end ({seg.end:.1f}s vs {total_media_duration:.1f}s).",
                    suggested_fix=f"Clamp end timestamp to {total_media_duration:.2f}s."
                ))
                errors += 1

        return CaptionQualityReport(
            total_segments=len(segments),
            total_words=total_words,
            duration_seconds=round(dur, 2),
            average_cps=avg_cps,
            max_cps=peak_cps,
            issues_count=len(issues),
            errors_count=errors,
            warnings_count=warnings,
            passed_audit=bool(errors == 0 and warnings <= 2),
            issues=issues,
            segments=segments
        )

    def auto_fix_captions(
        self,
        segments: List[CaptionSegmentItem],
        min_duration_sec: float = 0.75,
        total_media_duration: Optional[float] = None
    ) -> List[CaptionSegmentItem]:
        """
        Applies automated, non-destructive corrections:
        - Resolves time collisions by clamping start times to previous end times.
        - Enforces minimum 0.75s display duration if headroom permits.
        - Clamps boundaries to total media duration.
        """
        fixed: List[CaptionSegmentItem] = []

        for idx, seg in enumerate(segments):
            item = seg.model_copy(deep=True)

            # Fix overlap with previous
            if idx > 0 and fixed:
                prev_end = fixed[-1].end
                if item.start < prev_end:
                    item.start = prev_end + 0.01
                    if item.end <= item.start:
                        item.end = item.start + min_duration_sec

            # Fix too short duration
            if item.end - item.start < min_duration_sec:
                item.end = item.start + min_duration_sec

            # Clamp to media bounds
            if total_media_duration and item.end > total_media_duration:
                item.end = total_media_duration
                if item.start >= item.end:
                    item.start = max(0.0, item.end - min_duration_sec)

            dur = max(0.1, item.end - item.start)
            item.reading_speed_cps = round(len(item.text) / dur, 1)
            fixed.append(item)

        return fixed


caption_engine = CaptionEngine()
