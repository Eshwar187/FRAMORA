"""
FRAMORA AI v3 Tests: Checkpoint Validation, Hardened B-Roll, and Real Upload Shadow Eval.
"""

import sys
from pathlib import Path
import pytest
import torch

ROOT = Path(__file__).resolve().parent.parent
AI_ROOT = Path(__file__).resolve().parent
for p in (str(ROOT), str(ROOT / "backend"), str(AI_ROOT)):
    if p not in sys.path:
        sys.path.insert(0, p)


def test_checkpoint_metadata_validation_rejects_incompatible_checkpoints():
    from inference.engine import FramoraInferenceEngine, CheckpointIncompatibleError

    with pytest.raises(CheckpointIncompatibleError):
        FramoraInferenceEngine.validate_highlightnet_checkpoint({"bad": "dict"})

    with pytest.raises(CheckpointIncompatibleError):
        FramoraInferenceEngine.validate_highlightnet_checkpoint({
            "model_state_dict": {"conv_stem.0.weight": torch.zeros(32, 16, 3)},
            "config": {
                "architecture": "HighlightNet32dWithMask",
                "input_dim": 16,  # Incompatible with HighlightNet32dWithMask
                "hidden_dim": 32,
                "num_layers": 1,
                "uses_availability_masks": True,
            },
        })

    with pytest.raises(CheckpointIncompatibleError):
        FramoraInferenceEngine.validate_highlightnet_checkpoint({
            "model_state_dict": {"conv_stem.0.weight": torch.zeros(64, 16, 3)},
            "config": {
                "architecture": "HighlightNet32dWithMask",
                "input_dim": 32,
                "hidden_dim": 32,
                "num_layers": 1,
                "uses_availability_masks": True,
            },
        })


def test_highlightnet_v2_registry_and_shadow_eval_on_real_upload(tmp_path):
    from inference.engine import FramoraInferenceEngine
    from backend.ai.shadow_eval import run_highlight_shadow_eval

    engine = FramoraInferenceEngine(ai_root=AI_ROOT)
    status = engine.get_status()["models"]["highlightnet_v1"]
    assert status["ready"] is True
    assert status["registry"]["version"] == "2.0.0"
    assert len(status["checkpoint_sha256"]) == 64

    rec = run_highlight_shadow_eval(
        project_id="v3_shadow_check",
        windows=[{"source_segment_id": "seg_0", "start_sec": 0.0, "end_sec": 10.0}],
        words=[{"word": "demo", "start": 0.5, "end": 1.0}],
        scenes=[{"id": "sc_0", "start_sec": 0.0, "end_sec": 10.0, "motion_score": 0.4}],
        source_duration=10.0,
        heuristic_scores=[0.5],
        log_path=tmp_path / "shadow_v3.jsonl",
    )
    assert rec["model_version"] == "2.0.0"
    assert rec["timeline_mutated"] is False
    assert rec["source_segments"] == ["seg_0"]
    assert rec["inference_ms"] >= 0.0


def test_hardened_broll_benchmark_has_zero_title_token_shortcuts():
    from datasets.broll_semantic_benchmark import build_semantic_broll_splits

    tr, va, te, manifest = build_semantic_broll_splits(include_summe=True, seed=42)
    positives = [r for r in (tr + va + te) if r["label"] == 1.0]
    assert len(positives) > 0
    assert all(r["shared_distinctive_tokens"] == 0 for r in positives)
    assert manifest["metadata"]["label_provenance"] == "weak_visual_cosine"
