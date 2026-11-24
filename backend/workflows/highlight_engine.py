"""
FRAMORA Multi-Factor Intelligent Highlight Discovery Engine (Phase 2J.3).
Analyzes real transcript words, sentence boundaries, audio silences, visual scenes,
motion scores, and speaker information to detect, score, and rank cohesive, high-retention
vertical Shorts candidates with explainable rationale.
"""

import math
import re
from typing import List, Dict, Any, Optional, Tuple
from .schemas import (
    HighlightCriteria, HighlightCandidate, SceneRef, ScoringBreakdown, BRollSuggestion
)


HOOK_STARTERS = [
    "you", "your", "if", "why", "how", "stop", "never", "the secret", 
    "in order to", "once you", "what if", "imagine", "the truth", "nobody",
    "the biggest", "don't", "do not", "most people", "here is", "this is",
    "the reason", "watch this", "think about", "did you know", "look at",
    "listen to", "the problem is", "so here's"
]

QUESTION_PATTERNS = [
    r'\b(why|how|what|when|where|who|is it|can you|did you|have you)\b.*\?'
]

DANGLING_OPENERS = {"and", "but", "so", "because", "or", "also", "then", "which", "with"}
DANGLING_CLOSERS = {"and", "but", "or", "because", "if", "that", "the", "a", "an", "with", "to", "than", "so"}


