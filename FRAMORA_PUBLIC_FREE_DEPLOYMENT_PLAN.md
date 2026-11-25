# FRAMORA — PUBLIC FREE-TIER DEPLOYMENT AUDIT & PLAN

**Document Version:** 1.0.0  
**Project:** FRAMORA (AI-Native Non-Destructive Video Editing SaaS)  
**Budgetary Ceiling:** ₹0.00 (Zero-Cost / Permanent Free Tier / No Custom Domain)  
**Date:** November 2026  
**Status:** Comprehensive Technical Feasibility Audit & Architecture Blueprint  

---

## EXECUTIVE SUMMARY & AUDIT VERDICT

This audit determines whether the complete, existing FRAMORA application (SvelteKit frontend, FastAPI backend, PostgreSQL database with `pgvector`, Redis broker, Celery worker pool, and FFmpeg/FFprobe video rendering engine) can be deployed as a publicly accessible, multi-user SaaS on currently available zero-cost infrastructure without paid hosting, custom domains, or Docker installation.

### Key Finding:
**A fully functional, zero-cost public deployment of FRAMORA is technically achievable under strict, realistic architectural partitioning**, but **cannot** run as a single naive server or single free web service. Free compute platforms impose severe restrictions (sleep on inactivity, 15-minute HTTP timeouts, 512 MB RAM ceilings, ephemeral local filesystems, zero free background worker tiers, and aggressive command quotas). 

To preserve FRAMORA's architecture without modifying existing core editing logic or paying hosting fees, the system must be deployed using a **Decoupled Free-Tier Topology**:
1. **Frontend:** Vercel (Free Hobby Tier) with `@sveltejs/adapter-auto` or `@sveltejs/adapter-vercel`.
2. **Database:** Supabase Managed PostgreSQL (Free Tier: 500 MB DB, native `pgvector`, pooling).
3. **Object Storage:** Cloudflare R2 (Free Tier: 10 GB storage, 0 egress fees, S3 API compatibility) or Supabase Storage (1 GB cap).
4. **API Gateway / Web Backend:** Render Free Web Service (512 MB RAM, sleeps after 15 min idle, 750 free instance hours/month).
5. **Redis / Message Broker:** Upstash Serverless Redis (Free Tier with high-heartbeat tuning) or Railway/Fly free allowance.
6. **Celery Worker & FFmpeg Execution:** Render does *not* offer free background workers. The only zero-cost, persistent compute environments capable of executing FFmpeg video transcoding with adequate RAM (>2 GB) are **Hugging Face Spaces (Docker/CPU-Basic: 2 vCPU, 16 GB RAM, 50 GB disk, free)** or **Fly.io ($5 monthly credit / 1x shared CPU with 512MB RAM)**.

---

## 1. COMPONENT FEASIBILITY CLASSIFICATION

Every required subsystem of FRAMORA has been audited against real platform constraints and classified into one of the four required categories:

| Component | Target Provider / Solution | Feasibility Classification | Core Reason / Limit |
|---|---|---|---|
| **1. SvelteKit Frontend** | Vercel (Hobby Free) | **FREE AND FEASIBLE** | Generous 100 GB/mo bandwidth, global edge CDN, native SvelteKit integration. 4.5 MB serverless payload limit requires client direct storage uploads. |
| **2. FastAPI Backend** | Render (Free Web Service) | **FREE WITH LIMITATIONS** | 512 MB RAM, sleeps after 15 min inactivity (50s cold start), 750 free instance hours/mo, ephemeral disk. API routes must be stateless. |
| **3. PostgreSQL & pgvector** | Supabase (Free Tier) | **FREE WITH LIMITATIONS** | 500 MB DB cap, `pgvector` pre-installed. Auto-pauses after 7 days of inactivity (requires weekly activity/ping to remain active). |
| **4. Redis & Celery Broker** | Upstash Redis (Free Tier) | **FREE WITH LIMITATIONS** | 500,000 commands/month limit. Celery polling/heartbeat must be throttled (`heartbeat=120`, `task_acks_late=True`) to avoid blowing quota in 3 days. |
| **5. FFmpeg / FFprobe Processing** | Hugging Face Spaces (CPU-Basic) | **FREE WITH LIMITATIONS** | Render has NO free background workers. HF Spaces provides 2 vCPU + 16 GB RAM for free, but disk is ephemeral and instances sleep on idle. |
| **6. Original Media Storage** | Cloudflare R2 / Supabase Storage | **FREE WITH LIMITATIONS** | Cloudflare R2 gives 10 GB free with zero egress fees. Supabase provides 1 GB free (5 GB egress). Local disk is ephemeral. |
| **7. Proxy Storage (720p/360p)** | Cloudflare R2 (Dedicated Bucket) | **FREE WITH LIMITATIONS** | Proxies consume ~10-25% of original media size. Must be stored in S3/R2 object storage to persist across container reboots. |
| **8. Rendered Export Storage** | Cloudflare R2 (`framora-exports`) | **FREE WITH LIMITATIONS** | Exported MP4s must immediately sync to R2 upon completion before worker container restarts or sleeps. |
| **9. Auth & Session Handling** | Existing JWT + Supabase DB | **FREE AND FEASIBLE** | Argon2 hashing, PyJWT access tokens, DB-backed refresh token family and revocation work seamlessly over remote Postgres. |
| **10. Owner / Admin Control** | Existing Phase 2K `/admin` | **FREE AND FEASIBLE** | RBAC, feature flags, audit logging, and maintenance mode operate directly through Postgres and Render without paid infrastructure. |

