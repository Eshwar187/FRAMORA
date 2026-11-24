<div align="center">

```
  ███████╗██████╗  █████╗ ███╗   ███╗ ██████╗ ██████╗  █████╗ 
  ██╔════╝██╔══██╗██╔══██╗████╗ ████║██╔═══██╗██╔══██╗██╔══██╗
  █████╗  ██████╔╝███████║██╔████╔██║██║   ██║██████╔╝███████║
  ██╔══╝  ██╔══██╗██╔══██║██║╚██╔╝██║██║   ██║██╔══██╗██╔══██║
  ██║     ██║  ██║██║  ██║██║ ╚═╝ ██║╚██████╔╝██║  ██║██║  ██║
  ╚═╝     ╚═╝  ╚═╝╚═╝  ╚═╝╚═╝     ╚═╝ ╚═════╝ ╚═╝  ╚═╝╚═╝  ╚═╝
```

### The Autonomous Creative NLE & AI Media Intelligence Platform

<p align="center">
  <strong>Transform long-form footage into viral vertical video with sub-frame PTS precision, real-time kinetic typography, acoustic speech intelligence, and zero-loss multi-track timeline editing.</strong>
</p>

<p align="center">
  <a href="https://github.com/Eshwar187/FRAMORA"><img src="https://img.shields.io/badge/version-2.1.0--PRODUCTION-D4FF00?style=for-the-badge&logoColor=black&labelColor=0C0C0E" alt="Version"></a>
  <a href="https://svelte.dev/"><img src="https://img.shields.io/badge/SvelteKit-5.0_(Runes)-FF3E00?style=for-the-badge&logo=svelte&logoColor=white&labelColor=0C0C0E" alt="SvelteKit 5"></a>
  <a href="https://fastapi.tiangolo.com/"><img src="https://img.shields.io/badge/FastAPI-0.115+-009688?style=for-the-badge&logo=fastapi&logoColor=white&labelColor=0C0C0E" alt="FastAPI"></a>
  <a href="https://ffmpeg.org/"><img src="https://img.shields.io/badge/FFmpeg-7.x_Engine-007808?style=for-the-badge&logo=ffmpeg&logoColor=white&labelColor=0C0C0E" alt="FFmpeg"></a>
  <a href="https://openai.com/research/whisper"><img src="https://img.shields.io/badge/Whisper-STT_Sub--frame-412991?style=for-the-badge&logo=openai&logoColor=white&labelColor=0C0C0E" alt="Whisper"></a>
  <a href="https://www.typescriptlang.org/"><img src="https://img.shields.io/badge/TypeScript-5.7-3178C6?style=for-the-badge&logo=typescript&logoColor=white&labelColor=0C0C0E" alt="TypeScript"></a>
</p>

<p align="center">
  <a href="#-key-features">Key Features</a> •
  <a href="#-system-architecture">System Architecture</a> •
  <a href="#-media-intelligence-engine">Media Intelligence</a> •
  <a href="#-studio-workbench">Studio Workbench</a> •
  <a href="#-quickstart-guide">Quickstart</a> •
  <a href="#-rest--websocket-api">API Reference</a> •
  <a href="#-security--auth">Security</a> •
  <a href="#-zero-fabrication-policy">AI Ethics</a>
</p>

---

</div>

## ✦ Overview

**FRAMORA** is a professional-grade, open-source creative video production platform designed for creators, studios, and autonomous video editing workflows. Unlike web video wrappers that rely on brittle CSS animations or third-party cloud blackboxes, FRAMORA implements a **true non-linear editing (NLE) architecture**:

- **PTS-Anchored Multi-Track Timeline**: All clip boundaries, transitions, and audio cuts bind directly to native video/audio Presentation Time Stamps (`start_pts` / `end_pts`), mathematically eliminating sample drift across frame rates.
- **Append-Only Immutable Ledger**: Every timeline change commits a cryptographically auditable delta to an append-only snapshot ledger, providing millisecond-level undo/redo and checkpoint restore.
- **Local Neural & Perceptual Intelligence**: Sub-frame speech recognition via OpenAI Whisper, FFmpeg editorial cut detection, acoustic pause clustering diarization, RMS silence analysis, and 512-dimensional vector similarity search.
- **Enterprise-Grade Security**: Argon2id password hashing, single-use refresh token rotation with token-family replay protection, HttpOnly Strict cookie guards, and tenant storage quota isolation.

