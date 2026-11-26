"""
FRAMORA ASR — Checkpoint Export & SHA-256 Version Manifest Generator.
Computes deterministic SHA-256 checkpoint hashes and writes version_manifest.json.
"""

import argparse
import hashlib
import json
from datetime import datetime, timezone
from pathlib import Path
from typing import Dict, List


def compute_directory_sha256(directory: Path) -> Dict[str, str]:
    file_hashes: Dict[str, str] = {}
    h_all = hashlib.sha256()
    for p in sorted(directory.rglob("*")):
        if not p.is_file():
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


def export_manifest(checkpoint_dir: str, model_version: str = "1.0.0", base_model: str = "openai/whisper-tiny") -> dict:
    ckpt_path = Path(checkpoint_dir)
    if not ckpt_path.exists():
        raise FileNotFoundError(f"Checkpoint directory does not exist: {checkpoint_dir}")

    required_files: List[str] = ["adapter_config.json"]
    missing = [f for f in required_files if not (ckpt_path / f).exists()]
    if missing:
        raise FileNotFoundError(f"Missing required PEFT adapter files in {checkpoint_dir}: {missing}")

    hashes = compute_directory_sha256(ckpt_path)
    manifest = {
        "model_name": "framora_asr",
        "model_version": model_version,
        "base_checkpoint": base_model,
        "checkpoint_hash": hashes["checkpoint_hash"],
        "files": hashes["files"],
        "exported_at": datetime.now(timezone.utc).isoformat(),
    }
    manifest_path = ckpt_path / "version_manifest.json"
    with open(manifest_path, "w", encoding="utf-8") as f:
        json.dump(manifest, f, indent=2)
    return manifest


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Export FRAMORA ASR checkpoint manifest")
    parser.add_argument("--checkpoint-dir", required=True)
    parser.add_argument("--version", default="1.0.0")
    parser.add_argument("--base-model", default="openai/whisper-tiny")
    args = parser.parse_args()
    out = export_manifest(args.checkpoint_dir, args.version, args.base_model)
    print(json.dumps(out, indent=2))
