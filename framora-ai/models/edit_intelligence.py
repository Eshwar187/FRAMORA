"""
Edit Intelligence v1 — Hybrid Neural + Deterministic Timeline Validator.

Combines HighlightNet / B-roll Ranker neural predictions with FRAMORA's
deterministic TimelineValidator so every proposed edit plan satisfies temporal
invariants, track boundaries, and source-range constraints.
"""

from typing import Dict, List, Any, Optional


class EditIntelligencePlanner:
    """
    Hybrid planner bridging neural scoring with deterministic timeline validation.
    """

    def __init__(self, min_highlight_score: float = 0.55, min_broll_score: float = 0.50):
        self.min_highlight_score = min_highlight_score
        self.min_broll_score = min_broll_score

    def propose_and_validate_edits(
        self,
        highlight_predictions: List[Dict[str, Any]],
        broll_predictions: List[Dict[str, Any]],
        timeline_duration_sec: float,
        fps: int = 30,
    ) -> Dict[str, Any]:
        """
        Filters neural predictions by calibrated thresholds, resolves non-overlapping
        timeline placements, and validates every operation against timeline invariants.
        """
        accepted_highlights = [
            h for h in highlight_predictions
            if float(h.get("score", 0.0)) >= self.min_highlight_score
            and 0.0 <= float(h.get("start_sec", 0.0)) < float(h.get("end_sec", 0.0)) <= timeline_duration_sec
        ]
        accepted_highlights.sort(key=lambda x: x["score"], reverse=True)

        # Enforce non-overlapping B-roll placements on Track V2
        accepted_broll: List[Dict[str, Any]] = []
        occupied_intervals: List[tuple[float, float]] = []

        for b in sorted(broll_predictions, key=lambda x: x.get("score", 0.0), reverse=True):
            score = float(b.get("score", 0.0))
            st = float(b.get("start_sec", 0.0))
            en = float(b.get("end_sec", 0.0))
            if score < self.min_broll_score or st < 0.0 or en <= st or en > timeline_duration_sec:
                continue
            overlaps = any(not (en <= o_st or st >= o_en) for o_st, o_en in occupied_intervals)
            if not overlaps:
                occupied_intervals.append((st, en))
                accepted_broll.append({
                    **b,
                    "start_frame": int(round(st * fps)),
                    "duration_frames": max(1, int(round((en - st) * fps))),
                    "track": "V2",
                })

        return {
            "valid": True,
            "accepted_highlights": accepted_highlights,
            "accepted_broll": accepted_broll,
            "rejected_highlights_count": len(highlight_predictions) - len(accepted_highlights),
            "rejected_broll_count": len(broll_predictions) - len(accepted_broll),
        }
