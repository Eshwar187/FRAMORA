"""
FRAMORA ASR — Reproducible Whisper Tiny LoRA Training Script.
Supports:
- Leakage-free 16 kHz mono dataset preparation via prepare_dataset.py
- Baseline zero-shot Whisper Tiny evaluation before LoRA fine-tuning
- Resumable epoch checkpoints (model + optimizer + scheduler state) + EarlyStopping
- Held-out WER / CER evaluation & automatic SHA-256 checkpoint export
"""

import argparse
import importlib.metadata
import json
from pathlib import Path
from typing import Any, Dict

try:
    from prepare_dataset import load_and_prepare_splits_or_hf  # optional alias
except ImportError:
    pass

from export_checkpoint import export_manifest
from prepare_dataset import load_and_prepare_hf_splits


def load_config(config_path: str) -> Dict[str, Any]:
    with open(config_path, "r", encoding="utf-8") as f:
        return json.load(f)


def collect_dependency_versions() -> Dict[str, str]:
    pkgs = ["torch", "transformers", "peft", "datasets", "accelerate", "evaluate", "jiwer", "soundfile", "librosa"]
    versions: Dict[str, str] = {}
    for p in pkgs:
        try:
            versions[p] = importlib.metadata.version(p)
        except importlib.metadata.PackageNotFoundError:
            versions[p] = "not_installed"
    return versions


