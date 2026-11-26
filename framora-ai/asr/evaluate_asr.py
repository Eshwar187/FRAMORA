"""
FRAMORA ASR — Evaluation Script.
Computes WER, CER, punctuation preservation, and timestamp alignment metrics
on a held-out manifest without inventing scores.
"""

import argparse
import json
import re
from pathlib import Path
from typing import Any, Dict, List

def levenshtein_distance(seq_a: List[Any], seq_b: List[Any]) -> int:
    m, n = len(seq_a), len(seq_b)
    if m < n:
        seq_a, seq_b = seq_b, seq_a
        m, n = n, m
    prev = list(range(n + 1))
    for i in range(1, m + 1):
        curr = [i] + [0] * n
        for j in range(1, n + 1):
            cost = 0 if seq_a[i - 1] == seq_b[j - 1] else 1
            curr[j] = min(prev[j] + 1, curr[j - 1] + 1, prev[j - 1] + cost)
        prev = curr
    return prev[n]


def _normalize_text(text: str) -> str:
    return re.sub(r"\s+", " ", re.sub(r"[^\w\s']", " ", text.lower())).strip()


def compute_wer(reference: str, hypothesis: str) -> float:
    ref_words = _normalize_text(reference).split()
    hyp_words = _normalize_text(hypothesis).split()
    if not ref_words:
        return 0.0 if not hyp_words else 1.0
    return levenshtein_distance(ref_words, hyp_words) / len(ref_words)


def compute_cer(reference: str, hypothesis: str) -> float:
    ref_chars = list(_normalize_text(reference))
    hyp_chars = list(_normalize_text(hypothesis))
    if not ref_chars:
        return 0.0 if not hyp_chars else 1.0
    return levenshtein_distance(ref_chars, hyp_chars) / len(ref_chars)


def evaluate_predictions(records: List[Dict[str, Any]]) -> Dict[str, Any]:
    if not records:
        raise ValueError("Evaluation manifest is empty.")

    wers: List[float] = []
    cers: List[float] = []
    punct_hits = 0
    punct_total = 0
    monotonic_ts_ok = 0
    by_condition: Dict[str, Dict[str, List[float]]] = {}

    for rec in records:
        ref = str(rec.get("reference", ""))
        hyp = str(rec.get("hypothesis", ""))
        cond = str(rec.get("condition", "default"))

        w = compute_wer(ref, hyp)
        c = compute_cer(ref, hyp)
        wers.append(w)
        cers.append(c)

        bucket = by_condition.setdefault(cond, {"wer": [], "cer": []})
        bucket["wer"].append(w)
        bucket["cer"].append(c)

        ref_punct = re.findall(r"[.!?,;:]", ref)
        hyp_punct = re.findall(r"[.!?,;:]", hyp)
        if ref_punct:
            punct_total += len(ref_punct)
            punct_hits += min(len(ref_punct), len(hyp_punct))

        words = rec.get("words") or []
        is_mono = all(
            float(words[i]["start"]) <= float(words[i]["end"])
            and (i == 0 or float(words[i]["start"]) >= float(words[i - 1]["start"]))
            for i in range(len(words))
        )
        if is_mono:
            monotonic_ts_ok += 1

    cond_summary = {
        k: {
            "count": len(v["wer"]),
            "wer": round(sum(v["wer"]) / len(v["wer"]), 4),
            "cer": round(sum(v["cer"]) / len(v["cer"]), 4),
        }
        for k, v in by_condition.items()
    }

    return {
        "samples_evaluated": len(records),
        "wer": round(sum(wers) / len(wers), 4),
        "cer": round(sum(cers) / len(cers), 4),
        "punctuation_recall_proxy": round(punct_hits / punct_total, 4) if punct_total else None,
        "timestamp_monotonic_rate": round(monotonic_ts_ok / len(records), 4),
        "conditions": cond_summary,
    }


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Evaluate FRAMORA ASR predictions")
    parser.add_argument("--predictions-json", required=True)
    parser.add_argument("--output", default="framora-ai/reports/framora_asr_v1_eval.json")
    args = parser.parse_args()

    with open(args.predictions_json, "r", encoding="utf-8") as f:
        recs = json.load(f)

    report = evaluate_predictions(recs)
    out_path = Path(args.output)
    out_path.parent.mkdir(parents=True, exist_ok=True)
    with open(out_path, "w", encoding="utf-8") as f:
        json.dump(report, f, indent=2)
    print(json.dumps(report, indent=2))
