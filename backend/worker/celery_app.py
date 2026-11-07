"""
FRAMORA Celery Application & Distributed Queue Configuration.
Supports Redis message broker with graceful eager-mode fallback
when Redis is unavailable in local testing environments.
"""

import os
import sys
from pathlib import Path
from celery import Celery

# Ensure backend root is in sys.path
BACKEND_DIR = Path(__file__).resolve().parent.parent
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

REDIS_URL = os.getenv("REDIS_URL", "redis://localhost:6379/0")

def is_redis_available(url: str, timeout: float = 0.2) -> bool:
    """Probes Redis connection health quickly using fast socket probe."""
    try:
        import socket
        from urllib.parse import urlparse
        parsed = urlparse(url)
        host = parsed.hostname or "127.0.0.1"
        if host == "localhost":
            host = "127.0.0.1"
        port = parsed.port or 6379
        s = socket.create_connection((host, port), timeout=timeout)
        s.close()
        import redis
        client = redis.from_url(url, socket_timeout=timeout, socket_connect_timeout=timeout)
        client.ping()
        client.close()
        return True
    except Exception:
        return False

REDIS_CONNECTED = is_redis_available(REDIS_URL)

APP_ENV = os.getenv("APP_ENV", os.getenv("ENV", "development")).lower()
IS_PRODUCTION = APP_ENV in ("production", "prod")

if IS_PRODUCTION:
    if not REDIS_CONNECTED and not os.getenv("ALLOW_SYNC_FALLBACK_IN_PROD", "").lower() in ("true", "1"):
        raise RuntimeError(
            f"Production Mode Failure: Redis broker at '{REDIS_URL}' is unreachable. "
            f"Silent synchronous fallback is strictly prohibited in production mode."
        )
    EAGER_MODE = False
else:
    EAGER_MODE = os.getenv("CELERY_TASK_ALWAYS_EAGER", "").lower() in ("true", "1") or not REDIS_CONNECTED

if EAGER_MODE:
    broker = "memory://"
    backend = "cache+memory://"
else:
    broker = REDIS_URL
    backend = REDIS_URL

celery_app = Celery(
    "framora_worker",
    broker=broker,
    backend=backend,
    include=["backend.worker.media_tasks"]
)

celery_app.conf.update(
    task_serializer="json",
    result_serializer="json",
    accept_content=["json"],
    timezone="UTC",
    enable_utc=True,
    task_track_started=True,
    task_time_limit=1800, # 30 min hard limit
    task_soft_time_limit=1500, # 25 min soft limit
    worker_prefetch_multiplier=1,
    task_acks_late=True,
    worker_concurrency=int(os.getenv("CELERY_CONCURRENCY", "4")),
    task_always_eager=EAGER_MODE,
    task_eager_propagates=EAGER_MODE,
    task_annotations={
        "backend.worker.media_tasks.*": {
            "max_retries": 3,
            "default_retry_delay": 5,
        },
        "backend.worker.render_tasks.*": {
            "max_retries": 2,
            "default_retry_delay": 10,
        }
    },
    task_routes={
        "backend.worker.media_tasks.*": {"queue": "media_processing"},
        "backend.worker.render_tasks.*": {"queue": "rendering"},
    }
)

def get_worker_health() -> dict:
    """Returns worker connectivity, broker status, and queue telemetry."""
    redis_live = is_redis_available(REDIS_URL) if not EAGER_MODE else False
    active_workers = 0
    if redis_live:
        try:
            inspect = celery_app.control.inspect(timeout=1.0)
            ping = inspect.ping() or {}
            active_workers = len(ping)
        except Exception:
            active_workers = 0

    return {
        "status": "healthy" if (redis_live or EAGER_MODE) else "degraded",
        "broker_url": "memory://" if EAGER_MODE else REDIS_URL,
        "redis_connected": redis_live,
        "eager_mode": EAGER_MODE,
        "active_workers": active_workers,
        "task_queues": ["media_processing", "rendering"],
        "timestamp": os.path.getmtime(__file__) if os.path.exists(__file__) else 0.0
    }
