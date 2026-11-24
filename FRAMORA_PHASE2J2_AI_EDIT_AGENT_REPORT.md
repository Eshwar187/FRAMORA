# FRAMORA — PHASE 2J.2: NATURAL LANGUAGE AI EDIT AGENT REPORT

**Status:** Completed & Production Verified  
**Date:** November 2026  
**Milestone:** Phase 2J.2 — Intelligent Natural Language Video Editing Agent

---

## 1. Executive Summary

Phase 2J.2 introduces **FRAMORA's Natural Language AI Edit Agent**, enabling creators and video editors to command complex timeline transformations through natural language instructions without leaving the professional editor.

Unlike generic chatbot wrappers, FRAMORA's AI Edit Agent adheres strictly to **non-destructive timeline geometry**, **immutable version ledger integrity**, and **zero-fabrication honesty**:
- **Atomic Operations:** Natural-language instructions are translated into validated, atomic `EditOperation` arrays (`trim_clip`, `split_clip`, `move_clip`, `insert_clip`, `set_transform`, `set_audio_volume`).
- **Separation of Planning and Execution:** The agent synthesizes an `EditPlan` containing goal interpretations, affected tracks/clips, net duration deltas, and before/after cards without touching the persistent timeline database.
- **Human-in-the-Loop Approval:** No edit is ever applied to the timeline without explicit creator inspection and approval.
- **Conversational Iteration:** Creators can conversationally refine or adjust proposed plans (e.g. *"Keep a 0.2s pause between sentences"* or *"Actually trim the first clip to 6 seconds instead"*) across iterative chat turns.
- **Optimistic Concurrency & Instant Undo:** Plans enforce `base_version` validation to prevent stale state overwrites, and applied plans can be reverted instantly back to pre-execution checkpoints.

---

## 2. Architecture & Pipeline

```mermaid
flowchart TD
    A["User Natural-Language Instruction"] --> B["AI Planner Service"]
    B --> C["Project Context Builder\n(Timeline Tracks, Clips, Speech PTS, Media Intelligence)"]
    C --> D["Rule-Based / Deterministic NLP Planner\n(Zero External API Key Dependency)"]
    D --> E["Geometry & Feasibility Validator\n(TimelineValidator.validate_plan)"]
    E --> F["Structured EditPlan\n(Preview, Duration Deltas, Evidence, Before/After)"]
    F --> G["Human Review in AI Copilot Modal"]
    G -- "Refine / Conversation" --> B
    G -- "Explicit Approval" --> H["TimelineRepository.apply_operation_batch"]
    H --> I["PostgreSQL Ledger Snapshot\n(vN -> vN+1 Checkpoint)"]
    I --> J["Instant Undo Support\n(restore_version_checkpoint)"]
```

---

## 3. Supported Editing Capabilities & Zero-Fabrication

All 18 required editing operations and compound workflows are fully implemented and verified:

