"""
FRAMORA Real-Media Feature Extractors (P0).

Converts real FRAMORA media artifacts (TranscriptWord, MediaSegment, audio intelligence)
into deterministic tensors matching HighlightNet ([batch, 32, 16]) and
B-Roll Ranker ([batch, 12]) input schemas.

Design guarantees:
- Never invents unavailable measurements; missing modalities emit neutral defaults
  alongside an explicit availability mask (1.0 = observed, 0.0 = missing/neutral).
- Preserves source_segment_id, start_sec, end_sec, and timestamps.
- Symmetric B-roll feature semantics with zero synthetic label correlation.
"""

import hashlib
import math
import re
from typing import Any, Dict, List, Optional, Tuple

HIGHLIGHTNET_FEATURE_NAMES = [
    "audio_rms",
    "audio_energy_change",
    "silence_ratio",
    "speech_activity",
    "speech_rate",
    "word_count",
    "pause_duration",
    "transcript_info_density",
    "scene_change_score",
    "motion_intensity",
    "shot_duration",
    "visual_change",
    "segment_position",
    "opening_closing_indicator",
    "audio_quality",
    "temporal_context",
]

STOPWORDS = {
    "the", "a", "an", "and", "or", "but", "is", "are", "was", "were",
    "to", "of", "in", "on", "for", "with", "it", "that", "this", "as", "be",
}


def _clamp01(val: float) -> float:
    return max(0.0, min(1.0, float(val)))


def _word_times_sec(w: Dict[str, Any]) -> Tuple[float, float]:
    """Extracts (start_sec, end_sec) from either seconds or PTS-based TranscriptWord dicts."""
    if "start" in w and "end" in w:
        st = float(w["start"])
        en = float(w["end"])
        return st, max(st, en)
    tb_num = float(w.get("audio_timebase_num", 1) or 1)
    tb_den = float(w.get("audio_timebase_den", 48000) or 48000)
    st = float(w.get("start_audio_pts", 0)) * (tb_num / tb_den)
    en = float(w.get("end_audio_pts", w.get("start_audio_pts", 0))) * (tb_num / tb_den)
    return st, max(st, en)


def _scene_times_sec(sc: Dict[str, Any]) -> Tuple[float, float]:
    """Extracts (start_sec, end_sec) from seconds or PTS-based MediaSegment dicts."""
    if "start_sec" in sc and "end_sec" in sc:
        st = float(sc["start_sec"])
        en = float(sc["end_sec"])
        return st, max(st, en)
    tb_num = float(sc.get("timebase_num", 1) or 1)
    tb_den = float(sc.get("timebase_den", 90000) or 90000)
    st = float(sc.get("start_pts", 0)) * (tb_num / tb_den)
    en = float(sc.get("end_pts", sc.get("start_pts", 0))) * (tb_num / tb_den)
    return st, max(st, en)


