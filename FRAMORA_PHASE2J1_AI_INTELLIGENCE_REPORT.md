# FRAMORA — PHASE 2J.1: ADVANCED AI MEDIA INTELLIGENCE ENGINE REPORT

## 1. Executive Summary

Phase 2J.1 delivers FRAMORA's unified, high-performance **Media Intelligence Engine**. This system powers natural-language footage search, contextual B-roll placement, automated shorts generation, and sub-frame editing workflows by fusing visual shot detection, Whisper word alignment, acoustic pause clustering, silence detection, and 512-dimensional perceptual embeddings into a cohesive, non-blocking media pipeline.

In accordance with FRAMORA core engineering guidelines, every component enforces a strict **Zero Fabrication Policy**: neural foundation models are used where genuinely available and optimized locally (e.g. OpenAI Whisper for STT), while deterministic mathematical and perceptual algorithms (FFmpeg scene detection, acoustic RMS energy windowing, spatial-color perceptual feature vectors) are transparently labeled with their exact provider and algorithm type, never falsely marketed as deep neural AI.

---

## 2. Architecture & Pipeline Overview

```
                      [ Raw Video Upload ]
                               │
               ┌───────────────┴───────────────┐
               ▼                               ▼
       [ 540p CFR Proxy ]             [ 48kHz WAV Stem ]
               │                               │
       [ Keyframe Poster ]             [ Waveform Peaks ]
               │                               │
               ▼                               ▼
     [ Scene Cut Detection ]        [ Whisper Speech-to-Text ]
     (gt(scene, 0.3) + Shots)       (Word Timestamps in PTS)
               │                               │
               │                               ▼
               │                    [ Speaker Segmentation ]
               │                    (Acoustic Turn Clustering)
               │                               │
               │                               ▼
               │                    [ Acoustic Intelligence ]
               │                    (Silence & Speech Density)
               │                               │
               └───────────────┬───────────────┘
                               ▼
            [ Temporal Scene-to-Transcript Alignment ]
            - Intersects visual shot boundaries with dialogue
            - Assigns spoken words count & predominant speaker
            - Synthesizes rich multimodal scene descriptions
                               │
                               ▼
            [ 512-Dim Vector Embedding Generation ]
            (Perceptual spatial grid histograms & color moments)
                               │
                               ▼
            [ Persistent Media Intelligence Record ]
            (PostgreSQL / SQLite WAL MediaSegments & Embeddings)
```

---

## 3. Core Engine Implementations

### 3.1 Scene Understanding & Shot Classification (`backend/intelligence/scene_detector.py`)
- **FFmpeg Scene Transition Filtering**: Utilizes `select='gt(scene,0.3)',metadata=print` to identify true editorial cuts at native stream PTS coordinates, enforcing a 1.5s minimum scene duration.
- **Adaptive Shot Subdivision**: For single-take footage or talking-head clips with few cuts, automatically generates 4–8 second shot intervals to ensure footage is thoroughly indexed and searchable.
- **Keyframe Extraction**: Extracts high-fidelity JPEG poster frames at representative timestamps (25% or golden ratio into each scene).
- **Perceptual Image Analysis**: Computes luminance, dynamic range/contrast, and color temperature (`warm`, `cool`, `neutral tone`).
- **Shot Composition Classification**: Categorizes shots into `close_up`, `medium_shot`, and `wide_shot` based on center-vs-perimeter variance and spatial edge intensity.
- **Temporal Scene-to-Transcript Alignment**: Overlaps word-level Whisper timestamps `[word.start, word.end]` with each scene boundary `[scene.start, scene.end]`. Populates:
  - `aligned_transcript`: Exact spoken dialogue in the scene.
  - `spoken_words_count`: Word count in the scene.
  - `speaker_id`: Predominant speaker attributed to the shot.
  - `visual_description`: Synthesized description combining shot composition and spoken dialogue.

