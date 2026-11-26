"""
FRAMORA ASR — Reproducible Speech Dataset Preparation & Validation Pipeline.
Guarantees:
- Preserves dataset provenance and licensing (CC-BY-4.0 / CC0-1.0)
- Normalizes audio to 16 kHz mono float32
- Validates audio/transcript pairs (drops corrupt, silent, <0.3s, >30s, or empty text)
- Deduplicates normalized transcripts to prevent train/val/test contamination
- Splits deterministically by speaker_id (when available) to prevent speaker leakage
"""

import hashlib
import json
import math
import re
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional, Tuple


def normalize_transcript_key(text: str) -> str:
    return re.sub(r"\s+", " ", re.sub(r"[^\w\s']", " ", text.lower())).strip()


def to_mono_16k_array(audio_dict: Dict[str, Any], target_sr: int = 16000) -> Tuple[List[float], int]:
    """Ensures audio array is mono float list at target_sr."""
    arr = audio_dict.get("array")
    sr = int(audio_dict.get("sampling_rate") or target_sr)
    if arr is None:
        return [], sr

    # Handle 2D multi-channel arrays (channels, samples) or (samples, channels)
    try:
        import numpy as np
        np_arr = np.asarray(arr, dtype=np.float32)
        if np_arr.ndim == 2:
            if np_arr.shape[0] <= 8 and np_arr.shape[1] > np_arr.shape[0]:
                np_arr = np_arr.mean(axis=0)
            else:
                np_arr = np_arr.mean(axis=1)
        elif np_arr.ndim > 2:
            np_arr = np_arr.reshape(-1)
        return np_arr.tolist(), sr
    except ImportError:
        if isinstance(arr, list) and arr and isinstance(arr[0], list):
            mono = [sum(ch) / len(ch) for ch in zip(*arr)] if len(arr) <= 8 else [sum(frame) / len(frame) for frame in arr]
            return [float(x) for x in mono], sr
        return [float(x) for x in arr], sr


def validate_speech_sample(
    audio_array: List[float],
    sampling_rate: int,
    text: str,
    min_duration_sec: float = 0.3,
    max_duration_sec: float = 30.0,
    min_rms: float = 1e-4,
) -> Tuple[bool, Optional[str]]:
    clean_text = (text or "").strip()
    if not clean_text:
        return False, "empty_transcript"
    if sampling_rate != 16000:
        return False, f"invalid_sample_rate:{sampling_rate}"
    n = len(audio_array)
    if n == 0:
        return False, "empty_audio"
    dur = n / float(sampling_rate)
    if dur < min_duration_sec:
        return False, "too_short"
    if dur > max_duration_sec:
        return False, "too_long"

    mean_sq = sum(x * x for x in audio_array[: min(n, 160000)]) / min(n, 160000)
    if not math.isfinite(mean_sq):
        return False, "non_finite_audio"
    if math.sqrt(mean_sq) < min_rms:
        return False, "silent_or_corrupt"
    return True, None


def deterministic_group_split(
    records: List[Dict[str, Any]],
    val_ratio: float = 0.1,
    test_ratio: float = 0.1,
    seed: int = 42,
) -> Tuple[List[Dict[str, Any]], List[Dict[str, Any]], List[Dict[str, Any]], Dict[str, Any]]:
    """
    Splits records deterministically into (train, val, test) grouped by speaker_id when present
    and deduplicated by normalized transcript text to eliminate train/val/test leakage.
    """
    seen_texts = set()
    deduped: List[Dict[str, Any]] = []
    dropped_duplicates = 0

    for rec in records:
        key = normalize_transcript_key(str(rec.get("text", "")))
        if not key or key in seen_texts:
            dropped_duplicates += 1
            continue
        seen_texts.add(key)
        deduped.append(rec)

    train: List[Dict[str, Any]] = []
    val: List[Dict[str, Any]] = []
    test: List[Dict[str, Any]] = []

    val_cutoff = int(round(val_ratio * 1000))
    test_cutoff = val_cutoff + int(round(test_ratio * 1000))

    for idx, rec in enumerate(deduped):
        group_key = str(rec.get("speaker_id") or rec.get("client_id") or normalize_transcript_key(rec["text"]) or idx)
        bucket = int(hashlib.sha256(f"{seed}:{group_key}".encode("utf-8")).hexdigest()[:8], 16) % 1000
        if bucket < val_cutoff:
            val.append(rec)
        elif bucket < test_cutoff:
            test.append(rec)
        else:
            train.append(rec)

    # Guarantee non-empty val/test if dataset is tiny
    if deduped and not test and len(train) > 2:
        test.append(train.pop())
    if deduped and not val and len(train) > 1:
        val.append(train.pop())

    stats = {
        "input_count": len(records),
        "deduped_count": len(deduped),
        "dropped_duplicates": dropped_duplicates,
        "train_count": len(train),
        "val_count": len(val),
        "test_count": len(test),
        "grouped_by_speaker": any(rec.get("speaker_id") or rec.get("client_id") for rec in deduped),
    }
    return train, val, test, stats


def load_and_prepare_hf_splits(
    dataset_name: str = "openslr/librispeech_asr",
    dataset_config: str = "clean",
    dataset_licence: str = "CC-BY-4.0",
    max_total_samples: int = 2500,
    val_ratio: float = 0.1,
    test_ratio: float = 0.1,
    seed: int = 42,
):
    """Loads Hugging Face speech dataset, normalizes to 16 kHz mono, validates, deduplicates, and splits cleanly."""
    from datasets import Audio, Dataset, load_dataset

    raw_ds = load_dataset(dataset_name, dataset_config, split=f"validation[:{max_total_samples}]")
    raw_ds = raw_ds.cast_column("audio", Audio(sampling_rate=16000))

    valid_records: List[Dict[str, Any]] = []
    rejected_reasons: Dict[str, int] = {}

    for idx, item in enumerate(raw_ds):
        text_val = str(item.get("text") or item.get("sentence") or "").strip()
        audio_arr, sr = to_mono_16k_array(item.get("audio") or {}, target_sr=16000)
        ok, reason = validate_speech_sample(audio_arr, sr, text_val)
        if not ok:
            rejected_reasons[reason or "unknown"] = rejected_reasons.get(reason or "unknown", 0) + 1
            continue
        valid_records.append(
            {
                "id": str(item.get("id") or f"sample_{idx}"),
                "speaker_id": str(item.get("speaker_id") or item.get("client_id") or ""),
                "text": text_val,
                "audio": {"array": audio_arr, "sampling_rate": 16000},
            }
        )

    train_recs, val_recs, test_recs, split_stats = deterministic_group_split(
        valid_records, val_ratio=val_ratio, test_ratio=test_ratio, seed=seed
    )

    provenance = {
        "dataset": dataset_name,
        "dataset_config": dataset_config,
        "dataset_licence": dataset_licence,
        "sample_rate_hz": 16000,
        "channels": 1,
        "seed": seed,
        "rejected_reasons": rejected_reasons,
        "split_stats": split_stats,
        "prepared_at": datetime.now(timezone.utc).isoformat(),
    }

    return (
        Dataset.from_list(train_recs),
        Dataset.from_list(val_recs),
        Dataset.from_list(test_recs),
        provenance,
    )