---

## 2. PROVIDER CANDIDATES: VERIFIED LIMITS & OFFICIAL REFERENCES

### Provider 1: Vercel (Frontend & Static Assets)
- **Plan:** Hobby (Personal Free Tier)
- **Bandwidth:** 100 GB/month
- **Serverless Invocations:** 1,000,000 invocations/month
- **Execution Timeout:** Max 300 seconds (5 minutes) for Hobby Fluid Compute functions
- **Request / Response Payload Limit:** **4.5 MB** strictly enforced. Any HTTP payload > 4.5 MB returns HTTP `413 FUNCTION_PAYLOAD_TOO_LARGE`.
- **WebSocket Behavior:** WebSockets terminate when function hits max execution duration (300 seconds). Not suitable for indefinite bi-directional sockets.
- **Commercial Usage:** Hobby tier is intended for non-commercial/personal use. For public beta testing and showcase, it is compliant, but commercial monetization requires Pro tier ($20/mo).

### Provider 2: Render (FastAPI Web Service)
- **Plan:** Free Web Service
- **Compute:** 0.1 vCPU, 512 MB RAM
- **Monthly Allowance:** 750 free instance hours per workspace per month (sufficient for exactly 1 web service running 24/7 in a 31-day month).
- **Inactivity Spin-Down:** Automatically suspends (sleeps) after **15 minutes of zero inbound traffic**.
- **Cold Start:** 50 to 60 seconds upon receiving an incoming HTTP request.
- **Filesystem:** **100% Ephemeral**. Any file written to local disk (`/storage`, `/uploads`) is destroyed on restart, redeploy, or spin-down.
- **Background Workers:** **NOT AVAILABLE ON FREE TIER**. Render requires a minimum $7/mo Starter plan for background workers.
- **Persistent Disks:** Not available on the free tier.

### Provider 3: Supabase (PostgreSQL, pgvector, Auth Storage)
- **Plan:** Free Tier (Up to 2 active projects)
- **Database Size:** **500 MB** storage cap (tables + indexes + vector embeddings).
- **Compute:** Shared Nano instance (0.5 GB RAM).
- **pgvector:** Fully supported out of the box (`CREATE EXTENSION IF NOT EXISTS vector;`).
- **Inactivity Pause:** **Projects auto-pause after 7 days of zero database requests**. Manual unpause via dashboard or external keepalive ping required.
- **Storage Buckets:** 1 GB total storage, 5 GB monthly egress.
- **Connection Pooling:** Built-in Supavisor pooling on port 6543 (transaction and session modes).

### Provider 4: Cloudflare R2 (Object Storage for Video Files)
- **Plan:** Free Tier
- **Storage Cap:** **10 GB-month** of Standard Storage.
- **Egress (Download Bandwidth):** **$0.00 (Zero Egress Fees permanently)**. Unlike AWS S3, streaming video to users incurs no bandwidth bills.
- **Operation Quotas:** 1,000,000 Class A operations/month (uploads, writes), 10,000,000 Class B operations/month (reads, downloads).
- **API Standard:** Fully AWS S3-compatible API (accessible via `boto3`, `@aws-sdk/client-s3`, or presigned URLs).