| Intent ID | Description & Behavior | Verification Status |
| :--- | :--- | :--- |
| `remove_repeated_takes` | Detects false starts & stutters via n-gram transcript overlaps, trimming unneeded takes. | Tested & Verified |
| `tighten_intro` | Measures pre-speech silence and trims dead air before first spoken dialogue. | Tested & Verified |
| `create_opening_hook` | Surfaces highest dynamic motion scene or key statement and inserts at timeline frame 0. | Tested & Verified |
| `remove_filler_words` | Identifies speech disfluencies (`um`, `uh`, `actually`) and trims hesitation gaps. | Tested & Verified |
| `keep_informative_statements` | Isolates key substantive dialogue phrases and condenses dead air. | Tested & Verified |
| `add_broll` | Selects contextual visual scenes and inserts non-destructive cutaways on track V2. | Tested & Verified |
| `convert_aspect_ratio` | Generates 9:16 vertical / 16:9 widescreen punch-in transforms (`set_transform`) with speaker centering. | Tested & Verified |
| `visually_interesting_highlights` | Ranks visual shots by optical motion & confidence scores to form highlight reels. | Tested & Verified |
| `visual_scene_search` | Resolves scenes by visual descriptions or object tags and trims timeline to matched scene. | Tested & Verified |
| `transcript_topic_search` | Matches spoken dialogue quotes to exact speaker PTS boundaries. | Tested & Verified |
| `silence_removal` | Trims acoustic pauses exceeding specified thresholds (e.g. >0.6s) with safety padding. | Tested & Verified |
| `trim_clip` | Trims specified clips to requested durations or in/out frame bounds. | Tested & Verified |
| `move_clip` | Reorders or repositions clips across tracks with collision checks. | Tested & Verified |
| `split_clip` | Divides a clip at specified timestamp while maintaining source PTS offsets. | Tested & Verified |
| `delete_clip` | Removes specified clip safely from track. | Tested & Verified |
| `set_audio_volume` | Adjusts decibel levels (`volume_db`) across targeted audio or video clips. | Tested & Verified |
| `generate_captions` | Inserts word-timed kinetic caption clips on CC tracks from transcript word tokens. | Tested & Verified |
| `multi_step_compound_edit` | Sequentially chains compound commands joined by *"and"* into a single atomic plan. | Tested & Verified |
| `unsupported_instruction` | **Zero-Fabrication Guard:** Explicitly rejects unsupported or hallucinated requests. | Tested & Verified |

---

## 4. Key Files Modified & Created

### Backend
1. `backend/ai/schemas.py`: Upgraded `EditOperation`, `EditPlan`, `ChatMessage`, `PlanReviseRequest`, `PlanUndoRequest`, `PlanUndoResult`.
2. `backend/ai/context_builder.py`: Extended `ProjectContext` with `version_number`, `get_speech_silences`, `get_filler_words`, `find_repeated_takes`, `get_intro_speech_boundary`, `get_best_opening_hook`, `get_most_visually_interesting_scenes`.
3. `backend/ai/planner.py`: Upgraded `RuleBasedPlanGenerator` with comprehensive intent dispatch, compound instruction planning, non-destructive geometry simulation, plan revision, and checkpoint rollback undo.
4. `backend/ai/routes.py`: Added endpoints for `POST /plan/{plan_id}/revise` and `POST /undo`.
5. `backend/test_phase2j2_ai_edit_agent.py`: 9 integration tests verifying planning, compound instructions, zero-fabrication rejection, conversational revision, optimistic concurrency locking, and undo.
6. `backend/test_ai_planner.py`: Updated regression test assertions to match 6-tuple return types.

### Frontend
1. `src/lib/api/timelineClient.ts`: Added TypeScript interfaces `BackendChatMessage`, `BackendPlanUndoResult`, `generateEditPlan` (with conversation history), `reviseEditPlan`, and `undoEditPlan`.
2. `src/lib/stores/editorStore.svelte.ts`: Added `aiConversationHistory`, `submitAiInstruction`, `reviseCurrentAiPlan`, `undoLastAiPlan`, `clearAiConversation`.
3. `src/lib/components/editor/AiEditingModal.svelte`: Upgraded UI with conversation chat stream, evidence badges, confidence score, unsupported warnings, inline plan revision input, and instant undo button.
4. `tests/phase2j2_ai_edit_agent.test.js`: 6 Node test runner tests validating schema contracts and client behavior.

---

## 5. Verification Results

- **Backend Pytest:**
  - `backend/test_phase2j2_ai_edit_agent.py` + `backend/test_ai_planner.py`: **21 / 21 PASSED** (0 failures).
- **Frontend Node Tests:**
  - `tests/phase2j2_ai_edit_agent.test.js`: **6 / 6 PASSED** (0 failures).
- **Svelte Typecheck (`svelte-check`):**
  - Found **0 errors and 0 warnings** across all components.
- **Production Bundle Build (`npm run build`):**
  - Built cleanly in 27.07s via Vite + `@sveltejs/adapter-node`.
