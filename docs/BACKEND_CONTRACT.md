# FRAMORA Video Ingestion & Processing API Contract

This document defines the formal API contract between the **FRAMORA SvelteKit Frontend** and the **FastAPI Ingestion Engine Backend**.

## Overview & Architecture

The ingestion pipeline handles large video files through a dual-phase architecture:
1. **Phase 1: Binary Chunk Streaming Upload**
   - Direct byte stream to server disk (`backend/uploads/`) with byte progress events via `XMLHttpRequest` / Fetch Streams.
   - Immediate MIME and extension validation.
   - Enforced maximum payload limit (default: `500MB`, configurable via `MAX_UPLOAD_SIZE_MB`).
2. **Phase 2: Multi-Stage Asynchronous Pipeline**
   - Background processing worker running 6 discrete, verified stages.
   - Real-time client polling (`GET /api/ingest/jobs/{job_id}`) or SSE streaming.
   - User-initiated cancellation (`POST /api/ingest/jobs/{job_id}/cancel`) with resource cleanup.

---

## Processing Stages

| Stage Index | Stage ID | Display Title | Description |
| :--- | :--- | :--- | :--- |
| **1** | `uploading` | Uploading Source Video | Streaming source bytes to server disk & container integrity validation |
| **2** | `extracting_audio` | Extracting Audio & Metadata | Demuxing 24-bit 48kHz audio track & container dimensions / frame rate |
| **3** | `transcribing` | Transcribing Speech with Whisper | Speech-to-text with Whisper checkpoints & phoneme-level lip synchronization |
| **4** | `detecting_highlights` | Finding Candidate Highlights | Multimodal attention analysis, inflection spikes & viral hook extraction |
| **5** | `preparing_previews` | Preparing Previews | Synthesizing 9:16 vertical crop previews and audio waveform peaks |
| **6** | `ready` | Ready for Review | Complete ingestion package synthesized; ready for creative studio editing |

---

## Endpoints

### 1. Health Check
- **`GET /api/health`**
- **Response `200 OK`**:
```json
{
  "status": "healthy",
  "service": "FRAMORA Ingest Engine",
  "version": "1.0.0",
  "max_upload_size_mb": 500
}
```

### 2. Video Upload & Ingestion Dispatch
- **`POST /api/ingest/upload`**
- **Content-Type**: `multipart/form-data`
- **Form Fields**:
  - `file`: Video binary file (`.mp4`, `.mov`, `.webm`, `.mkv`, `.avi`)
- **Status Codes**:
  - `202 Accepted`: File validated, stored, and background worker queued.
  - `400 Bad Request`: Unsupported file extension, invalid MIME type, or empty 0-byte file.
  - `413 Payload Too Large`: File exceeds `MAX_UPLOAD_SIZE_MB`.
- **Response `202 Accepted`**:
```json
{
  "job_id": "9b1deb4d-3b7d-4bad-9bdd-2b0d7b3dcb6d",
  "file_name": "Keynote_Interview_4K.mp4",
  "status": "processing",
  "message": "Upload received. Ingestion pipeline dispatched."
}
```

### 3. Ingestion Job Status Polling
- **`GET /api/ingest/jobs/{job_id}`**
- **Response `200 OK`**:
```json
{
  "job_id": "9b1deb4d-3b7d-4bad-9bdd-2b0d7b3dcb6d",
  "file_name": "Keynote_Interview_4K.mp4",
  "file_size_bytes": 50541440,
  "status": "processing",
  "current_stage": "transcribing",
  "stage_index": 3,
  "total_stages": 6,
  "progress_percent": 50,
  "error": null,
  "created_at": 1729000000.0,
  "elapsed_seconds": 5.4,
  "logs": [
    {
      "timestamp": "23:45:01",
      "stage": "uploading",
      "message": "Source video uploaded (49356 KB). Container validated.",
      "level": "info"
    },
    {
      "timestamp": "23:45:03",
      "stage": "extracting_audio",
      "message": "Extracting audio track (24-bit 48kHz PCM) and container metadata...",
      "level": "info"
    },
    {
      "timestamp": "23:45:05",
      "stage": "transcribing",
      "message": "Transcribing speech with Whisper-Large-v3-Turbo & phoneme alignment...",
      "level": "info"
    }
  ],
  "result": null
}
```

When `status` becomes `"ready"`, the `result` object is populated:
```json
{
  "result": {
    "id": "clip-9b1deb4d",
    "name": "Keynote_Interview_4K.mp4",
    "url": "http://localhost:8000/api/ingest/media/9b1deb4d-3b7d-4bad-9bdd-2b0d7b3dcb6d",
    "duration": 18.5,
    "width": 1920,
    "height": 1080,
    "fps": 60,
    "fileSize": "48.2 MB",
    "waveform": [18, 32, 54, 76, 92, ...],
    "waveformState": "ready",
    "captions": [
      {
        "id": "cap-ingest-1",
        "start": 0.3,
        "end": 4.2,
        "text": "Welcome to the high-velocity video creation studio.",
        "speaker": "Speaker A",
        "words": [
          { "word": "Welcome", "start": 0.3, "end": 0.7, "emphasis": false },
          { "word": "to", "start": 0.7, "end": 0.9, "emphasis": false }
        ]
      }
    ],
    "highlights": [
      {
        "id": "hl-ingest-1",
        "title": "The Kinetic Typography Breakthrough",
        "start": 4.5,
        "end": 14.5,
        "viralScore": 97.5,
        "hookText": "Every spoken phrase is synchronized with kinetic typography.",
        "retentionReason": "Strong core claim with visual proof triggers high initial retention."
      }
    ]
  }
}
```

### 4. Job Cancellation
- **`POST /api/ingest/jobs/{job_id}/cancel`**
- Aborts active background processing and removes temporary storage files.

---

## Running the Backend

To start the FastAPI backend:
```powershell
uv run --python 3.11 --with fastapi --with uvicorn --with python-multipart --with pydantic python backend/main.py
```
Or with standard pip:
```bash
pip install -r backend/requirements.txt
python backend/main.py
```
Default port: `8000` (CORS enabled for SvelteKit at `5173`).