### 3.2 Acoustic Intelligence & Silence Detection (`backend/intelligence/audio_analyzer.py`)
- **Sub-Second RMS Energy Windowing**: Analyzes the uncompressed 48kHz PCM audio stem in 100ms windows to calculate root-mean-square loudness in dBFS (`20 * log10(rms)`).
- **Silence Interval Detection**: Identifies continuous audio regions where energy falls below `-38.0 dBFS` for $\ge 0.5$ seconds, recording exact start and end timestamps.
- **Speech Density Calculation**: Measures the ratio of active speech to total timeline duration:
  $$\text{Speech Density} = \frac{\text{Duration} - \text{Total Silence}}{\text{Duration}} \times 100\%$$
- **Audio Health Categorization**: Classifies audio stem condition into `optimal` (standard broadcast range), `quiet` ($< -42 \text{ dBFS}$), or `hot` ($\ge -1 \text{ dBFS}$ clipping risk).
- **Heuristic Transcript Fallback**: If raw audio WAV is temporarily missing, derives deterministic silence gaps and speech density directly from word token PTS gaps.

### 3.3 Visual & Multimodal Vector Embeddings (`backend/intelligence/visual_analyzer.py`)
- **512-Dimensional Perceptual Embedding**: Generates unit-normalized 512-dimensional float vectors combining:
  1. Spatial 4×4 grid color histograms across 3 RGB channels (384 dimensions).
  2. Global color moments: mean, variance, and skewness per channel (9 dimensions).
  3. Spatial frequency representation via 2D FFT magnitude spectrum (119 dimensions).
- **Semantic Text Projection**: Maps natural language search queries into the 512-dimensional vector space using concept weighting aligned with spatial and color features.
- **Cosine Similarity Calculation**: Computes fast, normalized dot-product similarity between query vectors and visual scene keyframe vectors.

### 3.4 Multimodal Search Service (`backend/intelligence/search_service.py`)
- **Unified Querying Across Modalities**:
  - `search_visual_scenes`: Evaluates vector similarity, visual tags, and scene-aligned dialogue text.
  - `search_footage`: Unified multimodal endpoint returning visual scene matches alongside acoustic intelligence metrics.
  - `search_transcript`: Token-level and phrase-level speech search.
- **Transparent Match Classification**:
  - `hybrid`: Query matches both visual concept tags and spoken dialogue words.
  - `transcript_keyword`: Query matches words spoken in the scene.
  - `visual_tag`: Query matches detected visual concept tags.
  - `perceptual_embedding` / `neural_embedding`: Vector cosine similarity above threshold.
- **Match Explanations**: Generates clear, human-readable explanations (e.g. `Matched spoken dialogue ("pricing") and visual tags ("close up")`).

### 3.5 Asynchronous Pipeline Integration (`backend/worker/media_tasks.py`)
The media processing pipeline executes asynchronously in Celery:
1. Probe container formats & native stream timebases.
2. Transcode 540p CFR editing proxy.
3. Extract 48kHz uncompressed audio stem.
4. Generate 100-peak audio waveform envelope.
5. Capture poster thumbnail.
6. Run Whisper speech recognition for sub-frame word tokens.
7. Diarize speaker turns using acoustic pause clustering.
8. Run acoustic intelligence analysis (silence intervals & speech density).
9. Detect scene cut boundaries and temporally align spoken transcript dialogue to each scene.
10. Persist `MediaSegment` (types: `visual_scene`, `speaker_turn`, `silence`), `VisualSceneEmbedding`, and `TranscriptWord` records in a single transactional session.
11. Compute candidate highlights.

---

## 4. Frontend Experience: Media Intelligence Modal

The modal (`src/lib/components/editor/MediaIntelligenceModal.svelte`) has been completely polished with FRAMORA's obsidian design language:
- **Scenes Browser**:
  - Displays poster frame thumbnails with shot type pills (`Close Up`, `Medium Shot`, `Wide Shot`).
  - Shows motion percentage badges and timestamp ranges.
  - Displays aligned dialogue quotes with speaker attribution (`💬 Speaker 1 (14 words): "..."`).
  - "Seek to Source Time" button updates the timeline playhead instantly.
