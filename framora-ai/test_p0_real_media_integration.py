"""
FRAMORA AI — P0 Real-Media Integration & Remediation Tests.

Tests:
1. HighlightNet [batch, 32, 16] and B-Roll [batch, 12] feature tensor shapes.
2. Feature normalization bounds.
3. Missing-feature handling & explicit availability_masks.
4. Real media timestamps (both seconds and PTS-based) and source_segment_id preservation.
5. No synthetic label leakage in B-Roll feature extraction.
6. Checkpoint tie-breaking (ROC-AUC primary, lower val_loss tie-breaker).
7. Duplicate /models/status route removal in FastAPI app.
8. Safe inference fallback when Torch or checkpoints are unavailable.
9. Real-media adapter smoke test without mutating timelines.
"""

import sys
from pathlib import Path
from unittest.mock import patch
from fastapi.testclient import TestClient

REPO_ROOT = Path(__file__).resolve().parent.parent
AI_ROOT = REPO_ROOT / "framora-ai"
if str(AI_ROOT) not in sys.path:
    sys.path.insert(0, str(AI_ROOT))

from datasets.real_feature_extractor import (
    HIGHLIGHTNET_FEATURE_NAMES,
    extract_highlightnet_windows,
    extract_broll_pair_features,
)
from training.checkpoint_utils import is_better_checkpoint


def test_highlightnet_feature_shapes_normalization_and_timestamps():
    windows = [
        {"source_segment_id": "seg_open", "start_sec": 0.0, "end_sec": 16.0},
        {"source_segment_id": "seg_mid", "start_sec": 16.0, "end_sec": 32.0},
    ]
    # Mix of seconds-based and PTS-based words (48kHz)
    words = [
        {"word": "Why", "start": 0.2, "end": 0.5},
        {"word": "benchmarking?", "start_audio_pts": 24000, "end_audio_pts": 48000, "audio_timebase_num": 1, "audio_timebase_den": 48000},
        {"word": "Latency", "start": 17.0, "end": 17.6},
    ]
    scenes = [
        {"id": "sc_1", "start_pts": 0, "end_pts": 1440000, "timebase_num": 1, "timebase_den": 90000, "motion_score": 0.72},
        {"id": "sc_2", "start_sec": 16.0, "end_sec": 32.0, "motion_score": 0.35},
    ]
    audio_metrics = {"rms_db": -18.0, "integrated_lufs": -14.5, "clipping_events": 0}

    out = extract_highlightnet_windows(
        windows=windows,
        words=words,
        scenes=scenes,
        source_duration=60.0,
        audio_metrics=audio_metrics,
    )
    feats = out["features"]
    masks = out["availability_masks"]
    meta = out["metadata"]

    assert len(HIGHLIGHTNET_FEATURE_NAMES) == 16
    assert len(feats) == 2
    assert len(feats[0]) == 32
    assert len(feats[0][0]) == 16
    assert len(masks) == 2 and len(masks[0]) == 32 and len(masks[0][0]) == 16

    for seq in feats:
        for row in seq:
            for val in row:
                assert 0.0 <= val <= 1.0

    assert meta[0] == {"source_segment_id": "seg_open", "start_sec": 0.0, "end_sec": 16.0}
    assert meta[1] == {"source_segment_id": "seg_mid", "start_sec": 16.0, "end_sec": 32.0}
    # Audio RMS and scene masks should be 1.0 when provided
    assert masks[0][0][0] == 1.0
    assert masks[0][0][9] == 1.0
    assert masks[0][0][14] == 1.0


def test_highlightnet_missing_feature_masks():
    """When audio_metrics and scenes are omitted, masks mark 0.0 with neutral defaults."""
    out = extract_highlightnet_windows(
        windows=[{"id": "w1", "start_sec": 0.0, "end_sec": 10.0}],
        words=[{"word": "Hello", "start": 1.0, "end": 1.5}],
        scenes=[],
        source_duration=20.0,
        audio_metrics=None,
    )
    row0 = out["features"][0][0]
    mask0 = out["availability_masks"][0][0]
    # Audio RMS (0), scene motion (9), audio quality (14) marked unavailable
    assert mask0[0] == 0.0 and row0[0] == 0.5
    assert mask0[9] == 0.0 and row0[9] == 0.0
    assert mask0[14] == 0.0 and row0[14] == 0.5
    # Word/temporal features remain available
    assert mask0[3] == 1.0
    assert mask0[12] == 1.0


