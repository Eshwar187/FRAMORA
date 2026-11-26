"""
FRAMORA ASR — Checkpoint Export, Provenance Bundler & Load Verifier.
Computes deterministic SHA-256 checkpoint hashes, writes version_manifest.json,
and optionally verifies that the exported PEFT adapter loads cleanly for inference.
"""

import argparse
import hashlib
import json
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List


def compute_directory_sha256(directory: Path) -> Dict[str, Any]:
    file_hashes: Dict[str, str] = {}
    h_all = hashlib.sha256()
    for p in sorted(directory.rglob("*")):
        if not p.is_file() or p.name == "version_manifest.json":
            continue
        rel = p.relative_to(directory).as_posix()
        h_file = hashlib.sha256()
        with open(p, "rb") as f:
            for chunk in iter(lambda: f.read(65536), b""):
                h_file.update(chunk)
        digest = h_file.hexdigest()
        file_hashes[rel] = digest
        h_all.update(f"{rel}:{digest}\n".encode("utf-8"))
    return {"checkpoint_hash": h_all.hexdigest(), "files": file_hashes}


def export_manifest(
    checkpoint_dir: str,
    model_version: str = "1.0.0",
    base_model: str = "openai/whisper-tiny",
) -> Dict[str, Any]:
    ckpt_path = Path(checkpoint_dir)
    if not ckpt_path.exists():
        raise FileNotFoundError(f"Checkpoint directory does not exist: {checkpoint_dir}")

    required_files: List[str] = ["adapter_config.json"]
    missing = [f for f in required_files if not (ckpt_path / f).exists()]
    if missing:
        raise FileNotFoundError(f"Missing required PEFT adapter files in {checkpoint_dir}: {missing}")

    hashes = compute_directory_sha256(ckpt_path)
    manifest: Dict[str, Any] = {
        "model_name": "framora_asr",
        "model_version": model_version,
        "base_checkpoint": base_model,
        "checkpoint_hash": hashes["checkpoint_hash"],
        "files": hashes["files"],
        "exported_at": datetime.now(timezone.utc).isoformat(),
    }

    for meta_file, key in [
        ("training_config.json", "training_config"),
        ("dependency_versions.json", "dependency_versions"),
        ("dataset_provenance.json", "dataset_provenance"),
        ("eval_metrics.json", "eval_metrics"),
    ]:
        meta_path = ckpt_path / meta_file
        if meta_path.exists():
            manifest[key] = json.loads(meta_path.read_text(encoding="utf-8"))

    manifest_path = ckpt_path / "version_manifest.json"
    manifest_path.write_text(json.dumps(manifest, indent=2), encoding="utf-8")
    return manifest


def verify_checkpoint_load(checkpoint_dir: str, base_model: str = "openai/whisper-tiny") -> Dict[str, Any]:
    from peft import PeftModel
    from transformers import WhisperForConditionalGeneration, WhisperProcessor

    ckpt_path = Path(checkpoint_dir)
    processor = WhisperProcessor.from_pretrained(
        str(ckpt_path) if (ckpt_path / "preprocessor_config.json").exists() else base_model
    )
    base = WhisperForConditionalGeneration.from_pretrained(base_model)
    model = PeftModel.from_pretrained(base, str(ckpt_path))
    model.eval()
    return {
        "loaded": True,
        "checkpoint_dir": str(ckpt_path),
        "base_model": base_model,
        "vocab_size": len(processor.tokenizer),
    }


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Export FRAMORA ASR checkpoint manifest")
    parser.add_argument("--checkpoint-dir", required=True)
    parser.add_argument("--version", default="1.0.0")
    parser.add_argument("--base-model", default="openai/whisper-tiny")
    parser.add_argument("--verify-load", action="store_true")
    args = parser.parse_args()
    out = export_manifest(args.checkpoint_dir, args.version, args.base_model)
    if args.verify_load:
        out["load_verification"] = verify_checkpoint_load(args.checkpoint_dir, args.base_model)
    print(json.dumps(out, indent=2))
