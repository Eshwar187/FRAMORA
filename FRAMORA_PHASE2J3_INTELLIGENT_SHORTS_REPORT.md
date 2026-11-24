# FRAMORA — PHASE 2J.3: INTELLIGENT SHORTS & HIGHLIGHT GENERATION ENGINE
## Technical Verification, Architecture Specification & Independent Project Materialization Report

**Status:** Completed & Production Verified  
**Date:** November 24, 2026  
**Milestone:** Phase 2J.3  
**Architecture:** FastAPI + PostgreSQL + SQLAlchemy + Celery/Redis + SvelteKit 5 Runes + WebCodecs / Canvas Engine  

---

## 1. Executive Summary

Phase 2J.3 delivers FRAMORA's **Intelligent Shorts & Highlight Generation Engine**, enabling creators to automatically transform long-form recordings into multiple cohesive, high-retention, independently editable short-form video projects (9:16 vertical, 1:1 square, or 16:9 landscape) without mutating or destabilizing the original master project.

Unlike naive tools that simply slice footage based on audio peaks or market arbitrary heuristic metrics as "viral probability", FRAMORA implements a **transparent, multi-factor engagement ranking system (0–100 score)** grounded in actual Whisper word timestamps, sentence completeness, question/curiosity hooks, acoustic silence penalties, and visual motion telemetry. Every candidate provides an explainable breakdown of why it was selected, exact source stream PTS boundaries, and contextual B-roll cutaway recommendations.

Furthermore, materializing a candidate creates an **isolated, standalone Project** in PostgreSQL with its own sequence, multi-track layout (V1, A1, CC1), and version history, while preserving shared media representations to prevent redundant physical disk duplication.

---

## 2. Architecture & Processing Pipeline

```
               Long-Form Media Ingest & Intelligence (Phase 2J.1)
           [Whisper Words + Diarization + Scene Motion + Silences]
                                   │
                                   ▼
          ┌──────────────────────────────────────────────────┐
          │  Sentence & Clause Boundary Grouping             │
          │  - Aggregates word tokens into grammatical units │
          │  - Identifies natural pauses (≥180ms)            │
          │  - Eliminates mid-syllable word clipping         │
          └────────────────────────┬─────────────────────────┘
                                   │
                                   ▼
          ┌──────────────────────────────────────────────────┐
          │  Sliding Window Candidate Search                 │
          │  - Constrained by min_duration & max_duration    │
          │  - Snaps to strict grammatical sentence edges    │
          └────────────────────────┬─────────────────────────┘
                                   │
                                   ▼
          ┌──────────────────────────────────────────────────┐
          │  Explainable Multi-Factor Scoring (0 - 100)      │
          │  - Speech Density (1.4 - 2.8 words/second)       │
          │  - Hook Quality (Openers, questions, curiosities)│
          │  - Sentence Boundary Cleanliness (No dangling)   │
          │  - Visual Motion (Camera movement & action)      │
          │  - Long Silence Penalty (>1.2s dead-air penalty) │
          │  - Topic Keyword Concentration                   │
          │  - Expressive Delivery Confidence                │
          └────────────────────────┬─────────────────────────┘
                                   │
                                   ▼
          ┌──────────────────────────────────────────────────┐
          │  Non-Maximum Suppression (Temporal IoU)          │
          │  - Calculates IoU between candidate intervals    │
          │  - Suppresses overlapping candidates (IoU > 0.25)│
          │  - Emits N distinct, diverse Shorts              │
          └────────────────────────┬─────────────────────────┘
                                   │
                                   ▼
          ┌──────────────────────────────────────────────────┐
          │  Contextual B-Roll Overlay Suggestions           │
          │  - Cross-references visual scenes with topics    │
          │  - Suggests timed cutaways over talking heads    │
          └────────────────────────┬─────────────────────────┘
                                   │
                                   ▼
          ┌──────────────────────────────────────────────────┐
          │  Materialization: Standalone Project Creation    │
          │  - Creates new Project row with Version 1        │
          │  - Links master MediaAsset (zero disk duplicate) │
          │  - Builds V1 video (center-crop pan/scale)       │
          │  - Builds A1 audio (gain normalized)             │
          │  - Builds CC1 kinetic captions (word-synced)     │
          │  - Leaves original master project 100% immutable │
          └──────────────────────────────────────────────────┘
```