### Provider 5: Upstash Redis (Serverless Message Broker)
- **Plan:** Free Tier
- **Command Limit:** **500,000 commands per month** (hard cap or rate limited).
- **Max Storage:** 256 MB in memory.
- **Connection:** Standard Redis protocol over TLS (`rediss://...`) or REST API.
- **Celery Compatibility:** High caution required. Default Celery worker heartbeats and `BRPOP` polling consume ~30,000 commands/hour (exhausting 500k in ~16 hours). Worker transport options must be heavily tuned.

### Provider 6: Hugging Face Spaces (Celery Worker & FFmpeg Engine)
- **Plan:** CPU-Basic Free Tier
- **Compute:** **2 vCPU, 16 GB RAM, ~50 GB Ephemeral Root Disk**.
- **FFmpeg Support:** Full root/Debian package installation via Dockerfile (`apt-get install -y ffmpeg`).
- **Sleep Policy:** Auto-sleeps after inactivity; can be triggered/woken via webhook or light HTTP health endpoint.

---

## 3. AUDIT OF CRITICAL TECHNICAL QUESTIONS

### Q1: Can the existing SvelteKit application deploy without architectural changes?
**Answer: YES, with 1 adapter configuration update.**  
The SvelteKit application currently uses `@sveltejs/adapter-node` in `svelte.config.js`. For Vercel free deployment:
- Switch to `@sveltejs/adapter-auto` or `@sveltejs/adapter-vercel`.
- The frontend codebase uses standard Svelte 5 runes (`$state`, `$derived`), client-side fetch clients, and standard browser APIs which run identically on Vercel's Edge/Serverless platform.
- **Crucial limitation:** Because Vercel has a 4.5 MB request payload cap, user video uploads cannot be sent through SvelteKit server routes (`+server.ts`). They must either go to FastAPI directly or directly to Cloudflare R2 via presigned URLs.

### Q2: Can FastAPI run reliably on the proposed free infrastructure?
**Answer: YES, WITH COLD-START AND MEMORY CONSTRAINTS.**  
- FastAPI runs as a Free Web Service on Render (`uvicorn main:app --host 0.0.0.0 --port $PORT`).
- **Cold Starts:** If the studio has been idle for >15 minutes, the first user request will experience a 50–60 second delay while Render spins up the container.
- **Memory Ceiling:** With only 512 MB of RAM, FastAPI must **NOT** execute in-process FFmpeg rendering or large Whisper models. Heavy operations must be offloaded to workers.
- **Storage:** Local file writes are ephemeral. All permanent records must reside in PostgreSQL, and all media binaries must reside in object storage.

### Q3: Where will Celery workers run continuously?
**Answer: On Hugging Face Spaces (CPU-Basic) or Render Eager-Mode with strict caps.**  
- Render's Free tier does **not** allow background worker services.
- **Option A (Recommended Zero-Cost Worker):** Deploy a containerized Celery worker on **Hugging Face Spaces (Docker Space)**. It provides 2 vCPU and 16 GB RAM for free, easily accommodating Celery and FFmpeg encoding pipelines.
- **Option B (Zero-Worker Fallback / Synchronous Queue):** For minimal demo workloads, configure `CELERY_TASK_ALWAYS_EAGER=true` in FastAPI. However, this risks crashing Render's 512 MB memory limit if video transcoding exceeds 350 MB RAM.

### Q4: Can workers access Redis securely?
**Answer: YES.**  
- Upstash provides secure TLS endpoints (`rediss://default:token@region.upstash.io:6379`).
- Celery natively supports TLS Redis brokers (`broker_use_ssl={'ssl_cert_reqs': None}`).
- Redis communication is encrypted in transit across cloud boundaries.

### Q5: Where will original videos be stored?
**Answer: In Cloudflare R2 Object Storage (10 GB Free Tier).**  
- Render and Vercel filesystems are completely ephemeral. Any local `/uploads` folder is erased on every container restart.
- Original video assets must be uploaded to a Cloudflare R2 bucket (`framora-originals`) or Supabase Storage bucket.
- Cloudflare R2 is vastly superior for video because it charges **$0.00 for outbound bandwidth (zero egress fees)**.

