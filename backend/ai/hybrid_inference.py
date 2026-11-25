"""
Lightweight FastAPI & Workflow Adapter for FRAMORA AI Hybrid Models.
- Lazily loads framora-ai/inference/engine.py only when invoked.
- Never imports PyTorch during FastAPI startup.
- Detects missing PyTorch or missing checkpoints cleanly.
- Preserves existing heuristic workflows and never mutates timelines.
"""

import math
import sys
from pathlib import Path
from typing import Dict, Any, List, Optional

REPO_ROOT = Path(__file__).resolve().parent.parent.parent
FRAMORA_AI_DIR = REPO_ROOT / "framora-ai"


def get_hybrid_engine():
    if not FRAMORA_AI_DIR.exists():
        return None
    if str(FRAMORA_AI_DIR) not in sys.path:
        sys.path.insert(0, str(FRAMORA_AI_DIR))
    from inference.engine import FramoraInferenceEngine
    return FramoraInferenceEngine(ai_root=FRAMORA_AI_DIR)


def get_hybrid_models_status() -> Dict[str, Any]:
    engine = get_hybrid_engine()
    if engine is None:
        return {"available": False, "reason": "framora-ai workspace not present", "models": {}}
    return {"available": True, **engine.get_status()}


def score_highlights_safely(
    windows: List[Dict[str, Any]],
    words: List[Dict[str, Any]],
    scenes: List[Dict[str, Any]],
    source_duration: float,
    audio_metrics: Optional[Dict[str, Any]] = None,
) -> Dict[str, Any]:
    """
    Safely runs HighlightNet inference on real FRAMORA windows without mutating timelines.
    Falls back cleanly with available=False if PyTorch/checkpoint is absent or outputs are invalid.
    """
    if not windows:
        return {"available": False, "fallback": "heuristic", "predictions": []}

    engine = get_hybrid_engine()
    if engine is None:
        return {"available": False, "fallback": "heuristic", "reason": "framora-ai unavailable", "predictions": []}

    status = engine.get_status()
    if not status["models"]["highlightnet_v1"]["ready"]:
        return {
            "available": False,
            "fallback": "heuristic",
            "reason": "HighlightNet checkpoint or PyTorch unavailable",
            "predictions": [],
        }

    try:
        from datasets.real_feature_extractor import extract_highlightnet_windows
        extracted = extract_highlightnet_windows(
            windows=windows,
            words=words,
            scenes=scenes,
            source_duration=source_duration,
            audio_metrics=audio_metrics,
        )
        raw_preds = engine.predict_highlight_scores(
            extracted["features"],
            availability_masks=extracted["availability_masks"],
        )
        results = []
        for meta, pred in zip(extracted["metadata"], raw_preds):
            score = float(pred.get("score", 0.0))
            if math.isnan(score) or math.isinf(score) or not (0.0 <= score <= 1.0):
                return {
                    "available": False,
                    "fallback": "heuristic",
                    "reason": "Invalid model output detected",
                    "predictions": [],
                }
            results.append({**meta, "score": score, "attention_weights": pred.get("attention_weights", [])})
        return {"available": True, "fallback": None, "predictions": results}
    except Exception as exc:
        return {"available": False, "fallback": "heuristic", "reason": str(exc), "predictions": []}


def rank_broll_safely(
    dialogue_context: Dict[str, Any],
    broll_candidates: List[Dict[str, Any]],
) -> Dict[str, Any]:
    """
    Safely runs B-Roll Ranker inference on real FRAMORA dialogue/B-roll metadata.
    Falls back cleanly with available=False if PyTorch/checkpoint is absent or outputs are invalid.
    """
    if not broll_candidates:
        return {"available": False, "fallback": "heuristic", "rankings": []}

    engine = get_hybrid_engine()
    if engine is None:
        return {"available": False, "fallback": "heuristic", "reason": "framora-ai unavailable", "rankings": []}

    status = engine.get_status()
    if not status["models"]["broll_ranker_v1"]["ready"]:
        return {
            "available": False,
            "fallback": "heuristic",
            "reason": "B-Roll Ranker checkpoint or PyTorch unavailable",
            "rankings": [],
        }

    try:
        from datasets.real_feature_extractor import extract_broll_pair_features
        extracted = extract_broll_pair_features(dialogue_context, broll_candidates)
        ranked = engine.rank_broll_candidates(
            dialogue_features=extracted["dialogue_features"],
            broll_candidates=extracted["broll_features"],
        )
        enriched = []
        for item in ranked:
            score = float(item.get("score", 0.0))
            if math.isnan(score) or math.isinf(score) or not (0.0 <= score <= 1.0):
                return {
                    "available": False,
                    "fallback": "heuristic",
                    "reason": "Invalid model output detected",
                    "rankings": [],
                }
            meta = extracted["metadata"][item["candidate_index"]]
            enriched.append({**meta, "score": score})
        return {"available": True, "fallback": None, "rankings": enriched}
    except Exception as exc:
        return {"available": False, "fallback": "heuristic", "reason": str(exc), "rankings": []}
