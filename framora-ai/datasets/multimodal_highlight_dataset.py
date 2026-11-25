"""
Full Multimodal HighlightNet Dataset & Comparison Pipeline (v3 P3).

Constructs [batch, 32, 16] features + [batch, 32, 16] availability_masks from
actual FRAMORA multimodal media artifacts:
- Audio metrics (rms_db, integrated_lufs, clipping_events, silence_intervals)
- Transcript words (Whisper/ASR word timestamps, rate, pause gaps, info density)
- Visual scenes (scene_change_score, motion_score, shot_duration, visual_change)
- Human highlight labels (timeline clips / human-reviewed highlight intervals)

Supports loading from FRAMORA's SQLite DB (actual uploaded projects) or a
human-labelled multimodal JSONL manifest, with source-video-level splits.
"""

import json
import sqlite3
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple
import numpy as np

from .manifest import split_by_source_video, save_manifest
from .real_feature_extractor import extract_highlightnet_windows, HIGHLIGHTNET_FEATURE_NAMES

MANIFESTS_DIR = Path(__file__).resolve().parent / "manifests"


def load_actual_framora_uploads_for_shadow(
    db_path: Path,
    max_projects: int = 5,
    window_sec: float = 12.0,
) -> List[Dict[str, Any]]:
    """
    Reads real uploaded projects from FRAMORA's SQLite database (media_assets,
    media_segments, transcript_words, clips) for non-destructive shadow inference.
    """
    if not db_path.exists():
        return []

    conn = sqlite3.connect(str(db_path))
    conn.row_factory = sqlite3.Row
    cur = conn.cursor()

    rows = cur.execute(
        """
        SELECT DISTINCT p.id AS project_id, ma.id AS asset_id, ma.duration_seconds
        FROM projects p
        JOIN media_assets ma ON ma.project_id = p.id
        WHERE ma.duration_seconds IS NOT NULL AND ma.duration_seconds > 2.0
        ORDER BY p.created_at DESC
        LIMIT ?
        """,
        (max_projects,),
    ).fetchall()

    uploads: List[Dict[str, Any]] = []
    for r in rows:
        pid = str(r["project_id"])
        aid = str(r["asset_id"])
        dur = float(r["duration_seconds"] or 30.0)

        word_rows = cur.execute(
            "SELECT word, start_audio_pts, end_audio_pts, audio_timebase_num, audio_timebase_den "
            "FROM transcript_words WHERE asset_id = ? ORDER BY start_audio_pts ASC",
            (aid,),
        ).fetchall()
        words = [dict(w) for w in word_rows]

        seg_rows = cur.execute(
            "SELECT id, start_pts, end_pts, timebase_num, timebase_den "
            "FROM media_segments WHERE asset_id = ? ORDER BY start_pts ASC",
            (aid,),
        ).fetchall()
        scenes = [
            {
                "id": str(s["id"]),
                "start_pts": s["start_pts"],
                "end_pts": s["end_pts"],
                "timebase_num": s["timebase_num"] or 1,
                "timebase_den": s["timebase_den"] or 90000,
                "motion_score": 0.5,
            }
            for s in seg_rows
        ]

        # Build candidate windows across upload duration
        windows = []
        t = 0.0
        w_idx = 0
        step = max(4.0, window_sec / 2.0)
        while t < dur and w_idx < 8:
            end_t = min(dur, t + window_sec)
            if end_t - t >= 2.0:
                windows.append({
                    "source_segment_id": f"{aid}_w{w_idx}",
                    "start_sec": round(t, 2),
                    "end_sec": round(end_t, 2),
                })
                w_idx += 1
            t += step

        if windows:
            uploads.append({
                "project_id": pid,
                "asset_id": aid,
                "source_duration": dur,
                "windows": windows,
                "words": words,
                "scenes": scenes,
            })

    conn.close()
    return uploads


def build_multimodal_highlight_dataset(
    records_jsonl: Path,
    seed: int = 42,
    save_manifest_file: bool = True,
) -> Tuple[List[Dict[str, Any]], List[Dict[str, Any]], List[Dict[str, Any]], Dict[str, Any]]:
    """
    Loads human-labelled multimodal records from JSONL where each line has:
      {source_video_id, source_duration, windows: [{start_sec, end_sec, label}],
       words: [...], scenes: [...], audio_metrics: {...}}
    Extracts full 16-dim multimodal features + 16-dim availability_masks and splits
    by source_video_id with zero leakage.
    """
    raw_items = [
        json.loads(line)
        for line in Path(records_jsonl).read_text(encoding="utf-8").splitlines()
        if line.strip()
    ]
    dataset_records: List[Dict[str, Any]] = []
    for item in raw_items:
        extracted = extract_highlightnet_windows(
            windows=item["windows"],
            words=item.get("words", []),
            scenes=item.get("scenes", []),
            source_duration=float(item.get("source_duration", 30.0)),
            audio_metrics=item.get("audio_metrics"),
        )
        for w, feat, mask, meta in zip(
            item["windows"],
            extracted["features"],
            extracted["availability_masks"],
            extracted["metadata"],
        ):
            dataset_records.append({
                "sample_id": f"{item['source_video_id']}_{meta['source_segment_id']}",
                "source_video_id": str(item["source_video_id"]),
                "start_sec": meta["start_sec"],
                "end_sec": meta["end_sec"],
                "features": feat,
                "availability_masks": mask,
                "label": float(w["label"]),
                "label_provenance": str(item.get("label_provenance", "human_highlight_labels")),
            })

    tr, va, te = split_by_source_video(dataset_records, seed=seed)
    extra = {
        "feature_names": HIGHLIGHTNET_FEATURE_NAMES,
        "modalities": ["audio", "transcript", "visual", "availability_masks"],
        "requires_empirical_comparison_vs_v2": True,
    }
    if save_manifest_file:
        manifest = save_manifest(
            MANIFESTS_DIR / "highlightnet_multimodal_manifest.json",
            dataset_name="FRAMORA Multimodal Highlight Dataset",
            licence="Internal / User-Reviewed Media",
            train_recs=tr,
            val_recs=va,
            test_recs=te,
            extra_metadata=extra,
        )
    else:
        manifest = extra
    return tr, va, te, manifest
