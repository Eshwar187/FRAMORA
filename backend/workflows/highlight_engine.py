"""
FRAMORA Multi-Factor Intelligent Highlight Discovery Engine (Phase 2F).
Combines transcript relevance, speech density, scene boundaries, motion dynamics,
topic continuity, and sentence boundary completeness to surface high-engagement
candidates for vertical Shorts. Does not rely on motion score alone.
"""

import math
from typing import List, Dict, Any, Optional, Tuple
from .schemas import HighlightCriteria, HighlightCandidate, SceneRef


HOOK_STARTERS = [
    "you", "your", "if", "why", "how", "stop", "never", "the secret", 
    "in order to", "once you", "what if", "imagine", "the truth", "nobody",
    "the biggest", "don't", "do not", "most people", "here is", "this is",
    "the reason", "watch this", "think about"
]

DANGLING_OPENERS = {"and", "but", "so", "because", "or", "also", "then", "which", "with"}
DANGLING_CLOSERS = {"and", "but", "or", "because", "if", "that", "the", "a", "an", "with", "to"}


class HighlightEngine:
    """
    Evaluates video media through acoustic, lexical, structural, and visual lenses
    to discover cohesive, non-overlapping candidate highlights.
    """

    def __init__(self, criteria: Optional[HighlightCriteria] = None):
        self.criteria = criteria or HighlightCriteria()

    def discover_highlights(
        self,
        words: List[Dict[str, Any]],
        scenes: List[Dict[str, Any]],
        source_duration: float,
        target_count: int = 3
    ) -> List[HighlightCandidate]:
        """
        Runs sliding sentence-boundary aggregation, multi-factor scoring,
        and temporal intersection-over-union (IoU) non-duplicate suppression.
        """
        if not words or source_duration <= 0:
            return []

        # 1. Group words into natural sentence or clause units
        sentences = self._group_into_sentences(words)
        if not sentences:
            return []

        # 2. Generate candidate temporal spans approximating target duration
        target_dur = self.criteria.target_duration_seconds
        tolerance = self.criteria.tolerance_seconds
        min_dur = max(6.0, target_dur - tolerance)
        max_dur = target_dur + tolerance

        raw_candidates: List[HighlightCandidate] = []
        n = len(sentences)

        for i in range(n):
            current_words: List[Dict[str, Any]] = []
            for j in range(i, n):
                current_words.extend(sentences[j])
                start_sec = current_words[0]["start"]
                end_sec = current_words[-1]["end"]
                dur = end_sec - start_sec

                if dur < min_dur:
                    continue
                if dur > max_dur:
                    break

                # We have a valid duration candidate spanning complete sentence units
                candidate = self._score_candidate(current_words, start_sec, end_sec, scenes)
                if candidate:
                    raw_candidates.append(candidate)

        if not raw_candidates:
            # Fallback: if sentences are longer than max_dur or video is short, evaluate entire word range
            first_start = words[0].get("start", 0.0)
            last_end = words[-1].get("end", min(source_duration, target_dur))
            fallback = self._score_candidate(words, first_start, min(source_duration, last_end), scenes)
            if fallback:
                raw_candidates.append(fallback)

        # 3. Sort candidates by total multi-factor score descending
        raw_candidates.sort(key=lambda c: c.total_score, reverse=True)

        # 4. Enforce temporal non-duplicate suppression (IoU <= max_iou_overlap)
        selected: List[HighlightCandidate] = []
        for cand in raw_candidates:
            is_duplicate = False
            for prev in selected:
                iou = self._calculate_iou(cand.start_seconds, cand.end_seconds, prev.start_seconds, prev.end_seconds)
                if iou > self.criteria.max_iou_overlap:
                    is_duplicate = True
                    break
            if not is_duplicate:
                selected.append(cand)
                if len(selected) >= target_count:
                    break

        return selected

    def _group_into_sentences(self, words: List[Dict[str, Any]]) -> List[List[Dict[str, Any]]]:
        """Groups continuous words into sentences based on punctuation and pauses (>0.8s)."""
        sentences: List[List[Dict[str, Any]]] = []
        current: List[Dict[str, Any]] = []

        for idx, w in enumerate(words):
            current.append(w)
            token = str(w.get("word", "")).strip()
            
            # Sentence terminator
            is_punct = token.endswith((".", "!", "?"))
            
            # Long pause before next word
            is_pause = False
            if idx < len(words) - 1:
                gap = words[idx + 1].get("start", 0.0) - w.get("end", 0.0)
                if gap >= 0.8:
                    is_pause = True

            if is_punct or is_pause or len(current) >= 30:
                sentences.append(current)
                current = []

        if current:
            sentences.append(current)
        return sentences

    def _score_candidate(
        self,
        span_words: List[Dict[str, Any]],
        start_sec: float,
        end_sec: float,
        scenes: List[Dict[str, Any]]
    ) -> Optional[HighlightCandidate]:
        """Computes transparent multi-factor engagement & relevance score."""
        dur = max(0.1, end_sec - start_sec)
        word_count = len(span_words)
        if word_count < 4:
            return None

        text_tokens = [str(w.get("word", "")).strip() for w in span_words]
        full_text = " ".join(text_tokens)

        # Factor A: Speech Density (Ideal pacing for vertical short is 2.2 - 3.8 words/sec)
        wps = word_count / dur
        if 2.2 <= wps <= 3.8:
            density_score = 95.0
        elif 1.6 <= wps < 2.2:
            density_score = 75.0 + (wps - 1.6) * 33.3
        elif 3.8 < wps <= 4.8:
            density_score = 85.0 - (wps - 3.8) * 20.0
        else:
            density_score = max(30.0, 60.0 - abs(wps - 2.8) * 15.0)

        # Factor B: Transcript Relevance & Hook Quality
        lower_first = " ".join([t.lower() for t in text_tokens[:5]])
        matched_hook = None
        for starter in HOOK_STARTERS:
            if starter in lower_first:
                matched_hook = starter
                break

        hook_score = 65.0
        if matched_hook:
            hook_score += 25.0
        if "?" in full_text[:100]: # Early provocative question
            hook_score += 10.0

        # Factor C: Motion Dynamics & Visual Scene Correlation
        intersecting_scenes: List[SceneRef] = []
        motion_scores: List[float] = []

        for sc in scenes:
            s_st = sc.get("start_seconds", 0.0)
            s_en = sc.get("end_seconds", 0.0)
            # Check overlap
            if not (end_sec <= s_st or start_sec >= s_en):
                m_score = float(sc.get("motion_score", 0.5))
                motion_scores.append(m_score)
                intersecting_scenes.append(SceneRef(
                    scene_id=str(sc.get("id", sc.get("scene_id", ""))),
                    start_seconds=s_st,
                    end_seconds=s_en,
                    thumbnail_uri=sc.get("thumbnail_uri") or sc.get("thumbnail_path"),
                    motion_score=m_score,
                    visual_description=sc.get("visual_description", "")
                ))

        avg_motion = sum(motion_scores) / len(motion_scores) if motion_scores else 0.5
        # Scale 0.0-1.0 motion score to 0-100
        visual_motion_score = min(100.0, max(20.0, avg_motion * 100.0))

        # Factor D: Completeness & Clean Sentence Boundaries
        cleanliness = 100.0
        first_word = text_tokens[0].lower().strip(".,!?\"'")
        last_word = text_tokens[-1].lower().strip(".,!?\"'")

        if first_word in DANGLING_OPENERS:
            cleanliness -= 20.0
        if last_word in DANGLING_CLOSERS:
            cleanliness -= 25.0
        if not text_tokens[-1].endswith((".", "!", "?")):
            cleanliness -= 15.0
        cleanliness = max(20.0, cleanliness)

        # Multi-Factor Weighted Combination
        w_dense = self.criteria.speech_density_weight
        w_hook = self.criteria.transcript_relevance_weight
        w_mot = self.criteria.motion_weight
        w_comp = self.criteria.completeness_weight

        total = (
            density_score * w_dense +
            hook_score * w_hook +
            visual_motion_score * w_mot +
            cleanliness * w_comp
        )
        total_score = round(min(99.0, max(15.0, total)), 1)
        relevance = round(min(99.0, (hook_score + density_score) / 2.0), 1)
        engagement = round(min(99.0, (visual_motion_score * 0.4 + hook_score * 0.4 + density_score * 0.2)), 1)

        # Rationale formulation
        rationale_items = [
            f"Speech rate {wps:.1f} w/s (density score: {density_score:.0f})",
            f"Visual motion avg {avg_motion:.2f}"
        ]
        if matched_hook:
            rationale_items.append(f"Strong opening hook detected ('{matched_hook}')")
        if text_tokens[-1].endswith((".", "!", "?")):
            rationale_items.append("Clean sentence termination")
        if intersecting_scenes:
            rationale_items.append(f"Spans {len(intersecting_scenes)} visual scenes")

        explanation = "; ".join(rationale_items) + f". Overall engagement rating: {total_score}/100."

        # Suggested hook headline & ending
        suggested_hook = " ".join(text_tokens[:6])
        suggested_ending = " ".join(text_tokens[-5:])

        return HighlightCandidate(
            start_seconds=round(start_sec, 3),
            end_seconds=round(end_sec, 3),
            duration_seconds=round(dur, 2),
            transcript_excerpt=full_text,
            scene_references=intersecting_scenes,
            relevance_score=relevance,
            engagement_score=engagement,
            total_score=total_score,
            explanation=explanation,
            suggested_hook=suggested_hook,
            suggested_ending=suggested_ending,
            word_count=word_count,
            words_per_second=round(wps, 2),
            average_motion_score=round(avg_motion, 2),
            sentence_cleanliness=round(cleanliness / 100.0, 2)
        )

    def _calculate_iou(self, s1: float, e1: float, s2: float, e2: float) -> float:
        """Temporal Intersection over Union (IoU) calculation."""
        intersection = max(0.0, min(e1, e2) - max(s1, s2))
        union = (e1 - s1) + (e2 - s2) - intersection
        return intersection / union if union > 0 else 0.0


highlight_engine = HighlightEngine()