def test_broll_pair_features_symmetric_and_no_label_leakage():
    dialogue = {"text": "Testing GPU shader rendering pipeline", "duration_sec": 4.0, "speech_rate_wps": 3.0}
    cand_a = {
        "id": "b_a",
        "visual_description": "GPU shader benchmark graph",
        "visual_tags": ["gpu", "shader"],
        "duration_sec": 5.0,
        "motion_score": 0.6,
        "label": 1,  # Must be ignored by extractor
    }
    cand_b = {
        "id": "b_a",
        "visual_description": "GPU shader benchmark graph",
        "visual_tags": ["gpu", "shader"],
        "duration_sec": 5.0,
        "motion_score": 0.6,
        "label": 0,  # Opposite label -> features must be byte-for-byte identical
    }

    out = extract_broll_pair_features(dialogue, [cand_a, cand_b])
    assert len(out["dialogue_features"]) == 12
    assert len(out["broll_features"]) == 2
    assert len(out["broll_features"][0]) == 12
    assert out["broll_features"][0] == out["broll_features"][1]
    assert out["broll_features"][0][10] > 0.0  # lexical overlap


def test_checkpoint_tie_breaking_logic():
    # Higher ROC-AUC wins
    assert is_better_checkpoint(0.92, 0.40, 0.90, 0.10) is True
    assert is_better_checkpoint(0.88, 0.05, 0.90, 0.30) is False
    # Equal ROC-AUC breaks tie using lower val_loss
    assert is_better_checkpoint(1.0, 0.05, 1.0, 0.33) is True
    assert is_better_checkpoint(1.0, 0.40, 1.0, 0.33) is False


def test_duplicate_models_status_route_removed():
    import backend.main
    import ai.routes

    router_matching = [
        r for r in ai.routes.router.routes
        if getattr(r, "path", "") == "/api/v2/projects/{project_id}/ai/models/status"
    ]
    assert len(router_matching) == 1, f"Expected 1 /models/status route in ai.routes.router, found {len(router_matching)}"

    # Also unwrap any _IncludedRouter entries on app.routes (FastAPI >=0.115+)
    all_routes = []
    for r in backend.main.app.routes:
        if hasattr(r, "original_router"):
            all_routes.extend(r.original_router.routes)
        else:
            all_routes.append(r)

    matching = [
        r for r in all_routes
        if getattr(r, "path", "") == "/api/v2/projects/{project_id}/ai/models/status"
    ]
    assert len(matching) == 1, f"Expected 1 /models/status route on app, found {len(matching)}"

    client = TestClient(backend.main.app)
    r = client.get("/api/v2/projects/demo/ai/models/status")
    assert r.status_code == 200
    assert r.json()["available"] is True


def test_workflow_adapter_safe_fallback_and_inference():
    from backend.ai.hybrid_inference import score_highlights_safely, rank_broll_safely

    # 1. Valid real-media inference path
    hl_res = score_highlights_safely(
        windows=[{"source_segment_id": "s1", "start_sec": 0.0, "end_sec": 12.0}],
        words=[{"word": "Why", "start": 0.2, "end": 0.5}],
        scenes=[{"id": "sc1", "start_sec": 0.0, "end_sec": 12.0, "motion_score": 0.5}],
        source_duration=30.0,
    )
    assert hl_res["available"] is True
    assert len(hl_res["predictions"]) == 1
    assert 0.0 <= hl_res["predictions"][0]["score"] <= 1.0

    br_res = rank_broll_safely(
        dialogue_context={"text": "GPU rendering benchmark", "duration_sec": 4.0},
        broll_candidates=[{"id": "b1", "visual_tags": ["gpu"], "duration_sec": 4.0}],
    )
    assert br_res["available"] is True
    assert len(br_res["rankings"]) == 1
    assert 0.0 <= br_res["rankings"][0]["score"] <= 1.0

    # 2. Unavailable Torch / checkpoint fallback
    with patch("importlib.util.find_spec", return_value=None):
        hl_fallback = score_highlights_safely(
            windows=[{"source_segment_id": "s1", "start_sec": 0.0, "end_sec": 12.0}],
            words=[],
            scenes=[],
            source_duration=30.0,
        )
        assert hl_fallback["available"] is False
        assert hl_fallback["fallback"] == "heuristic"
        assert hl_fallback["predictions"] == []

        br_fallback = rank_broll_safely(
            dialogue_context={"text": "test"},
            broll_candidates=[{"id": "b1"}],
        )
        assert br_fallback["available"] is False
        assert br_fallback["fallback"] == "heuristic"
        assert br_fallback["rankings"] == []
