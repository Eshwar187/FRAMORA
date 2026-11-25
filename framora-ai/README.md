# FRAMORA AI — Hybrid Model Development Workspace

Dedicated training, evaluation, and inference workspace for FRAMORA's hybrid AI engine.
Kept strictly isolated from `backend/requirements.txt` so the 512 MB Render API remains lightweight.

## Workstreams

1. **HighlightNet v1** (`models/highlightnet.py`): Custom temporal 1D-Conv + BiGRU + attention network trained from scratch on sequence-level acoustic, lexical, and visual-scene features.
2. **B-roll Ranker v1** (`models/broll_ranker.py`): Custom neural ranking head trained with positive/negative dialogue-to-B-roll pairs using margin ranking + BCE loss.
3. **FRAMORA ASR** (`notebooks/03_framora_asr_whisper.ipynb`): Fine-tuning `openai/whisper-tiny` / `whisper-small` with LoRA/PEFT on open speech subsets in Google Colab / Kaggle free GPU.
4. **FRAMORA Vision** (`notebooks/04_framora_vision.ipynb`): Fine-tuning lightweight pretrained vision encoder (`google/vit-base-patch16-224` / `mobilenet_v3_small`) for scene/action classification & B-roll tagging in Colab / Kaggle free GPU.
5. **Edit Intelligence** (`models/edit_intelligence.py`): Hybrid orchestrator combining neural HighlightNet / B-roll Ranker predictions with FRAMORA's deterministic `TimelineValidator`.
