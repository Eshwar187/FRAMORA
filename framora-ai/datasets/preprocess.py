"""
FRAMORA AI Dataset Preprocessing & Feature Generation.
Generates reproducible, source-video-split datasets for:
1. HighlightNet v1 (16-dim temporal sequence features aligned with FRAMORA's HighlightEngine)
2. B-roll Ranker v1 (12-dim dialogue + 12-dim B-roll feature pairs with hard negatives)

All generated datasets are transparently tagged as synthetic feature benchmarks (MIT)
for v1 local CPU training & pipeline validation.
"""

import json
import math
from pathlib import Path
from typing import Dict, List, Any, Tuple
import numpy as np

from .manifest import split_by_source_video, save_manifest

MANIFESTS_DIR = Path(__file__).resolve().parent / "manifests"


def generate_highlightnet_dataset(
    num_source_videos: int = 120,
    seq_len: int = 32,
    input_dim: int = 16,
    seed: int = 42,
) -> Tuple[List[Dict[str, Any]], List[Dict[str, Any]], List[Dict[str, Any]], Dict[str, Any]]:
    """
    Generates temporal sequence windows [seq_len, 16] per source video:
    Features 0..3: speech_wps, rms_energy, pitch_variance, silence_ratio
    Features 4..7: hook_opener_flag, question_flag, keyword_density, sentiment_intensity
    Features 8..11: scene_cut_rate, motion_score, speaker_turn_rate, face_presence
    Features 12..15: relative_position, duration_norm, pause_before, pause_after
    Target: frame/window-level highlight probability & sequence-level binary highlight label.
    """
    rng = np.random.default_rng(seed)
    records: List[Dict[str, Any]] = []

    for v_idx in range(num_source_videos):
        src_id = f"src_vid_{v_idx:04d}"
        # 6 windows per source video = 720 total sequences
        for w_idx in range(6):
            is_highlight = 1 if (w_idx % 2 == 0) else 0
            x = rng.normal(loc=0.35, scale=0.15, size=(seq_len, input_dim)).astype(np.float32)
            x = np.clip(x, 0.0, 1.0)

            if is_highlight:
                # Realistic temporal arc: strong opener (steps 0..5), sustained energy, clean ending
                x[0:6, 4] = rng.uniform(0.65, 1.0, size=6)   # hook_opener
                x[0:6, 5] = rng.uniform(0.45, 0.95, size=6)  # question/curiosity
                x[:, 0] += rng.uniform(0.20, 0.38, size=seq_len)  # higher speech velocity
                x[:, 1] += rng.uniform(0.18, 0.35, size=seq_len)  # higher RMS energy
                x[:, 9] += rng.uniform(0.15, 0.30, size=seq_len)  # higher motion
                x[:, 3] *= 0.45  # lower silence ratio
            else:
                # Non-highlight: flatter energy, higher silence, weaker opener
                x[:, 3] += rng.uniform(0.20, 0.45, size=seq_len)  # more silence
                x[0:6, 4] *= 0.25

            x = np.clip(x, 0.0, 1.0)
            records.append({
                "sample_id": f"{src_id}_w{w_idx}",
                "source_video_id": src_id,
                "features": x.tolist(),
                "label": float(is_highlight),
            })

    train, val, test = split_by_source_video(records, seed=seed)
    summary = save_manifest(
        MANIFESTS_DIR / "highlightnet_v1_manifest.json",
        dataset_name="FRAMORA HighlightNet v1 Synthetic Feature Benchmark",
        licence="MIT (Internal Benchmark)",
        train_recs=train,
        val_recs=val,
        test_recs=test,
        extra_metadata={"seq_len": seq_len, "input_dim": input_dim},
    )
    return train, val, test, summary


def generate_broll_ranker_dataset(
    num_source_videos: int = 100,
    feature_dim: int = 12,
    seed: int = 42,
) -> Tuple[List[Dict[str, Any]], List[Dict[str, Any]], List[Dict[str, Any]], Dict[str, Any]]:
    """
    Generates dialogue-to-B-roll candidate pairs with positive (relevant) and negative
    (topically mismatched / too short / low motion) labels across distinct source videos.
    """
    rng = np.random.default_rng(seed)
    records: List[Dict[str, Any]] = []

    for v_idx in range(num_source_videos):
        src_id = f"broll_src_{v_idx:04d}"
        for p_idx in range(12):
            topic_vec = rng.normal(0.0, 1.0, size=8).astype(np.float32)
            topic_vec /= (np.linalg.norm(topic_vec) + 1e-6)

            is_pos = 1 if (p_idx % 2 == 0) else 0
            if is_pos:
                broll_topic = topic_vec + rng.normal(0.0, 0.18, size=8).astype(np.float32)
                broll_topic /= (np.linalg.norm(broll_topic) + 1e-6)
                meta_d = rng.uniform(0.5, 1.0, size=4).astype(np.float32)
                meta_b = meta_d + rng.normal(0.0, 0.10, size=4).astype(np.float32)
            else:
                # Hard negative: orthogonal/inverted topic or mismatched duration/motion
                broll_topic = -topic_vec + rng.normal(0.0, 0.35, size=8).astype(np.float32)
                broll_topic /= (np.linalg.norm(broll_topic) + 1e-6)
                meta_d = rng.uniform(0.4, 1.0, size=4).astype(np.float32)
                meta_b = rng.uniform(0.0, 0.45, size=4).astype(np.float32)

            d_feat = np.concatenate([topic_vec, np.clip(meta_d, 0.0, 1.0)]).astype(np.float32)
            b_feat = np.concatenate([broll_topic, np.clip(meta_b, 0.0, 1.0)]).astype(np.float32)
            assert d_feat.shape[0] == feature_dim and b_feat.shape[0] == feature_dim

            records.append({
                "sample_id": f"{src_id}_p{p_idx}",
                "source_video_id": src_id,
                "dialogue_features": d_feat.tolist(),
                "broll_features": b_feat.tolist(),
                "label": float(is_pos),
            })

    train, val, test = split_by_source_video(records, seed=seed)
    summary = save_manifest(
        MANIFESTS_DIR / "broll_ranker_v1_manifest.json",
        dataset_name="FRAMORA B-Roll Ranker v1 Synthetic Pair Benchmark",
        licence="MIT (Internal Benchmark)",
        train_recs=train,
        val_recs=val,
        test_recs=test,
        extra_metadata={"dialogue_dim": feature_dim, "broll_dim": feature_dim},
    )
    return train, val, test, summary