### Q6: How will large uploads work?
**Answer: Via S3-Compatible Presigned URLs or Direct Stream to FastAPI.**  
- **Vercel limitation:** Vercel rejects bodies > 4.5 MB. Users cannot upload videos through Vercel.
- **Render limitation:** Render web services can accept larger HTTP bodies (up to FRAMORA's configured 500 MB limit), but long uploads over slow connections risk timing out (Render HTTP timeout is 100 seconds).
- **Production Free Pattern:**
  1. Frontend requests an upload authorization: `POST /api/v2/media/upload-url`
  2. Backend generates an S3 Presigned `PUT` URL for Cloudflare R2.
  3. Frontend uploads directly from the user's browser to Cloudflare R2, bypassing Vercel and Render bandwidth and memory caps entirely.
  4. Frontend notifies backend on completion: `POST /api/v2/media/confirm-upload`.

### Q7: Where will rendered videos be stored?
**Answer: In Cloudflare R2 (`framora-exports`).**  
- When the Celery worker finishes FFmpeg encoding, it saves the output to a temporary scratch folder (`/tmp/render_xyz.mp4`), immediately uploads the file to Cloudflare R2 under `exports/{project_id}/{render_id}.mp4`, and updates the `RenderJob.output_uri` database column.
- The local scratch file is deleted immediately to prevent container disk exhaustion.

### Q8: How will FFmpeg execute?
**Answer: Inside the Worker Container using CPU encoding (`libx264`, `aac`).**  
- Cloud free tiers do not provide NVIDIA GPUs or NVENC acceleration.
- FFmpeg must execute using CPU presets (`-c:v libx264 -preset veryfast -crf 23 -c:a aac -b:a 192k`).
- The worker container installs FFmpeg via system package manager (`apt-get install -y ffmpeg`).

### Q9: What happens when a hosting service sleeps or restarts?
**Answer: In-flight HTTP requests fail; sleeping services wake on demand.**  
- If Render is asleep, the user's browser shows a loading indicator for ~50s until FastAPI responds.
- If a worker container is forcibly rebooted while rendering:
  - The job in Celery is marked as interrupted or dead.
  - Temporary files on the ephemeral disk are wiped clean.

### Q10: How will interrupted render jobs recover?
**Answer: Via FRAMORA's Phase 2K Admin Retry & Celery Late Acknowledgements.**  
- Celery's `task_acks_late=True` setting ensures that if a worker crashes before acknowledging completion, the message remains in the queue or is rejected.
- FRAMORA's Admin Service (`AdminService.retry_render_job`) allows platform owners to detect jobs in `status == 'failed'` or `status == 'rendering'` (with no heartbeat) and safely re-queue them.

### Q11: How will database backups work?
**Answer: Via Supabase Automatic Daily Backups and Manual pg_dump CLI.**  
- Supabase Free Tier maintains rolling automated backups (retained for 7 days).
- In addition, an admin can execute `pg_dump` via a local script or GitHub Actions workflow to export schema and data snapshots to an off-site repository.

### Q12: What are the realistic upload, storage, processing, and bandwidth limits?
**Realistic Free-Tier Operational Envelope:**
- **Max Video Upload Size:** **100 MB per file** (reduced from 500 MB to prevent worker OOM and timeouts).
- **Max Video Duration:** **5 minutes** per clip (1080p 30fps).
- **Max User Storage Quota:** **500 MB per creator** (allowing ~10–15 beta users within Cloudflare's 10 GB limit).
- **Total Platform Storage:** **10 GB** (Cloudflare R2 ceiling).
- **Database Storage:** **500 MB** (~20,000 project versions, 5,000 media records).
- **Concurrent Active Renders:** **1 job at a time** (sequential processing on free CPU).
- **Egress Bandwidth:** Unlimited on Cloudflare R2; 100 GB/mo on Vercel frontend.

---

## 4. TARGET FREE-TIER ARCHITECTURE DIAGRAM

```mermaid
flowchart TD
    subgraph Client["Creator Client Browser"]
        UI["FRAMORA SvelteKit Web App"]
    end

    subgraph CDN_Frontend["Vercel Free Tier (Global Edge)"]
        SvelteKit["SvelteKit 2 Serverless App\n(framora.vercel.app)"]
    end

    subgraph Backend_Gateway["Render Free Web Service"]
        FastAPI["FastAPI Backend\n(512MB RAM, Sleeps after 15m idle)\n(framora-api.onrender.com)"]
    end

    subgraph Data_Layer["Supabase Managed Cloud (Free)"]
        Postgres[("PostgreSQL 15 + pgvector\n(500 MB Cap, Connection Pooler)")]
    end

    subgraph Broker_Layer["Upstash Redis (Serverless Free)"]
        RedisQueue["Redis Broker (rediss://)\n(500k commands/month cap)"]
    end

    subgraph Worker_Compute["Hugging Face Spaces (CPU-Basic Free)"]
        CeleryWorker["Celery Worker Container\n(2 vCPU, 16 GB RAM, FFmpeg CLI)"]
    end

    subgraph Object_Storage["Cloudflare R2 (S3-Compatible Free)"]
        R2_Originals["Bucket: framora-originals\n(10 GB Cap, Zero Egress Fees)"]
        R2_Proxies["Bucket: framora-proxies\n(Fast Web Playback)"]
        R2_Exports["Bucket: framora-exports\n(Final Rendered MP4s)"]
    end

    %% Communications
    UI -->|"1. Web App HTML/JS"| SvelteKit
    UI -->|"2. REST API & Auth JWT"| FastAPI
    UI -->|"3. Direct S3 Upload (Presigned PUT)"| R2_Originals

    FastAPI -->|"4. SQL / Migrations / Auth"| Postgres
    FastAPI -->|"5. Enqueue Job (media / render)"| RedisQueue

    RedisQueue -->|"6. Consume Task (BRPOP/Heartbeat)"| CeleryWorker
    CeleryWorker -->|"7. Download Source Video"| R2_Originals
    CeleryWorker -->|"8. FFmpeg Process & Render"| CeleryWorker
    CeleryWorker -->|"9. Upload Proxy & Rendered MP4"| R2_Exports
    CeleryWorker -->|"10. Update Job Progress & Status"| Postgres

    UI -->|"11. Stream Proxies & Download Exports"| R2_Exports
```

---

## 5. REQUIRED CODE & CONFIGURATION ADAPTATIONS

*(Note: In accordance with task rules, these changes are audited and specified here, but NOT executed in code yet).*

### 1. Frontend SvelteKit Adapter (`svelte.config.js`)
Currently configured for `@sveltejs/adapter-node`. For Vercel:
```javascript
// svelte.config.js
import adapter from '@sveltejs/adapter-vercel'; // or @sveltejs/adapter-auto
import { vitePreprocess } from '@sveltejs/vite-plugin-svelte';

/** @type {import('@sveltejs/kit').Config} */
const config = {
	preprocess: vitePreprocess(),
	kit: {
		adapter: adapter({
			runtime: 'nodejs20.x'
		})
	}
};
export default config;
```

### 2. Upstash Redis Connection & Celery Chatter Throttling (`backend/worker/celery_app.py`)
To prevent Celery from burning through Upstash's 500,000 commands/month quota within 24 hours:
```python
# Celery settings adjustments for Serverless Redis:
celery_app.conf.update(
    broker_transport_options={
        "heartbeat": 120,          # Ping broker every 2 mins instead of every 10s
        "visibility_timeout": 3600,
        "polling_interval": 5.0    # Check for new tasks every 5 seconds
    },
    broker_connection_retry_on_startup=True,
    broker_use_ssl={"ssl_cert_reqs": None},  # Required for Upstash TLS rediss://
    result_backend=None                      # Disable result backend writes to save 50% ops
)
```

### 3. Presigned S3 Storage Connector (`backend/storage_s3.py`)
Add an S3/R2 storage driver utilizing `boto3` to support cloud object storage alongside local filesystem development:
```python
import boto3
from botocore.config import Config

s3_client = boto3.client(
    "s3",
    endpoint_url=os.getenv("R2_ENDPOINT_URL"),
    aws_access_key_id=os.getenv("R2_ACCESS_KEY_ID"),
    aws_secret_access_key=os.getenv("R2_SECRET_ACCESS_KEY"),
    config=Config(signature_version="s3v4"),
    region_name="auto"
)
```

---

## 6. ENVIRONMENT VARIABLES SPECIFICATION

### Frontend (Vercel Project Settings)
```ini
PUBLIC_API_URL=https://framora-api.onrender.com
PUBLIC_STORAGE_CDN_URL=https://pub-xxxxxx.r2.dev
```

### Backend (Render Web Service Environment)
```ini
# Core Platform
APP_ENV=production
DEBUG=false
PORT=10000
HOST=0.0.0.0

# Cryptographic Keys (Must be >= 32 chars)
JWT_SECRET_KEY=framora-production-high-entropy-jwt-secret-key-32chars-minimum-prod
JWT_ALGORITHM=HS256
ACCESS_TOKEN_EXPIRE_MINUTES=60
REFRESH_TOKEN_EXPIRE_DAYS=14

# Supabase PostgreSQL (Use Transaction Pooler URL, port 6543)
DATABASE_URL=postgresql://postgres.xxxx:your_password@aws-0-region.pooler.supabase.com:6543/postgres?sslmode=require

# Upstash Redis (TLS)
REDIS_URL=rediss://default:your_upstash_token@region.upstash.io:6379

# Celery Tuning
CELERY_TASK_ALWAYS_EAGER=false
ALLOW_SYNC_FALLBACK_IN_PROD=false

# Storage Limits (Constrained for Public Free Beta)
MAX_UPLOAD_SIZE_MB=100
DEFAULT_STORAGE_QUOTA_MB=500

# Cloudflare R2 Object Storage
R2_ENDPOINT_URL=https://<account_id>.r2.cloudflarestorage.com
R2_ACCESS_KEY_ID=your_r2_access_key
R2_SECRET_ACCESS_KEY=your_r2_secret_key
R2_BUCKET_NAME=framora-media

# CORS Policy (Exact Vercel Domain)
ALLOWED_ORIGINS=https://framora.vercel.app

# Owner Auto-Bootstrap
FRAMORA_OWNER_EMAIL=owner@framora.video
```

### Worker Container (Hugging Face Space / Compute Node)
```ini
APP_ENV=production
DATABASE_URL=postgresql://postgres.xxxx:your_password@aws-0-region.pooler.supabase.com:6543/postgres?sslmode=require
REDIS_URL=rediss://default:your_upstash_token@region.upstash.io:6379
R2_ENDPOINT_URL=https://<account_id>.r2.cloudflarestorage.com
R2_ACCESS_KEY_ID=your_r2_access_key
R2_SECRET_ACCESS_KEY=your_r2_secret_key
R2_BUCKET_NAME=framora-media
CELERY_CONCURRENCY=1
```

---

## 7. STEP-BY-STEP DEPLOYMENT SEQUENCE

### Step 1: Managed Database Setup (Supabase)
1. Create a free organization and new project on [supabase.com](https://supabase.com).
2. Note the database connection string and password. Use the **Supavisor Transaction Pooler URL (port 6543)** for serverless and cloud web apps.
3. In SQL Editor, execute:
   ```sql
   CREATE EXTENSION IF NOT EXISTS "uuid-ossp";
   CREATE EXTENSION IF NOT EXISTS vector;
   ```
4. Verify table initialization by running Alembic migrations or starting backend with auto-init.

### Step 2: Object Storage Setup (Cloudflare R2)
1. In Cloudflare Dashboard, navigate to **R2** and create bucket: `framora-media`.
2. Generate an API token with **Object Read & Write** permissions.
3. Save the Account ID, Endpoint URL, Access Key, and Secret Key.
4. Enable public bucket access or custom sub-domain (`pub-xxxx.r2.dev`) for direct proxy video streaming.

### Step 3: Message Broker Setup (Upstash Redis)
1. Create a free database on [upstash.com](https://upstash.com).
2. Choose a region close to your database (e.g., AWS us-east-1).
3. Copy the `rediss://...` connection URL.

### Step 4: Worker Engine Deployment (Hugging Face Spaces)
1. Create a new Space on [huggingface.co/spaces](https://huggingface.co/spaces).
2. Select SDK: **Docker**, Hardware: **CPU-Basic (Free)**.
3. Commit Dockerfile:
   ```dockerfile
   FROM python:3.11-slim
   RUN apt-get update && apt-get install -y ffmpeg libsm6 libxext6 && rm -rf /var/lib/apt/lists/*
   WORKDIR /app
   COPY backend/requirements.txt .
   RUN pip install --no-cache-dir -r requirements.txt celery redis boto3 psycopg2-binary
   COPY backend/ ./backend/
   CMD ["celery", "-A", "backend.worker.celery_app", "worker", "--loglevel=INFO", "--concurrency=1", "-Q", "media_processing,rendering"]
   ```
4. Add environment variables in Space Settings.

### Step 5: Web API Backend Deployment (Render)
1. Connect GitHub repository to [render.com](https://render.com).
2. Create **New Web Service** pointing to `ai-video` repository root.
3. Runtime: **Python 3**.
4. Build Command: `pip install -r backend/requirements.txt psycopg2-binary boto3`.
5. Start Command: `python -m uvicorn backend.main:app --host 0.0.0.0 --port $PORT`.
6. Add all Backend Environment Variables.

### Step 6: Frontend Deployment (Vercel)
1. Import repository into [vercel.com](https://vercel.com).
2. Framework Preset: **SvelteKit**.
3. Configure `PUBLIC_API_URL` to point to `https://framora-api.onrender.com`.
4. Deploy. Vercel generates `framora.vercel.app`.

### Step 7: Post-Deploy Owner Bootstrap & Verification
1. Open `https://framora-api.onrender.com/docs` or call:
   ```bash
   curl -X POST https://framora-api.onrender.com/api/v2/admin/bootstrap \
     -H "Content-Type: application/json" \
     -d '{"email": "your_email@domain.com"}'
   ```
2. Log in at `https://framora.vercel.app/login`.
3. Verify access to `/workspace` and the Phase 2K `/admin` Control Center.

---

## 8. FEATURES RESTRICTED DURING PUBLIC FREE BETA

To guarantee operational stability, prevent service crashes, and protect against free-tier quota exhaustion, the following temporary restrictions must be configured via Phase 2K AI Governance & Feature Flags:

1. **Max Video Resolution:** Capped at **1080p 30fps** (4K 60fps renders prohibited to prevent worker timeouts and CPU thrashing).
2. **Max Upload Duration:** **5 minutes** per file.
3. **Max Storage per User:** **500 MB** (instead of the standard 5 GB default).
4. **Concurrent Renders:** Limited to **1 queued job at a time per user**.
5. **Shorts Batch Generation:** Limited to generating **3 shorts candidates** per long-form video (instead of 10).
6. **Whisper Transcription Model:** Restricted to `tiny` or `base` models on CPU (large models will trigger Out-Of-Memory errors on free tiers).
7. **Maintenance Auto-Engage:** If storage exceeds 8.5 GB (85% of Cloudflare R2's 10 GB limit), platform automatically restricts new file uploads via Phase 2K `maintenance_mode` switches.

---

## 9. CONCRETE DEPLOYMENT RECOMMENDATION

### Can FRAMORA be deployed 100% free right now?
**YES, BUT ONLY WITH A MULTI-PROVIDER DECOUPLED ARCHITECTURE.**

Attempting to run FRAMORA entirely on a single free platform (like Render alone) will **fail** because:
- Render Free has no background workers for Celery.
- Render Free local storage is wiped on every restart.
- Render Free PostgreSQL expires after 30 days.

### The Winning Zero-Cost Combination:
| Role | Recommended Provider | Cost | Why This Selection |
|---|---|---|---|
| **Frontend Web App** | **Vercel** | ₹0.00 | Instant global CDN, high uptime, zero configuration for SvelteKit. |
| **API & Auth** | **Render (Web Service)** | ₹0.00 | Handles FastAPI routes cleanly within 750 free hours/month. |
| **Relational DB** | **Supabase** | ₹0.00 | Native PostgreSQL 15, permanent free tier, native `pgvector` extension. |
| **Video Assets** | **Cloudflare R2** | ₹0.00 | 10 GB storage with **Zero Egress Fees** (critical for video delivery). |
| **Job Queue** | **Upstash Redis** | ₹0.00 | Serverless TLS Redis, perfectly integrated with Celery once tuned. |
| **FFmpeg Worker** | **Hugging Face Spaces** | ₹0.00 | Free 2 vCPU + 16 GB RAM Docker environment capable of running FFmpeg. |

**Total Monthly Cost: ₹0.00 / $0.00.**

This strategy satisfies all user constraints, preserves FRAMORA's architecture, requires zero upfront financial commitment, uses provider-generated subdomains, and delivers a robust, accessible public preview.
