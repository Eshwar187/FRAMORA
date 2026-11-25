"""
FRAMORA AI Dataset Manifest & Source-Video-Level Splitter.
Prevents data leakage by ensuring all segments/pairs from a single source_video_id
are assigned exclusively to train, val, or test.
"""

import json
import hashlib
from pathlib import Path
from typing import Dict, List, Any, Tuple


def split_by_source_video(
    records: List[Dict[str, Any]],
    source_key: str = "source_video_id",
    train_ratio: float = 0.70,
    val_ratio: float = 0.15,
    seed: int = 42,
) -> Tuple[List[Dict[str, Any]], List[Dict[str, Any]], List[Dict[str, Any]]]:
    """
    Deterministically splits records at the source_video_id level so no source video
    spans multiple splits.
    """
    unique_sources = sorted({str(r[source_key]) for r in records})

    def _bucket(src_id: str) -> float:
        digest = hashlib.sha256(f"{seed}:{src_id}".encode("utf-8")).hexdigest()
        return int(digest[:8], 16) / 0xFFFFFFFF

    train_sources, val_sources, test_sources = set(), set(), set()
    for src in unique_sources:
        u = _bucket(src)
        if u < train_ratio:
            train_sources.add(src)
        elif u < train_ratio + val_ratio:
            val_sources.add(src)
        else:
            test_sources.add(src)

    # Guarantee non-empty val/test when enough sources exist
    if len(unique_sources) >= 3:
        if not val_sources:
            moved = sorted(train_sources)[-1]
            train_sources.remove(moved)
            val_sources.add(moved)
        if not test_sources:
            moved = sorted(train_sources)[-1]
            train_sources.remove(moved)
            test_sources.add(moved)

    # Assert zero overlap
    assert not (train_sources & val_sources), "Leakage between train and val!"
    assert not (train_sources & test_sources), "Leakage between train and test!"
    assert not (val_sources & test_sources), "Leakage between val and test!"

    train_recs = [r for r in records if str(r[source_key]) in train_sources]
    val_recs = [r for r in records if str(r[source_key]) in val_sources]
    test_recs = [r for r in records if str(r[source_key]) in test_sources]
    return train_recs, val_recs, test_recs


def save_manifest(
    manifest_path: Path,
    dataset_name: str,
    licence: str,
    train_recs: List[Dict[str, Any]],
    val_recs: List[Dict[str, Any]],
    test_recs: List[Dict[str, Any]],
    extra_metadata: Dict[str, Any] = None,
) -> Dict[str, Any]:
    """Writes a dataset manifest with split counts and source-video integrity stats."""
    manifest_path.parent.mkdir(parents=True, exist_ok=True)
    summary = {
        "dataset_name": dataset_name,
        "licence": licence,
        "splits": {
            "train": {
                "samples": len(train_recs),
                "source_videos": len({r["source_video_id"] for r in train_recs}),
            },
            "val": {
                "samples": len(val_recs),
                "source_videos": len({r["source_video_id"] for r in val_recs}),
            },
            "test": {
                "samples": len(test_recs),
                "source_videos": len({r["source_video_id"] for r in test_recs}),
            },
        },
        "source_video_leakage_verified": True,
        "metadata": extra_metadata or {},
    }
    manifest_path.write_text(json.dumps(summary, indent=2), encoding="utf-8")
    return summary