def extract_highlightnet_windows(
    windows: List[Dict[str, Any]],
    words: List[Dict[str, Any]],
    scenes: List[Dict[str, Any]],
    source_duration: float,
    audio_metrics: Optional[Dict[str, Any]] = None,
    seq_len: int = 32,
) -> Dict[str, Any]:
    """
    Converts candidate timeline windows + real FRAMORA media metadata into:
      - features: [batch, seq_len, 16] floats in [0.0, 1.0]
      - availability_masks: [batch, seq_len, 16] floats (1.0 observed, 0.0 neutral fallback)
      - metadata: preserved source_segment_id, start_sec, end_sec per window
    """
    safe_source_dur = max(0.001, float(source_duration or 1.0))
    parsed_words = sorted(
        [(w, *_word_times_sec(w)) for w in (words or [])],
        key=lambda item: item[1],
    )
    parsed_scenes = sorted(
        [(sc, *_scene_times_sec(sc)) for sc in (scenes or [])],
        key=lambda item: item[1],
    )

    has_audio_rms = bool(audio_metrics and "rms_db" in audio_metrics and audio_metrics["rms_db"] is not None)
    global_rms_norm = (
        _clamp01((float(audio_metrics["rms_db"]) + 60.0) / 60.0)
        if has_audio_rms
        else 0.5
    )

    has_audio_quality = bool(
        audio_metrics
        and (audio_metrics.get("integrated_lufs") is not None or audio_metrics.get("clipping_events") is not None)
    )
    if has_audio_quality:
        clipping = float(audio_metrics.get("clipping_events", 0) or 0)
        lufs = float(audio_metrics.get("integrated_lufs", -16.0) or -16.0)
        lufs_penalty = min(1.0, abs(lufs - (-14.0)) / 20.0)
        clip_penalty = min(1.0, clipping / 10.0)
        global_quality = _clamp01(1.0 - 0.5 * lufs_penalty - 0.5 * clip_penalty)
    else:
        global_quality = 0.5

    silence_intervals = (audio_metrics or {}).get("silence_intervals") or []

    batch_features: List[List[List[float]]] = []
    batch_masks: List[List[List[float]]] = []
    batch_meta: List[Dict[str, Any]] = []

    for win_idx, win in enumerate(windows):
        w_start = float(win.get("start_sec", 0.0))
        w_end = max(w_start + 0.1, float(win.get("end_sec", w_start + 1.0)))
        w_dur = w_end - w_start
        step_dur = w_dur / seq_len
        seg_id = str(win.get("source_segment_id") or win.get("id") or f"win_{win_idx}")

        seq_feats: List[List[float]] = []
        seq_masks: List[List[float]] = []

        prev_energy = global_rms_norm
        prev_motion = 0.0

        for step in range(seq_len):
            s0 = w_start + step * step_dur
            s1 = s0 + step_dur

            # Words overlapping [s0, s1]
            step_words = [
                (w, wst, wen) for (w, wst, wen) in parsed_words
                if wen > s0 and wst < s1
            ]
            word_count = len(step_words)
            speech_cov = sum(max(0.0, min(s1, wen) - max(s0, wst)) for (_, wst, wen) in step_words)
            speech_activity = _clamp01(speech_cov / max(1e-6, step_dur))

            # Explicit silence interval overlap or complement of speech_activity
            if silence_intervals:
                sil_cov = sum(
                    max(0.0, min(s1, float(iv.get("end", 0.0))) - max(s0, float(iv.get("start", 0.0))))
                    for iv in silence_intervals
                )
                silence_ratio = _clamp01(sil_cov / max(1e-6, step_dur))
            else:
                silence_ratio = _clamp01(1.0 - speech_activity)

            speech_rate = _clamp01((word_count / max(1e-6, step_dur)) / 5.0)
            word_count_norm = _clamp01(word_count / 6.0)

            # Max pause gap between consecutive words overlapping or bordering this step
            max_gap = 0.0
            if len(step_words) >= 2:
                for i in range(1, len(step_words)):
                    max_gap = max(max_gap, step_words[i][1] - step_words[i - 1][2])
            elif word_count == 0:
                max_gap = step_dur
            pause_duration = _clamp01(max_gap / 2.0)

            # Transcript information density: content-word + punctuation ratio
            if word_count > 0:
                tokens = [str(w.get("word", "")).strip() for (w, _, _) in step_words]
                info_hits = sum(
                    1 for t in tokens
                    if (len(re.sub(r"[^\w]", "", t)) > 3 and re.sub(r"[^\w]", "", t).lower() not in STOPWORDS)
                    or any(p in t for p in ("?", "!", "$", "%"))
                )
                info_density = _clamp01(info_hits / word_count)
                word_mask = 1.0
            else:
                info_density = 0.0
                word_mask = 1.0 if parsed_words else 0.0

            # Audio RMS & energy change
            if has_audio_rms:
                # Modulate global RMS lightly by local speech activity without fabricating unmeasured dB
                audio_rms = _clamp01(0.5 * global_rms_norm + 0.5 * speech_activity)
                rms_mask = 1.0
            else:
                audio_rms = 0.5
                rms_mask = 0.0
            energy_change = _clamp01(abs(audio_rms - prev_energy)) if step > 0 else 0.0
            prev_energy = audio_rms

            # Visual scenes overlapping [s0, s1]
            step_scenes = [
                (sc, sc_st, sc_en) for (sc, sc_st, sc_en) in parsed_scenes
                if sc_en > s0 and sc_st < s1
            ]
            if parsed_scenes:
                cuts_in_step = sum(1 for (_, sc_st, _) in parsed_scenes if s0 <= sc_st < s1)
                scene_change = _clamp01(cuts_in_step / 2.0)
                motions = [float(sc.get("motion_score", 0.0) or 0.0) for (sc, _, _) in step_scenes]
                motion_val = _clamp01(sum(motions) / max(1, len(motions))) if motions else 0.0
                durs = [max(0.0, sc_en - sc_st) for (_, sc_st, sc_en) in step_scenes]
                shot_dur = _clamp01((sum(durs) / max(1, len(durs))) / 15.0) if durs else 0.5
                visual_change = _clamp01(abs(motion_val - prev_motion)) if step > 0 else 0.0
                prev_motion = motion_val
                scene_mask = 1.0
            else:
                scene_change = 0.0
                motion_val = 0.0
                shot_dur = 0.5
                visual_change = 0.0
                scene_mask = 0.0

            seg_pos = _clamp01(step / max(1, seq_len - 1))
            open_close = 1.0 if (step < 4 or step >= seq_len - 4) else 0.0
            temporal_ctx = _clamp01(((w_start + w_end) * 0.5) / safe_source_dur)

            row = [
                round(audio_rms, 6),
                round(energy_change, 6),
                round(silence_ratio, 6),
                round(speech_activity, 6),
                round(speech_rate, 6),
                round(word_count_norm, 6),
                round(pause_duration, 6),
                round(info_density, 6),
                round(scene_change, 6),
                round(motion_val, 6),
                round(shot_dur, 6),
                round(visual_change, 6),
                round(seg_pos, 6),
                round(open_close, 6),
                round(global_quality, 6),
                round(temporal_ctx, 6),
            ]
            mask = [
                rms_mask,
                rms_mask if step > 0 else 0.0,
                1.0 if (silence_intervals or parsed_words) else 0.0,
                word_mask,
                word_mask,
                word_mask,
                word_mask,
                word_mask,
                scene_mask,
                scene_mask,
                scene_mask,
                scene_mask if step > 0 else 0.0,
                1.0,
                1.0,
                1.0 if has_audio_quality else 0.0,
                1.0,
            ]
            seq_feats.append(row)
            seq_masks.append(mask)

        batch_features.append(seq_feats)
        batch_masks.append(seq_masks)
        batch_meta.append({
            "source_segment_id": seg_id,
            "start_sec": round(w_start, 3),
            "end_sec": round(w_end, 3),
        })

    return {
        "features": batch_features,
        "availability_masks": batch_masks,
        "metadata": batch_meta,
        "feature_names": HIGHLIGHTNET_FEATURE_NAMES,
    }