---

## ✦ Key Features

### 🎬 Non-Linear Multi-Track Timeline (NLE)
- **Zero-Drift Audio & Video Sync**: Native stream timebase mapping (`1/90000` video, `1/48000` audio) prevents desync during cross-format editing.
- **Multi-Lane Hierarchy**: Distinct lanes for exclusive video (`V1`), overlays (`V2`), audio stems (`A1`, `A2`), captions (`CC1`), and graphical motion elements (`G1`).
- **Strict Transition Graph**: Supports adjacent non-destructive transitions (crossfades, dip-to-black, wipes) validated against temporal overlap constraints.
- **Live Waveform Envelope**: 100-peak RMS audio envelopes rendered synchronously beneath audio tracks for sample-accurate dialogue editing.

### 🧠 Advanced AI Media Intelligence Engine (Phase 2J.1)
- **Scene Boundary & Shot Classification**: Detects editorial cuts with FFmpeg (`gt(scene,0.3)`) and classifies shots into `close_up`, `medium_shot`, and `wide_shot`.
- **Temporal Scene-to-Transcript Alignment**: Automatically maps overlapping spoken transcript words to each visual scene, calculating spoken words count and attributing predominant speakers.
- **Acoustic Silence & Speech Density Profiler**: Measures sub-second acoustic pauses ($< -38 \text{ dBFS}$ for $\ge 0.5\text{s}$), dynamic range, and overall speech density percentage.
- **Multimodal Footage Search**: Natural-language search combining 512-dimensional spatial/color feature embeddings, concept tags, and aligned spoken dialogue with transparent confidence explanations (`hybrid`, `transcript_keyword`, `visual_tag`, `neural_embedding`).

### ⚡ Intelligent Creative Workflows (Phase 2F)
- **Viral Shorts Extraction**: Ranks high-engagement narrative segments using phoneme density, sentiment acceleration, and hook retention heuristics.
- **Dynamic Hook Evaluation**: Analyzes the critical first 3 seconds of footage for visual motion bursts and phonetic energy.
- **Smart Silence Stripper**: Removes acoustic gaps with customizable millisecond lead/trail padding for hyper-tight pacing.
- **Semantic B-Roll Matching**: Surfaces relevant contextual secondary shots matched against primary spoken transcript keywords.
- **Multi-Platform Vertical Safe-Zones**: Live canvas overlays showing engagement UI safe zones for **TikTok**, **Instagram Reels**, and **YouTube Shorts**.

### 🔒 Hardened Production Security (Phase 2H & 2I.5)
- **Argon2id Memory-Hard Cryptography**: Top-tier password hashing with adaptive salt and cost factors.
- **Token-Family Replay Defense**: Single-use refresh token rotation; replaying any spent token immediately invalidates the entire token family.
- **HttpOnly Cookie Architecture**: Secure, Strict-SameSite cookies immune to client-side XSS token theft.
- **Tenant Quota Telemetry**: Authoritative storage quota enforcement (5 GB tier default) with transactional byte counting.

---

## ✦ System Architecture