- **Footage Search**:
  - Instant search input with debounced querying.
  - Displays match percentage and match type pills (`Hybrid Match`, `Transcript Match`, `Visual Tag Match`).
  - Displays match explanation line explaining why the moment was selected.
  - Displays exact spoken transcript hits.
  - Single-click seeking to matched moment.
- **Audio Intelligence**:
  - Telemetry cards for Speech Density %, Silence Interval Count, Average RMS Level (dBFS), and Audio Health.
  - List of detected acoustic silence intervals with click-to-seek functionality.
- **Model Capabilities**:
  - Transparent listing of all 8 engine pipelines with status (`ACTIVE`, `FALLBACK`, `OPTIONAL (UNLOADED)`).
  - Explicit disclosure of algorithmic methods vs neural models.

---

## 5. Verification & Test Results

### 5.1 Backend Pytest Suite
```
backend/test_phase2i1_auth_integration.py .....                          [ 19%]
backend/test_phase2i2_project_management.py .....                        [ 38%]
backend/test_phase2i4_media_export.py .....                              [ 57%]
backend/test_phase2i5_account_settings.py ......                         [ 80%]
backend/test_phase2j1_media_intelligence.py .....                        [100%]

======================= 26 passed, 4 warnings in 10.56s =======================
```

### 5.2 Frontend Node Unit Tests
```
=== FRAMORA Phase 2J.1 Advanced AI Media Intelligence Test Suite ===

[Test 1] Testing Scene-to-Transcript Temporal Alignment & Shot Composition...
  ✔ Scene-to-transcript temporal alignment and shot classification verified.
[Test 2] Testing Acoustic Intelligence, Silence Intervals & Speech Density...
  ✔ Acoustic intelligence, silence intervals, and speech density verified.
[Test 3] Testing Multimodal Search Match Types & Transparent Explanations...
  ✔ Multimodal match classification and transparent explanations verified.
[Test 4] Testing Capability Transparency & Zero Fabrication Contract...
  ✔ Zero fabrication contract verified: active vs optional models reported faithfully.
[Test 5] Testing Seeking to Scene Boundaries & Silence Intervals...
  ✔ Timeline seeking verified for scenes and silence intervals.

======================================================
✔ ALL FRAMORA PHASE 2J.1 MEDIA INTELLIGENCE TESTS PASSED (5/5)
======================================================
```

### 5.3 Svelte Check
```
Loading svelte-check in workspace: c:\Users\eshwar\Desktop\ai-video
Getting Svelte diagnostics...

svelte-check found 0 errors and 0 warnings
```

### 5.4 Production Build
```
vite v6.4.5 building SSR bundle for production...
✓ 3645 modules transformed.
vite v6.4.5 building for production...
✓ 3659 modules transformed.
> Using @sveltejs/adapter-node
  ✔ done
✓ built in 59.88s
```

---

## 6. Deliverable Checklist
- [x] Scene-to-transcript temporal alignment implemented and tested.
- [x] Shot composition classification (`close_up`, `medium_shot`, `wide_shot`).
- [x] Acoustic analysis engine (`AudioAnalyzer`) measuring silence intervals, speech density %, and RMS levels.
- [x] Multimodal search returning `match_type` (`hybrid`, `transcript_keyword`, `visual_tag`, `neural_embedding`/`perceptual_embedding`) and `match_explanation`.
- [x] Asynchronous Celery pipeline updated to process speech, speaker turns, silence intervals, and aligned scenes.
- [x] REST endpoints for scenes, footage search, audio intelligence, and re-indexing.
- [x] Media Intelligence modal updated in Svelte with Scenes browser, Footage search, Audio telemetry, and Capability transparency.
- [x] 26 passing backend pytest tests.
- [x] 5 passing frontend unit tests in `tests/phase2j1_media_intelligence.test.js`.
- [x] Svelte check with 0 errors and 0 warnings.
- [x] Successful production build.
