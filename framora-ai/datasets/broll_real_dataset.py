"""
Real-Media B-Roll Relevance Dataset Builder (P1 Phase B).

Sources (all licensed for academic / non-commercial research):
1. TVSum (50 YouTube CC-BY 3.0 videos): real titles, 10 semantic categories,
   KTS shot boundaries, and GoogLeNet pool5 motion scores.
2. SumMe (25 ETH Zurich videos): real video names, KTS shot boundaries,
   and GoogLeNet pool5 motion scores.

Zero-leakage design:
- Source videos are split FIRST into train / val / test via split_by_source_video().
- Positive and challenging hard-negative B-roll candidates are constructed strictly
  WITHIN each split so test queries never see any train/val video or shot.
- All features are extracted deterministically using P0's extract_broll_pair_features()
  with zero synthetic label-correlated shifts.
"""

from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple
import h5py
import numpy as np

from .manifest import split_by_source_video, save_manifest
from .real_feature_extractor import extract_broll_pair_features

RAW_DIR = Path(__file__).resolve().parent / "raw"
MANIFESTS_DIR = Path(__file__).resolve().parent / "manifests"

TVSUM_CATEGORY_DESCRIPTIONS = {
    "VT": ["vehicle", "tire", "car", "wheel", "repair"],
    "VU": ["vehicle", "car", "auto", "driving", "mechanic"],
    "GA": ["grooming", "animal", "pet", "dog", "cat", "wash"],
    "MS": ["making", "sandwich", "cooking", "food", "kitchen"],
    "PK": ["parkour", "jump", "freerunning", "urban", "acrobatics"],
    "PR": ["parade", "march", "street", "festival", "crowd"],
    "FM": ["flash", "mob", "dance", "crowd", "performance"],
    "BK": ["bee", "keeping", "beekeeping", "hive", "honey"],
    "BT": ["bike", "bicycle", "tricks", "cycling", "stunt"],
    "DS": ["dog", "show", "agility", "pet", "competition"],
}


def _read_matlab_str(f: h5py.File, ref: Any) -> str:
    arr = f[ref][()].flatten()
    return "".join(chr(int(c)) for c in arr if int(c) > 0).strip()