```mermaid
flowchart TD
    subgraph Client["Frontend Client (SvelteKit 5 + Runes)"]
        UI["Obsidian Creative UI<br/>(Plus Jakarta Sans + Acid Lime)"]
        Store["Editor Reactive State<br/>(editorStore.svelte.ts)"]
        Audio["WebAudio & Canvas Waveform Engine"]
        Preview["CFR 540p Canvas Player & Safe-Zones"]
    end

    subgraph Gateway["API & Real-time Layer (FastAPI)"]
        REST["REST API Endpoints<br/>(/api/v2/*)"]
        WS["WebSocket Operations Hub<br/>(/api/v2/ws)"]
        AuthGuards["Argon2id + JWT + Refresh Family Guard"]
    end

    subgraph Workers["Distributed Processing (Celery & Redis)"]
        Queue["Redis Task Broker"]
        Transcode["FFmpeg CFR 540p Proxy Generator"]
        AudioStem["48kHz PCM Stem & Peak Extractor"]
        WhisperSTT["OpenAI Whisper Speech Recognition"]
        SceneAI["FFmpeg Cut Detection & Image Profiler"]
        Aligner["Temporal Scene-to-Transcript Alignment"]
        AcousticAI["Audio Silence & RMS Energy Profiler"]
    end

    subgraph Storage["Authoritative Persistence & Media"]
        DB[("PostgreSQL / SQLite WAL<br/>Sequences, Clips, Segments, Words")]
        VectorStore[("512-Dim Vector Index<br/>Perceptual & Neural Embeddings")]
        MediaDisk[("Hierarchical Media Storage<br/>Proxies, Waveforms, Posters, Audio")]
    end

    UI --> Store
    Store --> REST
    Store <--> WS
    REST --> AuthGuards
    WS --> AuthGuards
    AuthGuards --> DB
    AuthGuards --> Queue
    Queue --> Transcode
    Queue --> AudioStem
    Queue --> WhisperSTT
    Queue --> SceneAI
    Queue --> Aligner
    Queue --> AcousticAI
    Transcode --> MediaDisk
    AudioStem --> MediaDisk
    WhisperSTT --> DB
    Aligner --> DB
    AcousticAI --> DB
    SceneAI --> VectorStore
```

---

## ✦ Studio Workbench Layout

FRAMORA's video editor delivers a dense, professional creative environment engineered with obsidian charcoal surfaces (`#0C0C0E`), subtle structural separators (`#27272A`), and restrained Acid Lime accents (`#D4FF00`):

```
┌────────────────────────────────────────────────────────────────────────────────────────┐
│  FRAMORA // Studio Workbench      Project: "Tech Keynote Master"      [Render & Export]│
├────────────────────┬───────────────────────────────────┬───────────────────────────────┤
│  MEDIA & ASSETS    │       VIEWPORT & SAFE ZONES       │  INSPECTOR & INTELLIGENCE     │
│                    │                                   │                               │
│  [Upload Footage]  │   ┌───────────────────────────┐   │  Selected Clip: Scene #002    │
│  ├─ Video_01.mp4   │   │                           │   │  Duration: 4.80s (144 frames) │
│  ├─ B_Roll_04.mov  │   │   [ 9:16 Vertical Safe ]  │   │  Shot Type: Close Up          │
│  └─ Audio_Stem.wav │   │   [ TikTok / Reels Mask]  │   │  Color Temp: Warm (62% Lum)   │
│                    │   │                           │   │  Dialogue:                    │
│  INTELLIGENCE      │   │                           │   │  "Today we introduce..."      │
│  ├─ Scenes (14)    │   └───────────────────────────┘   │                               │
│  ├─ Search Footage │   00:01:24:12 / 00:04:32:00       │  Acoustic Telemetry:          │
│  └─ Audio Profile  │   [⏪] [▶ Play] [⏸] [⏩] [Loop]  │  Speech Density: 84.2%        │
├────────────────────┴───────────────────────────────────┴───────────────────────────────┤
│  MULTI-TRACK TIMELINE (PTS-ANCHORED)                                   Zoom: [ - | + ] │
│  V2 [ Overlay ]  │         [ B-Roll: Laptop Cut ]                              │       │
│  V1 [ Master  ]  │ [ Clip 01: Intro ] [ Clip 02: Hook ] ─── [ Clip 03: Feature ]       │
│  A1 [ Audio   ]  │ |l|l||l|l|||ll||l|l||l|l|||ll||l|l||l|l|||ll||l|l||l|l|||ll||l|l│   │
│  CC [ Captions]  │ [ "Welcome to FRAMORA" ] ─── [ "Speed of Thought" ]                 │
└────────────────────────────────────────────────────────────────────────────────────────┘
```

