# FRAMORA ASR v1 — Whisper Tiny LoRA Training & Execution Guide

This directory contains the reproducible training, evaluation, checkpoint export, and standalone inference pipeline for **FRAMORA ASR v1** (`openai/whisper-tiny` + PEFT LoRA).

> **Important:** Do **not** install `framora-ai/requirements-training.txt` into `backend/requirements.txt`. Render Free's 512 MB web service must stay lightweight and call the trained model over `FRAMORA_ASR_ENDPOINT_URL`.

---

## 1. Files Overview
- `framora-ai/configs/framora_asr_v1.json` — Hyperparameters, LoRA config (`r=16, lora_alpha=32`), and dataset config.
- `framora-ai/requirements-training.txt` — Pinned Colab/Kaggle GPU training dependencies.
- `framora-ai/asr/prepare_dataset.py` — 16 kHz mono normalization, silence/duration validation, transcript deduplication, and speaker-grouped zero-leakage train/val/test splits.
- `framora-ai/asr/train_whisper_lora.py` — Baseline zero-shot evaluation + resumable LoRA training + held-out test evaluation + artifact export.
- `framora-ai/asr/evaluate_asr.py` — WER, CER, punctuation proxy, monotonic timestamp validation, and condition-slice reporting.
- `framora-ai/asr/export_checkpoint.py` — Deterministic SHA-256 `version_manifest.json` generator + independent adapter reload verification (`--verify-load`).
- `framora-ai/asr/infer.py` — Chunked long-audio inference, silence/corrupt audio detection, word/segment timestamps, `model_version` & `checkpoint_hash`.
- `framora-ai/asr/serve.py` — Standalone FastAPI worker for `FRAMORA_ASR_ENDPOINT_URL`.
- `framora-ai/notebooks/03_framora_asr_whisper.ipynb` — End-to-end Google Colab / Kaggle T4 GPU notebook.

---

## 2. Google Colab Free GPU Execution (T4 16 GB)
1. Open `framora-ai/notebooks/03_framora_asr_whisper.ipynb` in Google Colab (`Runtime -> Change runtime type -> T4 GPU`).
2. Run Cell 1 to verify CUDA/VRAM and install pinned dependencies.
3. In Cell 2, set `USE_GDRIVE = True` if you want checkpoints persisted to Google Drive across session disconnects.
4. Run Cells 3–8 in order.
5. To resume an interrupted run, set `RESUME_CHECKPOINT = "<path-to-checkpoint-dir>"` in Cell 6 (or pass `--resume <path>` to `train_whisper_lora.py`).

---

## 3. Kaggle Free GPU Execution (P100 / T4 x2)
1. Create a new Kaggle Notebook with **Accelerator: GPU T4 x2 (or P100)** and **Internet: On**.
2. Clone the repo and install training dependencies:
   ```bash
   git clone https://github.com/Eshwar187/FRAMORA.git
   cd FRAMORA
   pip install -q -r framora-ai/requirements-training.txt
   ```
3. Run the training & export CLI directly (outputs persist in `/kaggle/working/framora_asr_v1`):
   ```bash
   PYTHONPATH=framora-ai/asr python framora-ai/asr/train_whisper_lora.py \
     --config framora-ai/configs/framora_asr_v1.json \
     --output-dir /kaggle/working/framora_asr_v1
   ```
4. Verify independent adapter load & SHA-256 manifest:
   ```bash
   python framora-ai/asr/export_checkpoint.py \
     --checkpoint-dir /kaggle/working/framora_asr_v1/adapter \
     --version 1.0.0 \
     --verify-load
   ```
5. Download `/kaggle/working/framora_asr_v1/adapter` as a Kaggle Dataset or push to a private Hugging Face model repo.

---

## 4. Connecting Trained Model to FRAMORA Production
Once a real checkpoint is trained, verified, and hosted on an external worker running `framora-ai/asr/serve.py` (e.g. HF Spaces / dedicated GPU/CPU worker):
1. Set `FRAMORA_ASR_ENABLED=true`
2. Set `FRAMORA_ASR_ENDPOINT_URL=https://<your-worker>/transcribe`
3. Set `FRAMORA_ASR_API_KEY=<secret>`
4. Set `FRAMORA_ASR_MODEL_VERSION=1.0.0`
