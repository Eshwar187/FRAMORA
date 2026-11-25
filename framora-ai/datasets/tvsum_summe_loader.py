"""
TVSum & SumMe Real-Media Dataset Loader and Feature Mapper for HighlightNet (P1 Phase A).

Datasets:
- TVSum (Song et al., CVPR 2015): 50 videos, 20 human annotators/video.
  Source videos: YouTube Creative Commons CC-BY 3.0; annotations: academic research.
- SumMe (Gygli et al., ECCV 2014): 25 videos, 15-18 human annotators/video.
  Source: ETH Zurich non-commercial research / educational use.

Feature Mapping to FRAMORA HighlightNet [seq_len=32, input_dim=16]:
Because the standard ECCV16 HDF5 packages provide GoogLeNet pool5 visual embeddings
(1024-d), KTS shot change_points, frame picks, and human ground-truth importance/summary
labels without raw audio waveforms or transcripts:
  - Dims 0..7 (audio/transcript): Unavailable -> neutral 0.0, availability_mask = 0.0
  - Dim 8  (scene_change_score): Observed -> KTS shot boundary density in step [0, 1]
  - Dim 9  (motion_intensity): Observed -> normalized L2 visual embedding delta [0, 1]
  - Dim 10 (shot_duration): Observed -> KTS shot duration / 450 frames, clamped [0, 1]
  - Dim 11 (visual_change): Observed -> cosine novelty vs window mean embedding [0, 1]
  - Dim 12 (segment_position): Observed -> relative step index in window [0, 1]
  - Dim 13 (opening_closing_indicator): Observed -> 1.0 in first/last 4 steps, else 0.0
  - Dim 14 (audio_quality): Unavailable -> neutral 0.5, availability_mask = 0.0
  - Dim 15 (temporal_context): Observed -> normalized frame pick / n_frames in [0, 1]
"""

from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple
import h5py
import numpy as np

from .manifest import split_by_source_video, save_manifest
from .real_feature_extractor import HIGHLIGHTNET_FEATURE_NAMES

RAW_DIR = Path(__file__).resolve().parent / "raw"
MANIFESTS_DIR = Path(__file__).resolve().parent / "manifests"


def _clamp01(x: float) -> float:
    return float(max(0.0, min(1.0, x)))


def _map_video_to_windows(
    source_video_id: str,
    dataset_tag: str,
    features_1024: np.ndarray,
    gtscore: np.ndarray,
    gtsummary: np.ndarray,
    change_points: np.ndarray,
    n_frame_per_seg: np.ndarray,
    n_frames: int,
    picks: np.ndarray,
    seq_len: int = 32,
    stride: int = 16,
) -> List[Dict[str, Any]]:
    """
    Slices a single video's subsampled timeline into [seq_len, 16] windows
    without crossing video boundaries, preserving source_video_id and frame timestamps.
    """
    n_steps = int(features_1024.shape[0])
    if n_steps < 8:
        return []

    # Precompute frame-to-shot duration lookup
    shot_dur_by_frame = np.full(max(1, n_frames), 150.0, dtype=np.float32)
    boundary_frames = set()
    for seg_idx, (s_f, e_f) in enumerate(change_points):
        s_i = max(0, int(s_f))
        e_i = min(n_frames, int(e_f) + 1)
        dur_f = float(n_frame_per_seg[seg_idx]) if seg_idx < len(n_frame_per_seg) else float(max(1, e_i - s_i))
        shot_dur_by_frame[s_i:e_i] = dur_f
        boundary_frames.add(s_i)

    # Precompute step-level visual L2 deltas
    norms = np.linalg.norm(features_1024, axis=1, keepdims=True) + 1e-6
    unit_feats = features_1024 / norms
    l2_deltas = np.zeros(n_steps, dtype=np.float32)
    if n_steps > 1:
        diffs = np.linalg.norm(unit_feats[1:] - unit_feats[:-1], axis=1)
        # Normalize by robust 95th percentile within video (typical cosine/unit L2 diff in [0, 1.4])
        scale = float(np.percentile(diffs, 95)) + 1e-6
        l2_deltas[1:] = np.clip(diffs / max(0.5, scale), 0.0, 1.0)

    # Generate window start indices
    if n_steps <= seq_len:
        starts = [0]
    else:
        starts = list(range(0, n_steps - seq_len + 1, stride))
        if starts[-1] != n_steps - seq_len:
            starts.append(n_steps - seq_len)

    # Video-level threshold on gtscore for binary highlight label (top 30% of video or gtsummary overlap)
    gt_thresh = float(np.percentile(gtscore, 70)) if len(gtscore) > 0 else 0.5

    records: List[Dict[str, Any]] = []
    for w_idx, st in enumerate(starts):
        en = min(n_steps, st + seq_len)
        idx = np.linspace(st, en - 1, num=seq_len).round().astype(int)

        win_unit = unit_feats[idx]
        win_mean = win_unit.mean(axis=0)
        win_mean = win_mean / (np.linalg.norm(win_mean) + 1e-6)
        novelty = np.clip(1.0 - (win_unit @ win_mean), 0.0, 1.0)

        x = np.zeros((seq_len, 16), dtype=np.float32)
        mask = np.zeros((seq_len, 16), dtype=np.float32)
        # Audio/transcript unavailable -> mask=0.0; neutral 0.5 for audio_quality (dim 14)
        x[:, 14] = 0.5

        for step_i, raw_t in enumerate(idx):
            frame_idx = int(picks[raw_t]) if raw_t < len(picks) else int(raw_t * 15)
            prev_frame = int(picks[max(0, raw_t - 1)]) if raw_t > 0 and (raw_t - 1) < len(picks) else max(0, frame_idx - 15)

            # Dim 8: KTS scene boundary fell between prev_frame and frame_idx
            has_cut = any(prev_frame < bf <= frame_idx for bf in boundary_frames)
            x[step_i, 8] = 1.0 if has_cut else 0.0
            # Dim 9: motion / visual transition intensity
            x[step_i, 9] = float(l2_deltas[raw_t])
            # Dim 10: normalized shot duration
            sf = min(max(0, frame_idx), len(shot_dur_by_frame) - 1)
            x[step_i, 10] = _clamp01(float(shot_dur_by_frame[sf]) / 450.0)
            # Dim 11: visual novelty vs window mean
            x[step_i, 11] = float(novelty[step_i])
            # Dim 12: relative position inside window
            x[step_i, 12] = _clamp01(step_i / max(1, seq_len - 1))
            # Dim 13: opening/closing indicator
            x[step_i, 13] = 1.0 if (step_i < 4 or step_i >= seq_len - 4) else 0.0
            # Dim 15: global temporal context in video
            x[step_i, 15] = _clamp01(frame_idx / max(1, n_frames - 1))

            mask[step_i, [8, 9, 10, 11, 12, 13, 15]] = 1.0

        win_summary_ratio = float(np.mean(gtsummary[st:en]))
        win_gtscore_mean = float(np.mean(gtscore[st:en]))
        # Highlight if >= 25% of window steps are in human gtsummary OR mean gtscore >= video 70th pct
        is_highlight = 1.0 if (win_summary_ratio >= 0.25 or win_gtscore_mean >= gt_thresh) else 0.0

        start_frame = int(picks[st]) if st < len(picks) else st * 15
        end_frame = int(picks[en - 1]) if (en - 1) < len(picks) else (en - 1) * 15

        records.append({
            "sample_id": f"{source_video_id}_w{w_idx:03d}",
            "source_video_id": source_video_id,
            "dataset": dataset_tag,
            "start_frame": start_frame,
            "end_frame": end_frame,
            "n_frames": int(n_frames),
            "features": x.tolist(),
            "availability_masks": mask.tolist(),
            "label": is_highlight,
            "gtscore_mean": round(win_gtscore_mean, 6),
            "gtsummary_ratio": round(win_summary_ratio, 6),
        })

    return records