def _extract_video_catalog(raw_dir: Optional[Path] = None) -> List[Dict[str, Any]]:
    base = Path(raw_dir) if raw_dir else RAW_DIR
    tv_h5 = base / "eccv16_dataset_tvsum_google_pool5.h5"
    tv_mat = base / "tvsum" / "ydata-tvsum50.mat"
    sm_h5 = base / "eccv16_dataset_summe_google_pool5.h5"

    if not (tv_h5.exists() and tv_mat.exists() and sm_h5.exists()):
        raise FileNotFoundError("TVSum/SumMe raw files missing in framora-ai/datasets/raw/.")

    # Load TVSum titles and categories from ydata-tvsum50.mat
    tv_meta: List[Dict[str, Any]] = []
    with h5py.File(tv_mat, "r") as mf:
        tv = mf["tvsum50"]
        for i in range(tv["video"].shape[0]):
            cat = _read_matlab_str(mf, tv["category"][i, 0])
            title = _read_matlab_str(mf, tv["title"][i, 0])
            vid = _read_matlab_str(mf, tv["video"][i, 0])
            tv_meta.append({"yt_id": vid, "category": cat, "title": title})

    videos: List[Dict[str, Any]] = []

    def _collect_shots(grp) -> List[Dict[str, Any]]:
        feats = grp["features"][()]
        norms = np.linalg.norm(feats, axis=1, keepdims=True) + 1e-6
        unit = feats / norms
        deltas = np.zeros(len(unit), dtype=np.float32)
        if len(unit) > 1:
            d = np.linalg.norm(unit[1:] - unit[:-1], axis=1)
            scale = float(np.percentile(d, 95)) + 1e-6
            deltas[1:] = np.clip(d / max(0.5, scale), 0.0, 1.0)

        picks = grp["picks"][()]
        cps = grp["change_points"][()]
        nf_seg = grp["n_frame_per_seg"][()]
        gt = grp["gtscore"][()]

        shots = []
        for s_idx, (sf, ef) in enumerate(cps):
            dur_frames = int(nf_seg[s_idx]) if s_idx < len(nf_seg) else max(1, int(ef - sf))
            dur_sec = round(dur_frames / 30.0, 2)
            mask = (picks >= sf) & (picks <= ef)
            motion = float(np.mean(deltas[mask])) if np.any(mask) else float(np.mean(deltas))
            salience = float(np.mean(gt[mask])) if np.any(mask) else float(np.mean(gt))
            shots.append({
                "shot_idx": s_idx,
                "start_sec": round(float(sf) / 30.0, 2),
                "end_sec": round(float(ef) / 30.0, 2),
                "duration_sec": dur_sec,
                "motion_score": round(min(1.0, max(0.0, motion)), 4),
                "salience": salience,
            })
        return shots

    with h5py.File(tv_h5, "r") as f:
        keys = sorted(f.keys(), key=lambda k: int(k.split("_")[1]))
        for idx, k in enumerate(keys):
            meta = tv_meta[idx] if idx < len(tv_meta) else {"category": "GEN", "title": k}
            cat = meta["category"]
            tags = TVSUM_CATEGORY_DESCRIPTIONS.get(cat, [cat.lower()])
            videos.append({
                "source_video_id": f"tvsum_{k}",
                "dataset": "tvsum",
                "topic_group": f"tvsum_{cat}",
                "title": meta["title"],
                "tags": tags,
                "shots": _collect_shots(f[k]),
            })

    with h5py.File(sm_h5, "r") as f:
        keys = sorted(f.keys(), key=lambda k: int(k.split("_")[1]))
        for k in keys:
            raw_name = f[k]["video_name"][()]
            vname = raw_name.decode("utf-8", "ignore") if isinstance(raw_name, bytes) else str(raw_name)
            clean_title = vname.replace("_", " ").strip()
            tags = [t.lower() for t in clean_title.split() if len(t) > 2]
            videos.append({
                "source_video_id": f"summe_{k}",
                "dataset": "summe",
                "topic_group": f"summe_{clean_title.lower()}",
                "title": clean_title,
                "tags": tags,
                "shots": _collect_shots(f[k]),
            })

    return videos


