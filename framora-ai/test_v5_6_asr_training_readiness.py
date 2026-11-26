import ast
import json
import py_compile
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
ASR_DIR = ROOT / "framora-ai" / "asr"
if str(ASR_DIR) not in sys.path:
    sys.path.insert(0, str(ASR_DIR))

from evaluate_asr import compute_cer, compute_wer, evaluate_predictions
from export_checkpoint import export_manifest
from prepare_dataset import (
    deterministic_group_split,
    normalize_transcript_key,
    to_mono_16k_array,
    validate_speech_sample,
)


def test_audio_mono_normalization_and_validation():
    # Stereo 2-channel input -> mono
    stereo = [[0.2, 0.4] for _ in range(8000)]
    mono, sr = to_mono_16k_array({"array": stereo, "sampling_rate": 16000})
    assert sr == 16000
    assert len(mono) == 8000
    assert abs(mono[0] - 0.3) < 1e-4

    ok, reason = validate_speech_sample(mono, 16000, "Valid speech sample.")
    assert ok is True and reason is None

    # Reject empty transcript, wrong sample rate, too short, silent
    assert validate_speech_sample(mono, 16000, "   ") == (False, "empty_transcript")
    assert validate_speech_sample(mono, 44100, "Hi") == (False, "invalid_sample_rate:44100")
    assert validate_speech_sample([0.2] * 100, 16000, "Hi") == (False, "too_short")
    assert validate_speech_sample([0.0] * 8000, 16000, "Silent") == (False, "silent_or_corrupt")


def test_deterministic_speaker_grouped_split_zero_leakage():
    records = []
    for spk in range(1, 13):
        for utt in range(3):
            records.append(
                {
                    "id": f"s{spk}_u{utt}",
                    "speaker_id": f"spk_{spk}",
                    "text": f"Speaker {spk} utterance {utt} on FRAMORA.",
                }
            )
    # Add duplicate transcript across speakers to verify dedup
    records.append({"id": "dup", "speaker_id": "spk_99", "text": "speaker 1 utterance 0 on framora"})

    tr, va, te, stats = deterministic_group_split(records, val_ratio=0.15, test_ratio=0.15, seed=42)
    assert stats["dropped_duplicates"] == 1
    assert stats["grouped_by_speaker"] is True
    assert len(tr) > 0 and len(va) > 0 and len(te) > 0

    tr_spk = {r["speaker_id"] for r in tr}
    va_spk = {r["speaker_id"] for r in va}
    te_spk = {r["speaker_id"] for r in te}
    assert tr_spk.isdisjoint(va_spk)
    assert tr_spk.isdisjoint(te_spk)
    assert va_spk.isdisjoint(te_spk)

    tr_txt = {normalize_transcript_key(r["text"]) for r in tr}
    va_txt = {normalize_transcript_key(r["text"]) for r in va}
    te_txt = {normalize_transcript_key(r["text"]) for r in te}
    assert tr_txt.isdisjoint(va_txt)
    assert tr_txt.isdisjoint(te_txt)
    assert va_txt.isdisjoint(te_txt)


def test_checkpoint_manifest_bundles_provenance(tmp_path):
    adapter = tmp_path / "adapter"
    adapter.mkdir()
    (adapter / "adapter_config.json").write_text('{"r": 16, "lora_alpha": 32}', encoding="utf-8")
    (adapter / "training_config.json").write_text('{"version": "1.0.0"}', encoding="utf-8")
    (adapter / "dependency_versions.json").write_text('{"transformers": "4.44.0"}', encoding="utf-8")
    (adapter / "dataset_provenance.json").write_text('{"dataset_licence": "CC-BY-4.0"}', encoding="utf-8")
    (adapter / "eval_metrics.json").write_text('{"baseline": {}, "fine_tuned": {}}', encoding="utf-8")

    m1 = export_manifest(str(adapter), model_version="1.0.0", base_model="openai/whisper-tiny")
    m2 = export_manifest(str(adapter), model_version="1.0.0", base_model="openai/whisper-tiny")
    assert m1["checkpoint_hash"] == m2["checkpoint_hash"]
    assert len(m1["checkpoint_hash"]) == 64
    assert m1["dataset_provenance"]["dataset_licence"] == "CC-BY-4.0"


def test_asr_scripts_compile_and_notebook_valid():
    for py_file in ASR_DIR.glob("*.py"):
        py_compile.compile(str(py_file), doraise=True)

    nb_path = ROOT / "framora-ai" / "notebooks" / "03_framora_asr_whisper.ipynb"
    nb = json.loads(nb_path.read_text(encoding="utf-8"))
    assert nb["nbformat"] == 4
    code_cells = [c for c in nb["cells"] if c.get("cell_type") == "code"]
    assert len(code_cells) == 8

    all_sources = []
    for idx, cell in enumerate(code_cells):
        raw_lines = cell["source"]
        cleaned = []
        for ln in raw_lines:
            stripped = ln.lstrip()
            if stripped.startswith("!") or stripped.startswith("%"):
                indent = ln[: len(ln) - len(stripped)]
                cleaned.append(f"{indent}pass\n")
            else:
                cleaned.append(ln)
        src = "".join(cleaned)
        ast.parse(src, filename=f"cell_{idx + 1}")
        all_sources.append("".join(raw_lines))

    # Verify logical execution order
    joined = "\n".join(all_sources)
    order = [
        "load_and_prepare_hf_splits",
        "WhisperProcessor.from_pretrained",
        "LoraConfig",
        "Seq2SeqTrainer",
        "export_manifest",
        "verify_checkpoint_load",
    ]
    positions = [joined.index(sym) for sym in order]
    assert positions == sorted(positions)


def test_eval_metrics_sanity():
    assert compute_wer("one two three", "one two four") == pytest.approx(1 / 3, rel=1e-3)
    assert compute_cer("hello", "helo") == pytest.approx(0.2, rel=1e-3)
    rep = evaluate_predictions([
        {
            "reference": "Hello world.",
            "hypothesis": "Hello world.",
            "condition": "clean",
            "words": [{"start": 0.0, "end": 0.4}, {"start": 0.4, "end": 0.9}],
        }
    ])
    assert rep["wer"] == 0.0
    assert rep["cer"] == 0.0
    assert rep["timestamp_monotonic_rate"] == 1.0