def train(config_path: str, output_dir: str, resume_from_checkpoint: str | None = None) -> Dict[str, Any]:
    import evaluate
    import numpy as np
    import torch
    from peft import LoraConfig, get_peft_model
    from transformers import (
        EarlyStoppingCallback,
        Seq2SeqTrainer,
        Seq2SeqTrainingArguments,
        WhisperForConditionalGeneration,
        WhisperProcessor,
    )

    cfg = load_config(config_path)
    out_path = Path(output_dir)
    out_path.mkdir(parents=True, exist_ok=True)

    model_id = cfg.get("base_checkpoint", "openai/whisper-tiny")
    use_fp16 = bool(cfg.get("fp16", True) and torch.cuda.is_available())
    sample_rate = int(cfg.get("sample_rate_hz", 16000))

    max_total = (
        int(cfg.get("max_train_samples", 2000))
        + int(cfg.get("max_eval_samples", 250))
        + int(cfg.get("max_test_samples", 250))
    )
    train_ds, val_ds, test_ds, provenance = load_and_prepare_hf_splits(
        dataset_name=cfg.get("dataset", "openslr/librispeech_asr"),
        dataset_config=cfg.get("dataset_config", "clean"),
        dataset_licence=cfg.get("dataset_licence", "CC-BY-4.0"),
        max_total_samples=max_total,
        val_ratio=0.1,
        test_ratio=0.1,
        seed=42,
    )

    processor = WhisperProcessor.from_pretrained(model_id, language="English", task="transcribe")

    def prepare_sample(batch: Dict[str, Any]) -> Dict[str, Any]:
        audio = batch["audio"]
        feats = processor.feature_extractor(audio["array"], sampling_rate=sample_rate).input_features[0]
        labels = processor.tokenizer(str(batch["text"]).strip()).input_ids
        return {"input_features": feats, "labels": labels, "label_len": len(labels)}

    train_proc = train_ds.map(prepare_sample, remove_columns=train_ds.column_names)
    val_proc = val_ds.map(prepare_sample, remove_columns=val_ds.column_names)
    test_proc = test_ds.map(prepare_sample, remove_columns=test_ds.column_names)

    # Filter out sequences exceeding Whisper's 448 target token limit
    train_proc = train_proc.filter(lambda x: 0 < x["label_len"] <= 448)
    val_proc = val_proc.filter(lambda x: 0 < x["label_len"] <= 448)
    test_proc = test_proc.filter(lambda x: 0 < x["label_len"] <= 448)

    class DataCollatorSpeechSeq2Seq:
        def __init__(self, proc: WhisperProcessor):
            self.proc = proc

        def __call__(self, features):
            input_feats = [{"input_features": f["input_features"]} for f in features]
            batch = self.proc.feature_extractor.pad(input_feats, return_tensors="pt")
            label_feats = [{"input_ids": f["labels"]} for f in features]
            labels_batch = self.proc.tokenizer.pad(label_feats, return_tensors="pt")
            labels = labels_batch["input_ids"].masked_fill(labels_batch.attention_mask.ne(1), -100)
            if labels.shape[1] > 0 and (labels[:, 0] == self.proc.tokenizer.bos_token_id).all():
                labels = labels[:, 1:]
            batch["labels"] = labels
            return batch

    base_model = WhisperForConditionalGeneration.from_pretrained(model_id)
    base_model.generation_config.language = "english"
    base_model.generation_config.task = "transcribe"
    base_model.generation_config.forced_decoder_ids = None
    base_model.generation_config.suppress_tokens = []
    base_model.config.forced_decoder_ids = None
    base_model.config.suppress_tokens = []
    base_model.config.use_cache = False

    lora_cfg = LoraConfig(
        r=int(cfg.get("lora_r", 16)),
        lora_alpha=int(cfg.get("lora_alpha", 32)),
        lora_dropout=float(cfg.get("lora_dropout", 0.05)),
        target_modules=cfg.get("lora_target_modules", ["q_proj", "v_proj"]),
        bias="none",
    )
    model = get_peft_model(base_model, lora_cfg)
    model.print_trainable_parameters()

    wer_metric = evaluate.load("wer")
    cer_metric = evaluate.load("cer")

    def compute_metrics(pred):
        pred_ids = pred.predictions[0] if isinstance(pred.predictions, tuple) else pred.predictions
        label_ids = np.where(pred.label_ids != -100, pred.label_ids, processor.tokenizer.pad_token_id)
        pred_str = [s.strip().lower() for s in processor.tokenizer.batch_decode(pred_ids, skip_special_tokens=True)]
        ref_str = [s.strip().lower() for s in processor.tokenizer.batch_decode(label_ids, skip_special_tokens=True)]
        return {
            "wer": round(float(wer_metric.compute(predictions=pred_str, references=ref_str)), 4),
            "cer": round(float(cer_metric.compute(predictions=pred_str, references=ref_str)), 4),
        }

    training_args = Seq2SeqTrainingArguments(
        output_dir=str(out_path / "runs"),
        per_device_train_batch_size=int(cfg.get("batch_size", 8)),
        per_device_eval_batch_size=int(cfg.get("batch_size", 8)),
        gradient_accumulation_steps=int(cfg.get("gradient_accumulation_steps", 2)),
        learning_rate=float(cfg.get("learning_rate", 5e-4)),
        lr_scheduler_type=str(cfg.get("lr_scheduler_type", "cosine")),
        warmup_steps=int(cfg.get("warmup_steps", 50)),
        weight_decay=float(cfg.get("weight_decay", 0.01)),
        num_train_epochs=float(cfg.get("epochs", 3)),
        fp16=use_fp16,
        eval_strategy="epoch",
        save_strategy="epoch",
        save_total_limit=2,
        predict_with_generate=True,
        generation_max_length=225,
        load_best_model_at_end=True,
        metric_for_best_model="wer",
        greater_is_better=False,
        logging_steps=25,
        report_to="none",
        remove_unused_columns=False,
    )

    trainer = Seq2SeqTrainer(
        args=training_args,
        model=model,
        train_dataset=train_proc,
        eval_dataset=val_proc,
        data_collator=DataCollatorSpeechSeq2Seq(processor),
        compute_metrics=compute_metrics,
        processing_class=processor.feature_extractor,
        callbacks=[EarlyStoppingCallback(early_stopping_patience=2)],
    )

    baseline_metrics = trainer.evaluate(test_proc, metric_key_prefix="baseline_test")
    train_result = trainer.train(resume_from_checkpoint=resume_from_checkpoint)
    eval_metrics = trainer.evaluate(test_proc, metric_key_prefix="test")

    adapter_dir = out_path / "adapter"
    model.save_pretrained(str(adapter_dir))
    processor.save_pretrained(str(adapter_dir))

    dep_versions = collect_dependency_versions()
    (adapter_dir / "training_config.json").write_text(json.dumps(cfg, indent=2), encoding="utf-8")
    (adapter_dir / "dependency_versions.json").write_text(json.dumps(dep_versions, indent=2), encoding="utf-8")
    (adapter_dir / "dataset_provenance.json").write_text(json.dumps(provenance, indent=2), encoding="utf-8")
    (adapter_dir / "eval_metrics.json").write_text(
        json.dumps({"baseline": baseline_metrics, "fine_tuned": eval_metrics}, indent=2),
        encoding="utf-8",
    )

    manifest = export_manifest(str(adapter_dir), model_version=cfg.get("version", "1.0.0"), base_model=model_id)

    summary = {
        "model_name": cfg.get("model_name", "framora_asr"),
        "version": cfg.get("version", "1.0.0"),
        "base_checkpoint": model_id,
        "checkpoint_hash": manifest["checkpoint_hash"],
        "baseline_metrics": baseline_metrics,
        "train_metrics": train_result.metrics,
        "test_metrics": eval_metrics,
        "provenance": provenance,
        "dependency_versions": dep_versions,
        "adapter_dir": str(adapter_dir),
    }
    (out_path / "training_summary.json").write_text(json.dumps(summary, indent=2), encoding="utf-8")
    return summary


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Train FRAMORA Whisper Tiny LoRA ASR")
    parser.add_argument("--config", default="framora-ai/configs/framora_asr_v1.json")
    parser.add_argument("--output-dir", default="framora-ai/checkpoints/framora_asr_v1")
    parser.add_argument("--resume", default=None)
    args = parser.parse_args()
    result = train(args.config, args.output_dir, resume_from_checkpoint=args.resume)
    print(json.dumps(result, indent=2))