class HighlightEngine:
    """
    Evaluates video media through acoustic, lexical, structural, and visual lenses
    to discover cohesive, non-overlapping candidate highlights with explainable scoring.
    """

    def __init__(self, criteria: Optional[HighlightCriteria] = None):
        self.criteria = criteria or HighlightCriteria()

    def discover_highlights(
        self,
        words: List[Dict[str, Any]],
        scenes: List[Dict[str, Any]],
        source_duration: float,
        target_count: int = 3,
        source_media_id: Optional[str] = None,
        custom_min_duration: Optional[float] = None,
        custom_max_duration: Optional[float] = None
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

        # 2. Determine duration constraints
        target_dur = self.criteria.target_duration_seconds
        tolerance = self.criteria.tolerance_seconds
        min_dur = custom_min_duration if custom_min_duration is not None else max(8.0, target_dur - tolerance)
        max_dur = custom_max_duration if custom_max_duration is not None else (target_dur + tolerance)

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
                candidate = self._score_candidate(
                    current_words, start_sec, end_sec, scenes, source_media_id=source_media_id
                )
                if candidate:
                    raw_candidates.append(candidate)

        if not raw_candidates:
            # Fallback: evaluate entire word range if short footage or sparse sentences
            first_start = words[0].get("start", 0.0)
            last_end = words[-1].get("end", min(source_duration, target_dur))
            fallback = self._score_candidate(
                words, first_start, min(source_duration, last_end), scenes, source_media_id=source_media_id
            )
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
        """Groups continuous words into sentences based on punctuation and pauses (>0.7s)."""
        sentences: List[List[Dict[str, Any]]] = []
        current: List[Dict[str, Any]] = []

        for idx, w in enumerate(words):
            current.append(w)
            token = str(w.get("word", "")).strip()
            
            # Sentence terminator
            is_punct = token.endswith((".", "!", "?"))
            
            # Significant acoustic pause before next word
            is_pause = False
            if idx < len(words) - 1:
                gap = words[idx + 1].get("start", 0.0) - w.get("end", 0.0)
                if gap >= 0.7:
                    is_pause = True

            if is_punct or is_pause or len(current) >= 28:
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
        scenes: List[Dict[str, Any]],
        source_media_id: Optional[str] = None
    ) -> Optional[HighlightCandidate]:
        """Computes transparent, explainable multi-factor engagement & relevance score."""
        dur = max(0.1, end_sec - start_sec)
        word_count = len(span_words)
        if word_count < 4:
            return None

        text_tokens = [str(w.get("word", "")).strip() for w in span_words]
        full_text = " ".join(text_tokens)

        # -------------------------------------------------------------
        # Factor A: Speech Density & Pacing (Ideal for Short is 2.2 - 3.8 w/s)
        # -------------------------------------------------------------
        wps = word_count / dur
        if 2.2 <= wps <= 3.8:
            density_score = 95.0
        elif 1.6 <= wps < 2.2:
            density_score = 75.0 + (wps - 1.6) * 33.3
        elif 3.8 < wps <= 4.8:
            density_score = 85.0 - (wps - 3.8) * 20.0
        else:
            density_score = max(30.0, 60.0 - abs(wps - 2.8) * 15.0)

        # -------------------------------------------------------------
        # Factor B: Hook Quality & Provocative Opening
        # -------------------------------------------------------------
        lower_first = " ".join([t.lower() for t in text_tokens[:6]])
        matched_hook = None
        for starter in HOOK_STARTERS:
            if starter in lower_first:
                matched_hook = starter
                break

        hook_score = 65.0
        if matched_hook:
            hook_score += 25.0
        if any(re.search(pat, full_text[:120], re.IGNORECASE) for pat in QUESTION_PATTERNS):
            hook_score += 10.0
        hook_score = min(100.0, hook_score)

        # -------------------------------------------------------------
        # Factor C: Long Silence Penalty (Detect internal speech gaps > 1.2s)
        # -------------------------------------------------------------
        internal_silence_sec = 0.0
        silence_penalty = 0.0
        for k in range(len(span_words) - 1):
            gap = span_words[k + 1]["start"] - span_words[k]["end"]
            if gap > 1.2:
                internal_silence_sec += gap
                silence_penalty += min(20.0, gap * 8.0)
        silence_penalty = min(35.0, silence_penalty)

        # -------------------------------------------------------------
        # Factor D: Motion Dynamics & Visual Scene Correlation
        # -------------------------------------------------------------
        intersecting_scenes: List[SceneRef] = []
        motion_scores: List[float] = []

        for sc in scenes:
            s_st = sc.get("start_seconds", 0.0)
            s_en = sc.get("end_seconds", 0.0)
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
        visual_motion_score = min(100.0, max(20.0, avg_motion * 100.0))

        # -------------------------------------------------------------
        # Factor E: Sentence Boundary Cleanliness
        # -------------------------------------------------------------
        cleanliness = 100.0
        first_word = text_tokens[0].lower().strip(".,!?\"'")
        last_word = text_tokens[-1].lower().strip(".,!?\"'")

        if first_word in DANGLING_OPENERS:
            cleanliness -= 20.0
        if last_word in DANGLING_CLOSERS:
            cleanliness -= 25.0
        if not text_tokens[-1].endswith((".", "!", "?")):
            cleanliness -= 15.0
        cleanliness_score = max(20.0, cleanliness)

        # -------------------------------------------------------------
        # Factor F: Topic Relevance & Key Terms
        # -------------------------------------------------------------
        key_term_hits = len(re.findall(r'\b(ai|model|code|future|secret|build|learn|system|data|video|design|create)\b', full_text, re.IGNORECASE))
        topic_relevance_score = min(100.0, 70.0 + key_term_hits * 6.0)

        # -------------------------------------------------------------
        # Factor G: Expressive Delivery / Confidence (heuristic estimation)
        # -------------------------------------------------------------
        avg_word_conf = sum(w.get("confidence", 0.95) for w in span_words) / len(span_words)
        expressive_score = round(min(100.0, avg_word_conf * 100.0), 1)

        # Multi-Factor Weighted Combination
        w_dense = self.criteria.speech_density_weight
        w_hook = self.criteria.transcript_relevance_weight
        w_mot = self.criteria.motion_weight
        w_comp = self.criteria.completeness_weight

        weighted_total = (
            density_score * w_dense +
            hook_score * w_hook +
            visual_motion_score * w_mot +
            cleanliness_score * w_comp
        ) - silence_penalty

        total_score = round(min(99.0, max(15.0, weighted_total)), 1)
        relevance = round(min(99.0, (hook_score + topic_relevance_score) / 2.0), 1)
        engagement = round(min(99.0, (visual_motion_score * 0.4 + hook_score * 0.4 + density_score * 0.2)), 1)

        scoring_breakdown = ScoringBreakdown(
            speech_density_score=round(density_score, 1),
            hook_quality_score=round(hook_score, 1),
            visual_motion_score=round(visual_motion_score, 1),
            sentence_cleanliness_score=round(cleanliness_score, 1),
            topic_relevance_score=round(topic_relevance_score, 1),
            silence_penalty=round(silence_penalty, 1),
            expressive_delivery_score=expressive_score
        )

        # Structured Rationale Formulation
        rationale_items = [
            f"Speech rate {wps:.1f} w/s (density score: {density_score:.0f})",
            f"Visual dynamics score: {visual_motion_score:.0f}"
        ]
        if matched_hook:
            rationale_items.append(f"Strong opening hook detected ('{matched_hook}')")
        if text_tokens[-1].endswith((".", "!", "?")):
            rationale_items.append("Clean sentence termination")
        if internal_silence_sec > 0:
            rationale_items.append(f"Penalty for {internal_silence_sec:.1f}s internal pause")
        if intersecting_scenes:
            rationale_items.append(f"Spans {len(intersecting_scenes)} visual scenes")

        explanation = "; ".join(rationale_items) + f". Overall ranking score: {total_score}/100."

        # Suggested hook headline & ending
        suggested_hook = " ".join(text_tokens[:6])
        suggested_ending = " ".join(text_tokens[-5:])

        # Determine main topic
        main_topic = "Key Concept" if key_term_hits > 1 else "Discussion Highlight"

        # B-Roll Suggestions from non-overlapping secondary scenes
        broll_items: List[BRollSuggestion] = []
        for s in scenes:
            s_st = s.get("start_seconds", 0.0)
            s_en = s.get("end_seconds", 0.0)
            # Find distinct cutaway scene outside this candidate span
            if s_en <= start_sec or s_st >= end_sec:
                desc = s.get("visual_description", "")
                if desc and len(broll_items) < 2:
                    cut_dur = min(4.0, max(2.0, s_en - s_st))
                    broll_items.append(BRollSuggestion(
                        scene_id=str(s.get("id", s.get("scene_id", ""))),
                        target_timeline_start_seconds=round(start_sec + 2.0 + len(broll_items) * 5.0, 2),
                        duration_seconds=cut_dur,
                        source_start_seconds=round(s_st, 2),
                        source_end_seconds=round(s_st + cut_dur, 2),
                        thumbnail_uri=s.get("thumbnail_uri") or s.get("thumbnail_path"),
                        topic_matched=main_topic,
                        visual_description=desc,
                        relevance_explanation=f"Visual cutaway: '{desc[:30]}' complements dialogue.",
                        score=82.0
                    ))

        return HighlightCandidate(
            source_media_id=source_media_id,
            start_seconds=round(start_sec, 3),
            end_seconds=round(end_sec, 3),
            duration_seconds=round(dur, 2),
            start_pts=int(start_sec * 90000),
            end_pts=int(end_sec * 90000),
            timebase_num=1,
            timebase_den=90000,
            transcript_excerpt=full_text,
            main_topic=main_topic,
            speaker_id="SPEAKER_00",
            scene_references=intersecting_scenes,
            relevance_score=relevance,
            engagement_score=engagement,
            total_score=total_score,
            scoring_breakdown=scoring_breakdown,
            explanation=explanation,
            suggested_hook=suggested_hook,
            suggested_ending=suggested_ending,
            word_count=word_count,
            words_per_second=round(wps, 2),
            average_motion_score=round(avg_motion, 2),
            sentence_cleanliness=round(cleanliness_score / 100.0, 2),
            broll_suggestions=broll_items
        )

    def _calculate_iou(self, s1: float, e1: float, s2: float, e2: float) -> float:
        """Temporal Intersection over Union (IoU) calculation."""
        intersection = max(0.0, min(e1, e2) - max(s1, s2))
        union = (e1 - s1) + (e2 - s2) - intersection
        return intersection / union if union > 0 else 0.0


highlight_engine = HighlightEngine()