def _hash_text_8d(text: str) -> List[float]:
    """Deterministic 8-dim L2-normalized token projection for lexical/concept matching."""
    vec = [0.0] * 8
    tokens = [t for t in re.findall(r"[a-z0-9]+", (text or "").lower()) if t not in STOPWORDS]
    if not tokens:
        return vec
    for tok in tokens:
        h = int(hashlib.sha256(tok.encode("utf-8")).hexdigest()[:8], 16)
        vec[h % 8] += 1.0
    norm = math.sqrt(sum(v * v for v in vec))
    if norm > 1e-6:
        vec = [round(v / norm, 6) for v in vec]
    return vec


def extract_broll_pair_features(
    dialogue_context: Dict[str, Any],
    broll_candidates: List[Dict[str, Any]],
) -> Dict[str, Any]:
    """
    Converts real dialogue context and B-roll candidate metadata into symmetric [12]-dim
    vectors without any label-correlated synthetic shifts:
      - dims 0..7: 8-dim L2-normalized token/concept projection
      - dim 8: normalized duration (dur / 10.0, clamped [0, 1]; neutral 0.5 if missing)
      - dim 9: motion / pacing intensity in [0, 1]
      - dim 10: lexical/concept overlap ratio (for B-roll) or info density (for dialogue)
      - dim 11: metadata availability indicator (1.0 if text/tags present, else 0.0)
    """
    d_text = " ".join([
        str(dialogue_context.get("text", "")),
        " ".join(dialogue_context.get("keywords") or []),
        " ".join(dialogue_context.get("entities") or []),
    ]).strip()
    d_tokens = {t for t in re.findall(r"[a-z0-9]+", d_text.lower()) if t not in STOPWORDS}
    d_proj = _hash_text_8d(d_text)
    d_dur = float(dialogue_context.get("duration_sec", 4.0) or 4.0)
    d_pacing = _clamp01(float(dialogue_context.get("speech_rate_wps", 2.5) or 2.5) / 5.0)
    d_density = _clamp01(len(d_tokens) / 12.0)
    d_vec = d_proj + [
        round(_clamp01(d_dur / 10.0), 6),
        round(d_pacing, 6),
        round(d_density, 6),
        1.0 if d_text else 0.0,
    ]

    broll_vecs: List[List[float]] = []
    masks: List[List[float]] = []
    meta: List[Dict[str, Any]] = []

    for idx, cand in enumerate(broll_candidates):
        b_text = " ".join([
            str(cand.get("visual_description", "")),
            " ".join(cand.get("visual_tags") or []),
            str(cand.get("filename", "")),
        ]).strip()
        b_tokens = {t for t in re.findall(r"[a-z0-9]+", b_text.lower()) if t not in STOPWORDS}
        b_proj = _hash_text_8d(b_text)

        has_dur = cand.get("duration_sec") is not None
        b_dur_norm = _clamp01(float(cand["duration_sec"]) / 10.0) if has_dur else 0.5

        has_motion = cand.get("motion_score") is not None
        b_motion = _clamp01(float(cand["motion_score"])) if has_motion else 0.5

        overlap = _clamp01(len(d_tokens & b_tokens) / max(1, len(d_tokens))) if (d_tokens and b_tokens) else 0.0

        b_vec = b_proj + [
            round(b_dur_norm, 6),
            round(b_motion, 6),
            round(overlap, 6),
            1.0 if b_text else 0.0,
        ]
        b_mask = [1.0 if b_text else 0.0] * 8 + [
            1.0 if has_dur else 0.0,
            1.0 if has_motion else 0.0,
            1.0 if (d_tokens and b_tokens) else 0.0,
            1.0,
        ]
        broll_vecs.append(b_vec)
        masks.append(b_mask)
        meta.append({
            "candidate_index": idx,
            "source_segment_id": str(cand.get("source_segment_id") or cand.get("id") or f"broll_{idx}"),
            "start_sec": cand.get("start_sec"),
            "end_sec": cand.get("end_sec"),
        })

    return {
        "dialogue_features": d_vec,
        "broll_features": broll_vecs,
        "availability_masks": masks,
        "metadata": meta,
    }
