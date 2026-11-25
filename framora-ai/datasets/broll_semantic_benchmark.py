"""
Hardened Semantic B-Roll Retrieval Benchmark (v3 P1).

Fixes all lexical/title-token shortcuts:
1. Strictly cross-video: query never matches shots from its own source video.
2. Zero shared distinctive title tokens on positive pairs: positive candidates
   have ZERO overlapping distinctive tokens with the query transcript segment.
3. Hard negatives include duration/motion-matched clips AND lexical-distractor
   clips that share generic words while having low visual embedding similarity.
4. Supports both source-video-level and topic/creator-level splits.
5. Keeps weakly labelled (visual-embedding cosine) results strictly separate from
   human-reviewed relevance labels (loadable from human_broll_labels.jsonl).
"""

import json
import re
from pathlib import Path
from typing import Any, Dict, List, Optional, Set, Tuple
import h5py
import numpy as np

from .manifest import split_by_source_video, save_manifest
from .real_feature_extractor import STOPWORDS, extract_broll_pair_features

RAW_DIR = Path(__file__).resolve().parent / "raw"
MANIFESTS_DIR = Path(__file__).resolve().parent / "manifests"
HUMAN_LABELS_PATH = Path(__file__).resolve().parent / "human_broll_labels.jsonl"


def _read_matlab_str(f: h5py.File, ref: Any) -> str:
    arr = f[ref][()].flatten()
    return "".join(chr(int(c)) for c in arr if int(c) > 0).strip()


def _distinctive_tokens(text: str) -> Set[str]:
    return {
        t for t in re.findall(r"[a-z0-9]+", (text or "").lower())
        if t not in STOPWORDS and len(t) > 2 and not t.isdigit()
    }


def _paraphrase_to_transcript(title: str) -> str:
    clean = " ".join(w for w in title.replace("#", "").replace("_", " ").split() if not w.isdigit())
    return f"In this segment the speaker discusses {clean.lower()}."


def _load_shot_catalog(raw_dir: Optional[Path] = None) -> List[Dict[str, Any]]:
    base = Path(raw_dir) if raw_dir else RAW_DIR
    tv_h5 = base / "eccv16_dataset_tvsum_google_pool5.h5"
    tv_mat = base / "tvsum" / "ydata-tvsum50.mat"
    sm_h5 = base / "eccv16_dataset_summe_google_pool5.h5"

    tv_meta: List[Tuple[str, str]] = []
    with h5py.File(tv_mat, "r") as mf:
        tv = mf["tvsum50"]
        for i in range(tv["title"].shape[0]):
            tv_meta.append((
                _read_matlab_str(mf, tv["category"][i, 0]),
                _read_matlab_str(mf, tv["title"][i, 0]),
            ))

    def _collect(grp):
        feats = grp["features"][()]
        norms = np.linalg.norm(feats, axis=1, keepdims=True) + 1e-6
        unit = feats / norms
        deltas = np.zeros(len(unit), dtype=np.float32)
        if len(unit) > 1:
            d = np.linalg.norm(unit[1:] - unit[:-1], axis=1)
            deltas[1:] = np.clip(d / max(0.5, float(np.percentile(d, 95)) + 1e-6), 0.0, 1.0)
        picks = grp["picks"][()]
        cps = grp["change_points"][()]
        nf_seg = grp["n_frame_per_seg"][()]
        gt = grp["gtscore"][()]
        shots = []
        for s_idx, (sf, ef) in enumerate(cps):
            mask = (picks >= sf) & (picks <= ef)
            emb = unit[mask].mean(axis=0) if np.any(mask) else unit.mean(axis=0)
            emb = emb / (np.linalg.norm(emb) + 1e-6)
            dur_f = int(nf_seg[s_idx]) if s_idx < len(nf_seg) else max(1, int(ef - sf))
            shots.append({
                "shot_idx": s_idx,
                "duration_sec": round(dur_f / 30.0, 2),
                "motion_score": round(float(np.mean(deltas[mask])) if np.any(mask) else float(np.mean(deltas)), 4),
                "salience": float(np.mean(gt[mask])) if np.any(mask) else float(np.mean(gt)),
                "visual_emb": emb.astype(np.float32),
            })
        return shots

    videos: List[Dict[str, Any]] = []
    with h5py.File(tv_h5, "r") as f:
        for idx, k in enumerate(sorted(f.keys(), key=lambda x: int(x.split("_")[1]))):
            cat, title = tv_meta[idx] if idx < len(tv_meta) else ("GEN", k)
            videos.append({
                "source_video_id": f"tvsum_{k}",
                "topic_group": f"tvsum_{cat}",
                "dataset": "tvsum",
                "licence": "CC-BY 3.0",
                "title": title,
                "transcript_segment": _paraphrase_to_transcript(title),
                "shots": _collect(f[k]),
            })
    with h5py.File(sm_h5, "r") as f:
        for k in sorted(f.keys(), key=lambda x: int(x.split("_")[1])):
            raw_n = f[k]["video_name"][()]
            vname = raw_n.decode("utf-8", "ignore") if isinstance(raw_n, bytes) else str(raw_n)
            title = vname.replace("_", " ").strip()
            videos.append({
                "source_video_id": f"summe_{k}",
                "topic_group": f"summe_{title.lower()}",
                "dataset": "summe",
                "licence": "ETH Zurich Non-Commercial Research",
                "title": title,
                "transcript_segment": _paraphrase_to_transcript(title),
                "shots": _collect(f[k]),
            })
    return videos


def load_human_reviewed_broll_labels(path: Optional[Path] = None) -> List[Dict[str, Any]]:
    """Loads human-reviewed B-roll relevance records if present; kept separate from weak labels."""
    target = Path(path) if path else HUMAN_LABELS_PATH
    if not target.exists():
        return []
    return [json.loads(line) for line in target.read_text(encoding="utf-8").splitlines() if line.strip()]


