# FRAMORA AI — ONE-DAY HYBRID MODEL DEVELOPMENT SPRINT REPORT

**Date:** November 25, 2026  
**Workspace:** `framora-ai/` (isolated from Render's 512 MB API `backend/requirements.txt`)  

---

## 1. Consolidated Status Matrix

| Category | Components |
|---|---|
| **Implemented** | `framora-ai/` workspace, 5 reproducible JSON configs, source-video-level splitter (`datasets/manifest.py`), preprocessing (`datasets/preprocess.py`), checkpoint/registry utilities (`training/checkpoint_utils.py`), 5 Colab/Kaggle notebooks (`notebooks/01`–`05`), PyTorch `HighlightNet`, PyTorch `BRollRanker`, `EditIntelligencePlanner`, unified `FramoraInferenceEngine`, FastAPI adapter (`backend/ai/hybrid_inference.py`). |
| **Actually Trained (From Scratch)** | **HighlightNet v1** (`framora-ai/checkpoints/highlightnet_v1/best.pt`) and **B-Roll Ranker v1** (`framora-ai/checkpoints/broll_ranker_v1/best.pt`) trained locally on CPU (`torch 2.11.0+cpu`). |
| **Fine-Tuned** | **None locally** (no local CUDA GPU; `transformers`/`peft`/`datasets` not installed locally). Colab/Kaggle GPU notebooks (`03_framora_asr_whisper.ipynb`, `04_framora_vision.ipynb`) are prepared and ready for free T4 GPU execution. |
| **Evaluated** | **HighlightNet v1** (84 held-out test windows / 14 source videos), **B-Roll Ranker v1** (156 held-out test pairs / 13 source videos), **Edit Intelligence** (deterministic interval & overlap rejection), and **FastAPI `/models/status`** endpoint. |
| **Integrated** | Unified `FramoraInferenceEngine` wired into `backend/ai/hybrid_inference.py` and exposed at `GET /api/v2/projects/{project_id}/ai/models/status` without loading PyTorch at API startup (`'torch' not in sys.modules`). |
| **Not Completed** | Live GPU fine-tuning runs of **FRAMORA ASR (Whisper LoRA)** and **FRAMORA Vision (MobileNetV2)**, and training HighlightNet/B-Roll Ranker on large-scale human-annotated video corpora (TVSum/SumMe/ActivityNet) in Colab. |

---

## 2. Per-Model Technical Breakdown

### 1. HighlightNet v1 (`from_scratch`)
- **Dataset Source & Licence:** `FRAMORA HighlightNet v1 Synthetic Feature Benchmark` (`MIT (Internal Benchmark)`), 720 windows across 120 source videos (`train`: 486 / 81 videos, `val`: 150 / 25 videos, `test`: 84 / 14 videos; zero source-video leakage verified).
- **Architecture:** `TemporalConvBiGRUAttention` (`Conv1d(16→64, k=3)` + `BatchNorm1d` + `GELU` + 2-layer `BiGRU(64)` + additive attention pooling + MLP head).
- **Training Configuration:** `framora-ai/configs/highlightnet_v1.json` — `seq_len=32`, `batch_size=32`, `epochs=25`, `AdamW(lr=1e-3, wd=1e-4)`, `BCEWithLogitsLoss`, AMP enabled on CUDA (disabled on CPU).
- **Training Status:** **Trained & Evaluated locally on CPU**.
- **Checkpoint Location:** `framora-ai/checkpoints/highlightnet_v1/best.pt` (and `latest.pt`).
- **Actual Test Metrics (`framora-ai/reports/highlightnet_v1_eval.json`):**
  - `loss`: `0.0319`, `accuracy`: `1.0`, `f1`: `1.0`, `precision`: `1.0`, `recall`: `1.0`, `roc_auc`: `1.0` *(Note: 1.0 reflects separability of the synthetic v1 benchmark; real-world TVSum/SumMe training in `01_highlightnet.ipynb` will yield realistic noisy metrics).*
- **Inference Test:** Verified via `FramoraInferenceEngine.predict_highlight_scores(...)` on held-out test samples (`pos_score > neg_score`, 32 attention weights returned).
- **Remaining Limitations:** Trained on synthetic feature benchmark rather than human-annotated TVSum/SumMe video frames.

### 2. B-Roll Ranker v1 (`from_scratch`)
- **Dataset Source & Licence:** `FRAMORA B-Roll Ranker v1 Synthetic Pair Benchmark` (`MIT (Internal Benchmark)`), 1,200 pairs across 100 source videos (`train`: 876 / 73 videos, `val`: 168 / 14 videos, `test`: 156 / 13 videos; zero source-video leakage verified).
- **Architecture:** `DualTowerBilinearRanker` (dialogue tower + B-roll tower + `[d, b, d*b, |d-b|]` interaction + 3-layer MLP ranking head).
- **Training Configuration:** `framora-ai/configs/broll_ranker_v1.json` — `batch_size=64`, `epochs=30`, `AdamW(lr=1.5e-3, wd=1e-4)`, `BCEWithLogitsLoss`.
- **Training Status:** **Trained & Evaluated locally on CPU**.
- **Checkpoint Location:** `framora-ai/checkpoints/broll_ranker_v1/best.pt` (and `latest.pt`).
- **Actual Test Metrics (`framora-ai/reports/broll_ranker_v1_eval.json`):**
  - `loss`: `0.3375`, `accuracy`: `1.0`, `f1`: `1.0`, `roc_auc`: `1.0`, `mrr`: `1.0`, `precision_at_3`: `1.0`.
- **Inference Test:** Verified via `FramoraInferenceEngine.rank_broll_candidates(...)` ranking positive test candidate above negative candidate.
- **Remaining Limitations:** Trained on synthetic dialogue/B-roll pair features; needs fine-tuning on real creator B-roll selections.

### 3. FRAMORA ASR (`lora_fine_tune`)
- **Dataset Source & Licence:** Target `mozilla-foundation/common_voice_17_0` (`CC0-1.0`).
- **Architecture:** `openai/whisper-tiny` + PEFT LoRA (`r=16`, `lora_alpha=32`, `q_proj`/`v_proj`).
- **Training Configuration:** `framora-ai/configs/framora_asr_v1.json` (`fp16=True`, `epochs=3`, `batch_size=16`).
- **Training Status:** **Not trained locally** (notebook `framora-ai/notebooks/03_framora_asr_whisper.ipynb` ready for Colab/Kaggle free T4 GPU).
- **Remaining Limitations:** Requires Colab/Kaggle GPU execution and WER evaluation.

### 4. FRAMORA Vision (`fine_tune`)
- **Dataset Source & Licence:** Target `ucf101_subset` (Academic/Research).
- **Architecture:** `google/mobilenet_v2_1.0_224` (`num_labels=10`).
- **Training Configuration:** `framora-ai/configs/framora_vision_v1.json` (`fp16=True`, `epochs=5`, `batch_size=32`).
- **Training Status:** **Not trained locally** (notebook `framora-ai/notebooks/04_framora_vision.ipynb` ready for Colab/Kaggle free GPU).
- **Remaining Limitations:** Requires Colab/Kaggle GPU execution and Top-1/Macro-F1 evaluation.

### 5. Edit Intelligence v1 (`hybrid`)
- **Architecture:** `EditIntelligencePlanner` combining HighlightNet + B-Roll Ranker scores with deterministic interval bounds and Track V2 non-overlap enforcement.
- **Training Status:** Deterministic validation layer active; tested end-to-end with `plan_hybrid_edits` (rejecting out-of-bounds highlights and overlapping B-roll intervals).

---

## 3. Verification Summary

- `pytest framora-ai/test_framora_ai_sprint.py -v`: **4 / 4 passed** (source-video split zero-leakage, HighlightNet & B-Roll Ranker inference, Hybrid Edit Intelligence validation, FastAPI `/models/status`).
- Clean `backend.main` + `GET /api/v2/projects/demo/ai/models/status` check: **200 OK** with `'torch' not in sys.modules`.
- `backend/requirements.txt` remains untouched (no PyTorch added to the 512 MB Render API).
