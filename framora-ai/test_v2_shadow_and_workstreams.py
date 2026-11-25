"""
FRAMORA AI v2 Tests: Shadow-Mode Integration, Licensing Splits, and Ablation Verification.
"""

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
AI_ROOT = Path(__file__).resolve().parent
for p in (str(ROOT), str(ROOT / "backend"), str(AI_ROOT)):
    if p not in sys.path:
        sys.path.insert(0, p)


def test_shadow_mode_highlight_and_broll_non_destructive(tmp_path):
    from backend.ai.shadow_eval import run_highlight_shadow_eval, run_broll_shadow_eval

    log_file = tmp_path / "shadow.jsonl"
    hl_rec = run_highlight_shadow_eval(
        project_id="proj_real_upload_1",
        windows=[
            {"source_segment_id": "seg_0", "start_sec": 0.0, "end_sec": 10.0},
            {"source_segment_id": "seg_1", "start_sec": 10.0, "end_sec": 20.0},
        ],
        words=[
            {"word": "Amazing", "start": 0.5, "end": 1.0},
            {"word": "camera", "start": 1.2, "end": 1.8},
        ],
        scenes=[
            {"id": "sc_0", "start_sec": 0.0, "end_sec": 10.0, "motion_score": 0.7},
            {"id": "sc_1", "start_sec": 10.0, "end_sec": 20.0, "motion_score": 0.2},
        ],
        source_duration=20.0,
        heuristic_scores=[0.8, 0.3],
        log_path=log_file,
    )
    assert hl_rec["timeline_mutated"] is False
    assert hl_rec["neural_available"] is True
    assert hl_rec["num_windows"] == 2
    assert "mean_abs_delta" in hl_rec["heuristic_comparison"]

    br_rec = run_broll_shadow_eval(
        project_id="proj_real_upload_1",
        dialogue_context={"text": "Changing off-road vehicle tires", "duration_sec": 4.0},
        broll_candidates=[
            {"id": "b0", "visual_description": "Off road tire repair", "duration_sec": 4.0, "motion_score": 0.5},
            {"id": "b1", "visual_description": "Dog agility show", "duration_sec": 4.0, "motion_score": 0.5},
        ],
        heuristic_scores=[0.9, 0.1],
        log_path=log_file,
    )
    assert br_rec["timeline_mutated"] is False
    assert br_rec["neural_available"] is True
    assert br_rec["heuristic_comparison"]["top1_agreement"] is True

    lines = [json.loads(line) for line in log_file.read_text(encoding="utf-8").splitlines()]
    assert len(lines) == 2
    assert lines[0]["task"] == "highlight_shadow_eval"
    assert lines[1]["task"] == "broll_shadow_eval"


def test_licensing_manifests_restrict_summe_from_ccby_subset():
    from datasets.broll_semantic_benchmark import build_semantic_broll_splits

    tr_c, va_c, te_c, man_c = build_semantic_broll_splits(include_summe=False, seed=42)
    all_recs = tr_c + va_c + te_c
    assert all(r["source_video_id"].startswith("tvsum_") for r in all_recs)
    assert "SumMe excluded" in man_c["licence"]
    assert man_c["source_video_leakage_verified"] is True