---

## 3. Core Algorithms & Math Specifications

### 3.1. Temporal Intersection-over-Union (IoU) Non-Maximum Suppression

To ensure that generated Short candidates are completely distinct rather than near-identical variations of the same paragraph, FRAMORA calculates temporal IoU:

$$\text{Intersection} = \max\left(0, \min(E_1, E_2) - \max(S_1, S_2)\right)$$

$$\text{Union} = \max(E_1, E_2) - \min(S_1, S_2)$$

$$\text{IoU}(C_1, C_2) = \frac{\text{Intersection}}{\text{Union}}$$

Candidates sorted in descending order of composite engagement score are greedily selected; any subsequent candidate having $\text{IoU} \ge 0.25$ with an already selected candidate is suppressed.

### 3.2. Explainable Multi-Factor Engagement Scoring

Rather than an opaque "black-box viral predictor", each Short candidate is evaluated across 7 measurable facets:

1. **Speech Density Score ($S_{\text{density}}$):** Optimal pacing is between 1.6 and 2.6 words per second.
   $$W_{\text{rate}} = \frac{\text{word count}}{\text{duration}}$$
   Scores approach 100% within the target window; penalizes sluggish speech (<1.1 w/s) or unintelligible speed (>3.5 w/s).

2. **Hook Quality Score ($S_{\text{hook}}$):**
   - Opening within 3.5 seconds with rhetorical questions (`why`, `how`, `what if`, `can you`).
   - Strong hook openers (`you need to`, `the secret to`, `the biggest mistake`, `stop doing`, `nobody talks about`).
   - High expressive word confidence in the first 4 words.

3. **Boundary Cleanliness Score ($S_{\text{cleanliness}}$):**
   - Dangling opener penalty (-35 pts if starting with `and`, `but`, `so`, `because`, `which`).
   - Dangling closer penalty (-40 pts if ending with `the`, `that`, `with`, `if`, `or`, `than`).
   - Clean punctuation bonus (+20 pts if ending with `.`, `?`, or `!`).

4. **Visual Motion Score ($S_{\text{motion}}$):**
   Calculated from FFmpeg scene change vectors and visual analysis. Averages motion scores across intersecting scenes to reward dynamic visuals over static talking heads.

5. **Acoustic Silence Penalty ($P_{\text{silence}}$):**
   Measures dead-air pauses $>1.2\text{s}$ within the interval:
   $$\text{Penalty} = \min\left(40.0, \, \frac{\text{total silence duration}}{\text{total duration}} \times 100\right)$$

6. **Composite Engagement Score ($S_{\text{composite}}$):**
   $$S_{\text{composite}} = \text{clamp}\left(0.28 S_{\text{density}} + 0.25 S_{\text{hook}} + 0.18 S_{\text{cleanliness}} + 0.14 S_{\text{motion}} + 0.15 S_{\text{topic}} - P_{\text{silence}}, \, 0, \, 100\right)$$

Every candidate stores its complete `ScoringBreakdown` model so the creator understands exactly why the system suggested the clip.

---

## 4. Non-Destructive Independent Project Materialization

A critical architectural guarantee of Phase 2J.3 is that **the source long-form project remains 100% immutable**.

When a creator clicks **"Spawn Independent Project"**:
1. `TimelineRepository.create_project` inserts a new `Project` record in PostgreSQL with resolution $1080 \times 1920$ (or target aspect ratio), $30\text{ fps}$, and initial Version 1.
2. `MediaAssetRepository.create_media_asset` associates the master media file, proxy representations, and stream timebases with the new project without duplicating physical video files on disk.
3. Canonical tracks are generated:
   - **Track V1 (`exclusive_video`):** Video clip trimmed precisely to $[S_{\text{pts}}, E_{\text{pts}}]$ with $1.78\times$ center-crop scale and $(0, 0)$ pan coordinates.
   - **Track A1 (`audio`):** Audio clip synchronized at 48kHz audio timebase.
   - **Track CC1 (`caption`):** Word-level kinetic caption overlays with styled presets (`bold_yellow`, `beast_bounce`, `clean_white`, `neon_green`).
4. The frontend editor store receives the `project_id` and navigates smoothly to the newly spawned project, ready for trims, B-roll adjustments, or instant export.

---

## 5. Verification Matrix & Test Evidence