---

## ✦ Media Intelligence Engine (Phase 2J.1)

The Media Intelligence Engine gives creators natural-language discovery over every second of raw footage:

```
Query: "creator demonstrating laptop with warm lighting"
Matches:
┌─────────────────────────────────────────────────────────────────────────────────┐
│ [Poster Frame]  Shot #003 (00:04.20 - 00:08.50)           [88% Match: HYBRID]   │
│                 Shot Type: Close Up | Lighting: Warm | Motion: 45%              │
│                 Explanation: Matched spoken dialogue ("laptop") & visual tags   │
│                 Dialogue: "Notice the timeline editor on the laptop screen..."  │
│                 [ Seek to Timeline (4.2s) ]                                     │
└─────────────────────────────────────────────────────────────────────────────────┘
```

### Multimodal Match Classifications

| Match Type | Badge | Description | Trigger Conditions |
| :--- | :--- | :--- | :--- |
| **Hybrid** | `HYBRID` | Spans both spoken dialogue & visual tags | Query matches transcript words and visual concept tags simultaneously |
| **Transcript Keyword** | `TRANSCRIPT` | Spoken phrase hit | Query matches words spoken during the shot via Whisper |
| **Visual Tag** | `VISUAL TAG` | Visual concept hit | Query matches detected scene tags (`laptop`, `warm lighting`, `close up`) |
| **Perceptual Vector** | `PERCEPTUAL` | Spatial/color similarity | 512-dim normalized feature vector cosine similarity $\ge 0.70$ |
| **Neural Foundation** | `NEURAL` | Zero-shot image-text similarity | Executed when OpenCLIP foundation models are active |

---

## ✦ Technology Stack

