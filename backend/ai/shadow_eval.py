"""
FRAMORA AI Shadow-Mode Evaluation Pipeline (v2 Workstream 6).

Non-destructive shadow runner that:
- Accepts real upload/project media data (windows, transcript words, scenes, audio metrics,
  or dialogue + B-roll candidates) alongside existing heuristic scores.
- Runs safe lazy neural inference via score_highlights_safely() / rank_broll_safely().
- Never modifies timelines or overrides heuristic production recommendations.
- Computes comparison deltas (mean abs diff, rank agreement / top-1 match) and logs
  model versions + shadow results to JSONL for offline auditing.
"""

from datetime import datetime, timezone
import json
import time
from pathlib import Path
from typing import Any, Dict, List, Optional

from .hybrid_inference import (
    get_hybrid_models_status,
    rank_broll_safely,
    score_highlights_safely,
)

DEFAULT_SHADOW_LOG = Path(__file__).resolve().parent.parent / "data" / "ai_shadow_eval.jsonl"


def _append_shadow_log(record: Dict[str, Any], log_path: Optional[Path] = None) -> str:
    target = Path(log_path) if log_path else DEFAULT_SHADOW_LOG
    target.parent.mkdir(parents=True, exist_ok=True)
    with target.open("a", encoding="utf-8") as f:
        f.write(json.dumps(record) + "\n")
    return str(target)


def run_highlight_shadow_eval(
    project_id: str,
    windows: List[Dict[str, Any]],
    words: List[Dict[str, Any]],
    scenes: List[Dict[str, Any]],
    source_duration: float,
    heuristic_scores: Optional[List[float]] = None,
    audio_metrics: Optional[Dict[str, Any]] = None,
    log_path: Optional[Path] = None,
) -> Dict[str, Any]:
    """
    Runs HighlightNet in non-destructive shadow mode on real upload/project windows,
    compares predictions against existing heuristic scores, and logs the audit record.
    """
    t0 = time.perf_counter()
    status = get_hybrid_models_status()
    neural_res = score_highlights_safely(
        windows=windows,
        words=words,
        scenes=scenes,
        source_duration=source_duration,
        audio_metrics=audio_metrics,
    )
    inference_ms = round((time.perf_counter() - t0) * 1000.0, 2)

    preds = neural_res.get("predictions", [])
    neural_scores = [p["score"] for p in preds]

    comparison: Dict[str, Any] = {"heuristic_provided": heuristic_scores is not None}
    if heuristic_scores and len(heuristic_scores) == len(neural_scores) and len(neural_scores) > 0:
        diffs = [abs(float(h) - float(n)) for h, n in zip(heuristic_scores, neural_scores)]
        heur_top = max(range(len(heuristic_scores)), key=lambda i: heuristic_scores[i])
        neur_top = max(range(len(neural_scores)), key=lambda i: neural_scores[i])
        comparison.update({
            "mean_abs_delta": round(sum(diffs) / len(diffs), 4),
            "top1_agreement": bool(heur_top == neur_top),
            "heuristic_top_index": heur_top,
            "neural_top_index": neur_top,
        })

    hn_status = status.get("models", {}).get("highlightnet_v1", {})
    record = {
        "timestamp": datetime.now(timezone.utc).isoformat(),
        "task": "highlight_shadow_eval",
        "project_id": project_id,
        "timeline_mutated": False,
        "model_version": (hn_status.get("registry") or {}).get("version", "unknown"),
        "checkpoint_sha256": hn_status.get("checkpoint_sha256"),
        "inference_ms": inference_ms,
        "neural_available": neural_res.get("available", False),
        "fallback": neural_res.get("fallback"),
        "num_windows": len(windows),
        "source_segments": [p.get("source_segment_id") for p in preds],
        "predictions": preds,
        "heuristic_comparison": comparison,
    }
    record["log_path"] = _append_shadow_log(record, log_path=log_path)
    return record


def run_broll_shadow_eval(
    project_id: str,
    dialogue_context: Dict[str, Any],
    broll_candidates: List[Dict[str, Any]],
    heuristic_scores: Optional[List[float]] = None,
    log_path: Optional[Path] = None,
) -> Dict[str, Any]:
    """
    Runs B-Roll Ranker in non-destructive shadow mode, compares top-1 rank against
    heuristic BRollSuggester scores, and logs the audit record.
    """
    status = get_hybrid_models_status()
    neural_res = rank_broll_safely(
        dialogue_context=dialogue_context,
        broll_candidates=broll_candidates,
    )

    ranked = neural_res.get("rankings", [])
    comparison: Dict[str, Any] = {"heuristic_provided": heuristic_scores is not None}
    if heuristic_scores and len(heuristic_scores) == len(broll_candidates) and ranked:
        heur_top = max(range(len(heuristic_scores)), key=lambda i: heuristic_scores[i])
        neur_top = ranked[0]["candidate_index"]
        comparison.update({
            "top1_agreement": bool(heur_top == neur_top),
            "heuristic_top_index": heur_top,
            "neural_top_index": neur_top,
        })

    record = {
        "timestamp": datetime.now(timezone.utc).isoformat(),
        "task": "broll_shadow_eval",
        "project_id": project_id,
        "timeline_mutated": False,
        "model_version": status.get("registry", {}).get("models", {}).get("broll_ranker", {}).get("latest_version", "unknown"),
        "neural_available": neural_res.get("available", False),
        "fallback": neural_res.get("fallback"),
        "num_candidates": len(broll_candidates),
        "rankings": ranked,
        "heuristic_comparison": comparison,
    }
    record["log_path"] = _append_shadow_log(record, log_path=log_path)
    return record