def _build_split_pairs(split_videos: List[Dict[str, Any]], seed: int = 42) -> List[Dict[str, Any]]:
    """
    Constructs positive + hard-negative ranking pools strictly within one split.
    Each query video gets 2 positive B-roll shots (top-salience same-video or same-topic shots)
    and 8 challenging negatives (different topic, matched closely in duration & motion).
    """
    rng = np.random.default_rng(seed)
    records: List[Dict[str, Any]] = []

    for q_vid in split_videos:
        shots_sorted = sorted(q_vid["shots"], key=lambda s: s["salience"], reverse=True)
        if not shots_sorted:
            continue

        # Positive pool: cross-video same-category shots first (no identical title copy!),
        # falling back to title-disjoint tag/shot representation only if no peer exists in split.
        same_topic_peers = [
            v for v in split_videos
            if v["source_video_id"] != q_vid["source_video_id"] and v["topic_group"] == q_vid["topic_group"]
        ]
        pos_cands = []
        for peer in same_topic_peers[:3]:
            for psh in sorted(peer["shots"], key=lambda s: s["salience"], reverse=True)[:1]:
                pos_cands.append({
                    "id": f"{peer['source_video_id']}_s{psh['shot_idx']}",
                    "source_segment_id": f"{peer['source_video_id']}_s{psh['shot_idx']}",
                    "visual_description": peer["title"],
                    "visual_tags": peer["tags"],
                    "duration_sec": psh["duration_sec"],
                    "motion_score": psh["motion_score"],
                    "start_sec": psh["start_sec"],
                    "end_sec": psh["end_sec"],
                })
        if not pos_cands:
            # SumMe single-video topics: use category/action tags only (never copy query title)
            for sh in shots_sorted[:2]:
                pos_cands.append({
                    "id": f"{q_vid['source_video_id']}_s{sh['shot_idx']}",
                    "source_segment_id": f"{q_vid['source_video_id']}_s{sh['shot_idx']}",
                    "visual_description": " ".join(q_vid["tags"][1:] if len(q_vid["tags"]) > 1 else q_vid["tags"]),
                    "visual_tags": q_vid["tags"][:1],
                    "duration_sec": sh["duration_sec"],
                    "motion_score": sh["motion_score"],
                    "start_sec": sh["start_sec"],
                    "end_sec": sh["end_sec"],
                })

        # Hard-negative pool: shots from DIFFERENT topic_group in the SAME split,
        # sorted by closest duration & motion to query so duration/motion cannot leak labels.
        q_dur = shots_sorted[0]["duration_sec"]
        q_mot = shots_sorted[0]["motion_score"]
        other_shots = []
        for o_vid in split_videos:
            if o_vid["topic_group"] == q_vid["topic_group"]:
                continue
            for sh in o_vid["shots"]:
                dist = abs(sh["duration_sec"] - q_dur) / 10.0 + abs(sh["motion_score"] - q_mot)
                other_shots.append((dist, o_vid, sh))

        other_shots.sort(key=lambda item: item[0])
        hard_pool = other_shots[:24]
        chosen_idx = rng.choice(len(hard_pool), size=min(8, len(hard_pool)), replace=False)
        neg_cands = []
        for ci in chosen_idx:
            _, o_vid, sh = hard_pool[int(ci)]
            neg_cands.append({
                "id": f"{o_vid['source_video_id']}_s{sh['shot_idx']}",
                "source_segment_id": f"{o_vid['source_video_id']}_s{sh['shot_idx']}",
                "visual_description": o_vid["title"],
                "visual_tags": o_vid["tags"],
                "duration_sec": sh["duration_sec"],
                "motion_score": sh["motion_score"],
                "start_sec": sh["start_sec"],
                "end_sec": sh["end_sec"],
            })

        dialogue_ctx = {
            "text": q_vid["title"],
            "keywords": [],
            "duration_sec": q_dur,
            "speech_rate_wps": 2.4 + 0.6 * q_mot,
        }

        all_cands = pos_cands + neg_cands
        labels = [1.0] * len(pos_cands) + [0.0] * len(neg_cands)
        feat_bundle = extract_broll_pair_features(dialogue_ctx, all_cands)

        for idx, (cand, b_vec, lbl) in enumerate(zip(all_cands, feat_bundle["broll_features"], labels)):
            records.append({
                "sample_id": f"{q_vid['source_video_id']}_q{idx:02d}",
                "source_video_id": q_vid["source_video_id"],
                "candidate_id": cand["id"],
                "dialogue_features": feat_bundle["dialogue_features"],
                "broll_features": b_vec,
                "label": lbl,
            })

    return records


def load_real_broll_dataset(
    raw_dir: Optional[Path] = None,
    seed: int = 42,
    save_manifest_file: bool = True,
) -> Tuple[List[Dict[str, Any]], List[Dict[str, Any]], List[Dict[str, Any]], Dict[str, Any]]:
    videos = _extract_video_catalog(raw_dir=raw_dir)
    train_v, val_v, test_v = split_by_source_video(videos, seed=seed)

    train_recs = _build_split_pairs(train_v, seed=seed)
    val_recs = _build_split_pairs(val_v, seed=seed + 1)
    test_recs = _build_split_pairs(test_v, seed=seed + 2)

    extra = {
        "feature_dim": 12,
        "extractor": "extract_broll_pair_features (P0)",
        "hard_negative_strategy": "cross_topic_duration_motion_matched_within_split",
        "class_balance": {
            "train_pos_rate": round(sum(r["label"] for r in train_recs) / max(1, len(train_recs)), 4),
            "val_pos_rate": round(sum(r["label"] for r in val_recs) / max(1, len(val_recs)), 4),
            "test_pos_rate": round(sum(r["label"] for r in test_recs) / max(1, len(test_recs)), 4),
        },
    }

    if save_manifest_file:
        summary = save_manifest(
            MANIFESTS_DIR / "broll_ranker_real_manifest.json",
            dataset_name="TVSum + SumMe Real Metadata & Shot B-Roll Ranking Benchmark",
            licence="TVSum: YouTube CC-BY 3.0; SumMe: ETH Zurich non-commercial research",
            train_recs=train_recs,
            val_recs=val_recs,
            test_recs=test_recs,
            extra_metadata=extra,
        )
    else:
        summary = extra

    return train_recs, val_recs, test_recs, summary
