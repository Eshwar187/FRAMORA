# Model Card — FRAMORA ASR (`framora_asr_v1`)

## Overview
- **Model Name:** `framora_asr`
- **Target Version:** `1.0.0`
- **Base Model:** `openai/whisper-tiny` (39M parameters)
- **Adaptation Method:** PEFT LoRA (`r=16`, `lora_alpha=32`, `lora_dropout=0.05`, `target_modules=["q_proj", "v_proj"]`)
- **Current Training Status:** **NOT YET TRAINED ON GPU** — training scripts, config, export manifest generator, evaluation harness, and inference server are implemented; no trained adapter checkpoint exists in `framora-ai/checkpoints/framora_asr_v1/` yet because the build host has no CUDA GPU and no `transformers`/`peft` runtime installed.

## Dataset Provenance & Licensing
- **Primary:** `openslr/librispeech_asr` (`clean` split) — License: **CC-BY-4.0** (ungated).
- **Secondary:** `mozilla-foundation/common_voice_17_0` — License: **CC0-1.0**.
- Deterministic `train` / `val` / `test` split (`seed=42`) prevents train/test contamination.

## Intended Use & Limitations
- Designed for 16 kHz mono English speech transcription with word-level/segment-level timestamps for FRAMORA's non-destructive caption pipeline.
- Must run in a separate inference worker (`FRAMORA_ASR_ENDPOINT_URL`), **never** inside Render Free's 512 MB FastAPI web process.
- Metrics (WER, CER, punctuation recall, condition slices) will only be populated after executing `framora-ai/asr/train_whisper_lora.py` + `evaluate_asr.py` on a Colab/Kaggle GPU.
