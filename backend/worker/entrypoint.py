"""
FRAMORA Celery Worker Dedicated Entrypoint.
Run with:
    python -m backend.worker.entrypoint
or:
    celery -A backend.worker.celery_app worker -l info -P solo
"""

import sys
import os
from pathlib import Path

BACKEND_DIR = Path(__file__).resolve().parent.parent
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

from worker.celery_app import celery_app
from render_engine import ensure_ffmpeg_on_path

def main():
    ensure_ffmpeg_on_path()
    print("=" * 60)
    print(" FRAMORA BACKGROUND WORKER STARTING")
    print(f" Broker: {celery_app.conf.broker_url}")
    print(f" Concurrency: {celery_app.conf.worker_concurrency}")
    print("=" * 60)

    # Windows Celery requires 'solo' or 'threads' pool
    pool = "solo" if sys.platform == "win32" else "prefork"
    argv = [
        "worker",
        "--loglevel=info",
        f"-P={pool}",
        "-Q=media_processing,rendering,celery"
    ]
    celery_app.worker_main(argv)

if __name__ == "__main__":
    main()