| Domain | Technologies |
| :--- | :--- |
| **Frontend Framework** | [SvelteKit 5](https://kit.svelte.dev/) (Svelte 5 Runes: `$state`, `$derived`, `$props`), [TypeScript 5.7](https://www.typescriptlang.org/) |
| **Styling & Design System** | [Tailwind CSS 4](https://tailwindcss.com/), Plus Jakarta Sans, JetBrains Mono, Obsidian Carbon Palette (`#0C0C0E`, `#D4FF00`) |
| **Backend API Server** | [FastAPI](https://fastapi.tiangolo.com/) (Python 3.12+), Pydantic v2, ASGI Lifespan, WebSocket Realtime Hub |
| **Media & Audio Engine** | [FFmpeg 7.x](https://ffmpeg.org/), `ffprobe`, PyWaveforms, NumPy, SciPy, Pillow, 2D FFT Spatial Analysis |
| **Speech & AI Transcription**| [OpenAI Whisper](https://github.com/openai/whisper) (Word-level timestamps, CPU/CUDA dynamic inference) |
| **Asynchronous Worker Queue**| [Celery](https://docs.celeryq.dev/), [Redis](https://redis.io/) (Task retry exponential backoff, cancellation checks) |
| **Database & ORM** | [SQLAlchemy 2.0](https://www.sqlalchemy.org/), SQLite WAL (Dev/Edge) & [PostgreSQL](https://www.postgresql.org/) (Production) |
| **Authentication & Security**| Argon2id, JWT (HS256/RS256), HttpOnly Cookies, Token Family Rotation, Replay Detection |

---

## ✦ Quickstart Guide

### Prerequisites

Ensure you have the following installed on your host system:
- **Node.js**: `v20.x` or higher ([Node.js Downloads](https://nodejs.org/))
- **Python**: `3.11`, `3.12`, or `3.14` ([Python Downloads](https://www.python.org/))
- **FFmpeg & FFprobe**: Must be available on your system `PATH` ([FFmpeg Downloads](https://ffmpeg.org/download.html))
- **Redis** *(Optional for local dev; required for Celery workers)*

---

### 1. Repository Setup

```bash
# Clone the repository
git clone https://github.com/Eshwar187/FRAMORA.git
cd FRAMORA
```

---

### 2. Backend Installation & Setup

```bash
# Navigate to backend directory
cd backend

# Create and activate virtual environment
python -m venv .venv

# On Linux/macOS:
source .venv/bin/activate
# On Windows (PowerShell):
.venv\Scripts\Activate.ps1

# Install dependencies
pip install -r requirements.txt

# Run initial database migration & verification
python -c "from db.init_db import init_database; init_database(); print('Database schema ready.')"

# Start the FastAPI development server
python -m uvicorn main:app --reload --host 0.0.0.0 --port 8000
```

*FastAPI interactive OpenAPI docs will be live at `http://localhost:8000/docs`.*

---

### 3. Frontend Installation & Setup

In a new terminal window:

```bash
# Install NPM dependencies
npm install

# Run frontend typecheck
npx svelte-check --tsconfig ./tsconfig.json

# Start SvelteKit development server
npm run dev
```

*Open your browser and navigate to `http://localhost:5173/`.*

---

### 4. Running the Celery Media Worker (Optional for Background Jobs)

```bash
cd backend
celery -A worker.celery_app worker --loglevel=info -P solo
```

---

## ✦ REST & WebSocket API

### Authentication Endpoints (`/api/v2/auth`)
- `POST /api/v2/auth/register`: Register studio account with Argon2id password hashing.
- `POST /api/v2/auth/login`: Authenticate and receive access token + HttpOnly refresh cookie.
- `POST /api/v2/auth/refresh`: Single-use refresh token rotation with replay detection.
- `POST /api/v2/auth/logout`: Invalidate current token family and clear session cookies.
- `POST /api/v2/auth/logout-all`: Revoke all sessions across all devices.
- `GET /api/v2/auth/me`: Fetch authenticated profile, studio name, and storage quota.
- `PUT /api/v2/auth/profile`: Update creator name, studio handle, and preferences.
- `POST /api/v2/auth/change-password`: Change password with existing password verification.

### Media Intelligence Endpoints (`/api/v2/projects/{project_id}`)
- `POST /search/footage`: Unified multimodal search querying visual composition and dialogue.
- `POST /search/scenes`: Visual scene search with aligned dialogue and match explanations.
- `POST /search/transcript`: Sub-frame word token and speaker utterance discovery.
- `GET /analysis/scenes`: Retrieve all detected scenes, shot classifications, and keyframes.
- `GET /analysis/audio`: Retrieve acoustic profile, speech density %, and silence regions.
- `GET /analysis/status`: Inspect model capability status and zero-fabrication disclosures.
- `POST /assets/{asset_id}/reindex`: Queue asset for complete re-indexing.

### WebSocket Realtime Operations (`/api/v2/ws`)

Connect to the project timeline room:
```json
// Client -> Server: Non-destructive clip split
{
  "type": "OPERATION",
  "project_id": "proj_a1b2c3d4",
  "client_version": 4,
  "operation": {
    "operation_type": "SPLIT_CLIP",
    "track_id": "track_v1",
    "clip_id": "clip_001",
    "split_timeline_frame": 72
  }
}

// Server -> Client: Atomic timeline commit
{
  "type": "OPERATION_COMMITTED",
  "version_number": 5,
  "change_summary": "Split clip 'Intro' at frame 72 on track V1",
  "snapshot": { ... }
}
```

---

## ✦ Testing & Quality Verification

FRAMORA maintains a comprehensive automated testing matrix covering Python backend services, database migrations, security invariants, and frontend Svelte state:

```bash
# 1. Run all backend pytest suites (Auth, Projects, Media, Settings, Intelligence)
python -m pytest -o pythonpath=backend backend/test_phase*.py

# 2. Run frontend unit & invariant tests
node tests/phase2i1_auth_frontend.test.js
node tests/phase2i3_editor_ux.test.js
node tests/phase2i4_media_export.test.js
node tests/phase2i5_account_settings.test.js
node tests/phase2j1_media_intelligence.test.js

# 3. Run full SvelteKit typecheck (ensures 0 errors, 0 warnings)
npx svelte-check --tsconfig ./tsconfig.json

# 4. Build production distribution
npm run build
```

---

## ✦ Zero-Fabrication AI Disclosure

FRAMORA operates under a strict **Zero Fabrication Policy**:

| Engine Component | Provider | Methodology | Nature |
| :--- | :--- | :--- | :--- |
| **Speech-to-Text** | OpenAI Whisper | Sub-frame phoneme & acoustic decoding | Neural Model (Local CPU/GPU) |
| **Scene Transition Detection** | FFmpeg Engine | `select='gt(scene,0.3)'` frame luminance diff | Deterministic Algorithm |
| **Shot Classification** | FRAMORA Vision | Spatial frequency gradient & variance ratio | Perceptual Image Processing |
| **Scene-Transcript Fusion** | FRAMORA Fusion | PTS interval intersection & dialogue mapping | Deterministic Mathematics |
| **Acoustic Silence Detection** | FRAMORA Audio | 100ms sub-second RMS energy windowing | Signal Processing |
| **Speech Density Profiler** | FRAMORA Audio | Non-silent duration ratio calculation | Deterministic Mathematics |
| **512-Dim Scene Embedding** | PyTorch / NumPy | 4x4 spatial grid histograms + color moments | Perceptual Feature Extractor |
| **OpenCLIP Foundation** | `open_clip` | Zero-shot ViT-B/32 multi-modal embedding | Optional Foundation Model |
| **Pyannote Diarization** | `pyannote.audio`| Neural acoustic voice print clustering | Optional Foundation Model |

*Features are only claimed when inference actually executes in the host environment. Optional models that are not installed or loaded are transparently reported as `UNAVAILABLE (OPTIONAL)` in all telemetry responses.*

---

## ✦ Directory Structure

```
ai-video/
├── backend/                        # FastAPI Backend Services
│   ├── auth/                       # Argon2id, JWT, Token Rotation & Security
│   ├── db/                         # SQLAlchemy 2.0 Models, Ledger & Migrations
│   ├── intelligence/               # Scene Detector, Audio Analyzer, Search Service
│   ├── worker/                     # Celery Tasks & FFmpeg Transcoding Pipelines
│   ├── main.py                     # ASGI Lifespan & Route Registration
│   └── test_phase*.py              # Comprehensive Pytest Suites
├── src/                            # SvelteKit 5 Frontend
│   ├── lib/
│   │   ├── api/                    # Typed Timeline & Intelligence HTTP Clients
│   │   ├── components/             # Editorial UI, SafeZoneGuides, Modals, Logo
│   │   │   ├── editor/             # Multi-Track NLE, Media Intelligence Modal
│   │   │   └── workspace/          # Project Manager, Account Settings, Header
│   │   ├── stores/                 # Svelte 5 Runes Stores (editorStore, authStore)
│   │   └── utils/                  # Timecode, Waveform, Formatting Utilities
│   └── routes/                     # SvelteKit File-Based Routing
│       ├── (auth)/login            # Split-Screen Cinematic Auth
│       ├── (auth)/register         # Creator Registration Experience
│       ├── workspace/              # Project Dashboard & Library
│       ├── editor/                 # Full Studio NLE Workbench
│       ├── media/                  # Unified Media Library
│       ├── exports/                # Delivery Queue & Export Center
│       └── settings/               # Account & Security Settings
├── tests/                          # Frontend Unit & Invariant Test Suites
├── static/                         # Sample Footage & Public Brand Assets
├── FRAMORA_PHASE*.md               # Detailed Engineering Phase Reports
└── README.md                       # Production Documentation
```

---

## ✦ License

FRAMORA is open-source software licensed under the [MIT License](LICENSE).

---

<div align="center">
  <sub>Engineered with precision for filmmakers, creators, and autonomous editing pipelines.</sub><br/>
  <strong>© 2026 FRAMORA INC. All rights reserved.</strong>
</div>