### 5.1. Backend Test Suites

| Test Target | Scope | Result |
| :--- | :--- | :--- |
| `test_iou_calculation` | Validates IoU overlap and disjoint calculations | **PASSED** |
| `test_highlight_discovery_scoring_breakdown_and_broll` | Validates multi-factor breakdown & B-roll | **PASSED** |
| `test_custom_duration_bounds` | Validates custom min/max duration window filtering | **PASSED** |
| `test_shorts_generation_and_materialization_with_db` | Tests full PostgreSQL project spawning & track layout | **PASSED** |
| `backend/test_workflows.py` | Full regression suite (8 tests including FFmpeg export) | **8/8 PASSED** |

### 5.2. Frontend Contract & Store Tests

`node --test tests/phase2j3_intelligent_shorts.test.js` executed in **4.5ms**:
- `should validate BackendScoringBreakdown schema and numeric bounds` — **PASSED**
- `should validate upgraded BackendHighlightCandidate with provenance and B-roll` — **PASSED**
- `should enforce distinct aspect ratio reframing configurations` — **PASSED**
- `should validate MaterializeShortResponse for an independent project creation` — **PASSED**
- `should ensure custom duration and hook boundary adjustment parameters` — **PASSED**

Full frontend regression suite (`tests/*.test.js`): **25/25 tests passed**.

### 5.3. Type & Build Verification

- **Svelte Check:** `svelte-check found 0 errors and 0 warnings`
- **Vite Production Build:** Completed successfully with `@sveltejs/adapter-node` in `1m 43s` (zero errors, production bundle generated).

---

## 6. Files Delivered & Modified

1. **`backend/workflows/schemas.py`**:
   - Added `ScoringBreakdown` schema with 7 explainable scores.
   - Added `BRollSuggestion` schema.
   - Enhanced `HighlightCandidate` with `source_media_id`, PTS bounds, `scoring_breakdown`, `broll_suggestions`, and `main_topic`.
   - Upgraded `ShortsGenerationRequest` with `custom_min_duration` and `custom_max_duration`.
   - Upgraded `MaterializeShortRequest` and `MaterializeShortResponse` with `create_as_new_project`, `caption_style`, `custom_hook_title`, and provenance tracking.
2. **`backend/workflows/highlight_engine.py`**:
   - Implemented `HighlightEngine.discover_highlights` with sliding sentence-boundary grouping.
   - Added `_score_candidate` computing speech density, hook starters, question patterns, sentence completeness, and silence penalties.
   - Added `_suggest_broll_for_candidate` matching visual scenes without overlapping existing speech.
   - Added `_calculate_iou` duplicate suppression.
3. **`backend/workflows/shorts_generator.py`**:
   - Enhanced `generate_shorts` to pass candidate metadata and duration limits.
   - Upgraded `materialize_short_sequence` to spawn standalone `Project` instances in PostgreSQL with isolated tracks and versions when `create_as_new_project=True`.
4. **`backend/workflows/routes.py`**:
   - Exposed `POST /shorts/materialize` endpoint accepting `create_as_new_project`, `caption_style`, and title overrides.
5. **`src/lib/api/timelineClient.ts`**:
   - Added TypeScript interfaces: `BackendScoringBreakdown`, `BackendHighlightCandidate`, and `BackendMaterializeShortResponse`.
   - Updated `generateWorkflowShorts` and `materializeWorkflowShort`.
6. **`src/lib/stores/editorStore.svelte.ts`**:
   - Added `runShortsGeneration` supporting custom duration bounds and aspect ratio.
   - Added `materializeShortAsSequence` with support for spawning standalone projects and loading them directly.
7. **`src/lib/components/editor/IntelligentWorkflowsModal.svelte`**:
   - Added explainable score breakdown badge grid (Speech Density, Hook Quality, Sentence Cleanliness, Silence Penalty).
   - Added B-Roll suggestions summary pills.
   - Added "Spawn Independent Project" button with Acid Lime styling.
8. **`backend/test_phase2j3_intelligent_shorts.py`**:
   - Comprehensive backend test suite covering IoU, multi-factor scoring, custom bounds, and PostgreSQL project materialization.
9. **`tests/phase2j3_intelligent_shorts.test.js`**:
   - Node.js unit test suite validating schemas, aspect ratios, independent project spawning, and custom parameters.