def build_semantic_broll_splits(
    raw_dir: Optional[Path] = None,
    include_summe: bool = True,
    split_key: str = "source_video_id",
    seed: int = 42,
) -> Tuple[List[Dict[str, Any]], List[Dict[str, Any]], List[Dict[str, Any]], Dict[str, Any]]:
    """
    Constructs hardened cross-video B-roll pairs with ZERO shared distinctive title tokens
    on positives and duration/motion-matched + lexical-distractor hard negatives.
    """
    videos = _load_shot_catalog(raw_dir=raw_dir)
    if not include_summe:
        videos = [v for v in videos if v["dataset"] == "tvsum"]

    train_v, val_v, test_v = split_by_source_video(videos, source_key=split_key, seed=seed)

    def _build_split(vids: List[Dict[str, Any]], s: int) -> List[Dict[str, Any]]:
        rng = np.random.default_rng(s)
        recs: List[Dict[str, Any]] = []
        for qv in vids:
            if not qv["shots"]:
                continue
            q_toks = _distinctive_tokens(qv["title"])
            anchor = max(qv["shots"], key=lambda x: x["salience"])
            q_emb = anchor["visual_emb"]

            cross_disjoint = []
            cross_distractors = []
            for ov in vids:
                if ov["source_video_id"] == qv["source_video_id"]:
                    continue
                o_toks = _distinctive_tokens(ov["title"])
                shares_token = len(q_toks & o_toks) > 0
                for sh in ov["shots"]:
                    cos = float(np.dot(q_emb, sh["visual_emb"]))
                    if not shares_token:
                        cross_disjoint.append((cos, ov, sh))
                    elif cos < 0.65:
                        cross_distractors.append((cos, ov, sh))

            # Positives: cross-video, ZERO shared distinctive title tokens, high visual similarity
            cross_disjoint.sort(key=lambda x: x[0], reverse=True)
            pos_items = [(ov, sh) for cos, ov, sh in cross_disjoint[:3] if cos >= 0.68]
            if not pos_items:
                continue

            # Hard negatives: low visual similarity (cos < 0.60), prioritizing lexical distractors & matched duration/motion
            neg_candidates = []
            for cos, ov, sh in cross_distractors:
                neg_candidates.append((0, abs(sh["duration_sec"] - anchor["duration_sec"]), ov, sh))
            for cos, ov, sh in cross_disjoint:
                if cos < 0.60:
                    dist = abs(sh["duration_sec"] - anchor["duration_sec"]) / 10.0 + abs(sh["motion_score"] - anchor["motion_score"])
                    neg_candidates.append((1, dist, ov, sh))
            neg_candidates.sort(key=lambda x: (x[0], x[1]))
            pool = neg_candidates[:24]
            chosen = rng.choice(len(pool), size=min(8, len(pool)), replace=False) if pool else []
            neg_items = [(pool[int(ci)][2], pool[int(ci)][3]) for ci in chosen]
            if not neg_items:
                continue

            all_items = [(1.0, v, sh) for v, sh in pos_items] + [(0.0, v, sh) for v, sh in neg_items]
            cands = [{
                "id": f"{v['source_video_id']}_s{sh['shot_idx']}",
                "source_segment_id": f"{v['source_video_id']}_s{sh['shot_idx']}",
                "visual_description": v["title"],
                "visual_tags": [],
                "duration_sec": sh["duration_sec"],
                "motion_score": sh["motion_score"],
            } for _, v, sh in all_items]

            d_ctx = {
                "text": qv["transcript_segment"],
                "keywords": [],
                "duration_sec": anchor["duration_sec"],
                "speech_rate_wps": 2.5,
            }
            bundle = extract_broll_pair_features(d_ctx, cands)
            for (lbl, v, sh), b_vec, cand in zip(all_items, bundle["broll_features"], cands):
                vis_cos = float(np.dot(q_emb, sh["visual_emb"]))
                recs.append({
                    "sample_id": f"{qv['source_video_id']}_{cand['id']}",
                    "source_video_id": qv["source_video_id"],
                    "candidate_id": cand["id"],
                    "label_provenance": "weak_visual_cosine",
                    "shared_distinctive_tokens": len(q_toks & _distinctive_tokens(v["title"])),
                    "dialogue_features": bundle["dialogue_features"],
                    "broll_features": b_vec,
                    "visual_cosine": round(vis_cos, 6),
                    "label": lbl,
                })
        return recs

    tr, va, te = _build_split(train_v, seed), _build_split(val_v, seed + 1), _build_split(test_v, seed + 2)
    licence = (
        "TVSum: YouTube CC-BY 3.0; SumMe: ETH Zurich Non-Commercial Research Only"
        if include_summe
        else "TVSum Only: YouTube CC-BY 3.0 (SumMe excluded for commercial-compatible subset)"
    )
    human_records = load_human_reviewed_broll_labels()
    manifest = save_manifest(
        MANIFESTS_DIR / ("broll_semantic_research_manifest.json" if include_summe else "broll_semantic_ccby_manifest.json"),
        dataset_name="FRAMORA Hardened Semantic B-Roll Benchmark (No Title-Token Shortcuts)",
        licence=licence,
        train_recs=tr,
        val_recs=va,
        test_recs=te,
        extra_metadata={
            "include_summe": include_summe,
            "split_key": split_key,
            "uses_category_labels": False,
            "positive_shared_distinctive_tokens_max": 0,
            "label_provenance": "weak_visual_cosine",
            "human_reviewed_records_count": len(human_records),
        },
    )
    return tr, va, te, manifest