def load_tvsum_summe_dataset(
    raw_dir: Optional[Path] = None,
    seq_len: int = 32,
    stride: int = 16,
    seed: int = 42,
    save_manifest_file: bool = True,
) -> Tuple[List[Dict[str, Any]], List[Dict[str, Any]], List[Dict[str, Any]], Dict[str, Any]]:
    """
    Loads TVSum (50 videos) and SumMe (25 videos) from HDF5 files, maps them to
    FRAMORA's [seq_len, 16] schema, and performs a zero-leakage source-video split.
    """
    base = Path(raw_dir) if raw_dir else RAW_DIR
    sources = [
        ("tvsum", base / "eccv16_dataset_tvsum_google_pool5.h5"),
        ("summe", base / "eccv16_dataset_summe_google_pool5.h5"),
    ]

    all_records: List[Dict[str, Any]] = []
    per_dataset_counts: Dict[str, Dict[str, int]] = {}

    for tag, h5_path in sources:
        if not h5_path.exists():
            raise FileNotFoundError(
                f"Missing {h5_path}. Download TVSum/SumMe ECCV16 H5 files into {base}."
            )
        ds_videos = 0
        ds_windows = 0
        with h5py.File(h5_path, "r") as f:
            keys = sorted(f.keys(), key=lambda k: int(k.split("_")[1]) if "_" in k else 0)
            for k in keys:
                grp = f[k]
                ds_videos += 1
                src_id = f"{tag}_{k}"
                recs = _map_video_to_windows(
                    source_video_id=src_id,
                    dataset_tag=tag,
                    features_1024=grp["features"][()],
                    gtscore=grp["gtscore"][()],
                    gtsummary=grp["gtsummary"][()],
                    change_points=grp["change_points"][()],
                    n_frame_per_seg=grp["n_frame_per_seg"][()],
                    n_frames=int(grp["n_frames"][()]),
                    picks=grp["picks"][()],
                    seq_len=seq_len,
                    stride=stride,
                )
                ds_windows += len(recs)
                all_records.extend(recs)
        per_dataset_counts[tag] = {"source_videos": ds_videos, "windows": ds_windows}

    train, val, test = split_by_source_video(all_records, seed=seed)

    extra = {
        "seq_len": seq_len,
        "input_dim": 16,
        "stride": stride,
        "observed_feature_indices": [8, 9, 10, 11, 12, 13, 15],
        "unavailable_feature_indices": [0, 1, 2, 3, 4, 5, 6, 7, 14],
        "feature_names": HIGHLIGHTNET_FEATURE_NAMES,
        "per_dataset_counts": per_dataset_counts,
        "class_balance": {
            "train_pos_rate": round(sum(r["label"] for r in train) / max(1, len(train)), 4),
            "val_pos_rate": round(sum(r["label"] for r in val) / max(1, len(val)), 4),
            "test_pos_rate": round(sum(r["label"] for r in test) / max(1, len(test)), 4),
        },
    }

    if save_manifest_file:
        summary = save_manifest(
            MANIFESTS_DIR / "highlightnet_real_manifest.json",
            dataset_name="TVSum (50 videos) + SumMe (25 videos) Real-Media Benchmark",
            licence="TVSum: YouTube CC-BY 3.0 / academic annotations; SumMe: ETH Zurich non-commercial research",
            train_recs=train,
            val_recs=val,
            test_recs=test,
            extra_metadata=extra,
        )
    else:
        summary = extra

    return train, val, test, summary
