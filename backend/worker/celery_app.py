"""
FRAMORA Celery Application & Distributed Queue Configuration.
Supports Redis message broker with graceful eager-mode fallback
when Redis is unavailable in local testing environments.
"""

import os
import ssl
import sys
from pathlib import Path
from celery import Celery

# Ensure backend root is in sys.path
BACKEND_DIR = Path(__file__).resolve().parent.parent
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

REDIS_URL = os.getenv("REDIS_URL", "redis://localhost:6379/0")


def get_redis_tls_kwargs(url: str) -> dict:
    """Returns strict TLS verification kwargs (system CA + hostname check) for rediss:// / valkeys://."""
    if url.startswith(("rediss://", "valkeys://")):
        return {
            "ssl_cert_reqs": ssl.CERT_REQUIRED,
            "ssl_check_hostname": True,
        }
    return {}


def is_redis_available(url: str, timeout: float = 0.5) -> bool:
    """Probes Redis connection health quickly using fast socket probe and ping."""
    try:
        import socket
        from urllib.parse import urlparse
        parsed = urlparse(url)
        is_tls = parsed.scheme in ("rediss", "valkeys")
        host = parsed.hostname or "127.0.0.1"
        if host == "localhost":
            host = "127.0.0.1"
        port = parsed.port or (6380 if is_tls else 6379)
        
        # Fast socket connection check
        s = socket.create_connection((host, port), timeout=timeout)
        s.close()
        
        import redis
        client = redis.from_url(
            url,
            socket_timeout=timeout,
            socket_connect_timeout=timeout,
            **get_redis_tls_kwargs(url)
        )
        res = client.ping()
        client.close()
        return bool(res)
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
    backend = None # Disable result backend writes to conserve resources
else:
    broker = REDIS_URL
    # In cloud environments like Upstash, avoid unnecessary Redis result-backend writes
    # unless explicitly requested by CELERY_ENABLE_RESULT_BACKEND=true
    if os.getenv("CELERY_ENABLE_RESULT_BACKEND", "false").lower() in ("true", "1"):
        backend = REDIS_URL
    else:
        backend = None # Saves 50% of Redis command volume

celery_app = Celery(
    "framora_worker",
    broker=broker,
    backend=backend,
    include=["backend.worker.media_tasks"]
)

# TLS & Upstash serverless Redis broker/backend options (strict CA & hostname verification)
is_tls_broker = REDIS_URL.startswith(("rediss://", "valkeys://"))
tls_ssl_conf = {"ssl_cert_reqs": ssl.CERT_REQUIRED, "ssl_check_hostname": True}
broker_use_ssl = tls_ssl_conf if is_tls_broker else None
redis_backend_use_ssl = tls_ssl_conf if (is_tls_broker and backend) else None

# Heartbeat & transport options:
# Set heartbeat to a safe interval (e.g. 60-120s) to prevent excessive Upstash commands
# while retaining connection liveness detection.
heartbeat_interval = int(os.getenv("CELERY_BROKER_HEARTBEAT", "60"))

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
    task_acks_late=True, # Safe task acknowledgement after execution
    task_reject_on_worker_lost=True, # Requeue tasks if worker process unexpectedly dies
    worker_concurrency=int(os.getenv("CELERY_CONCURRENCY", "2")),
    task_always_eager=EAGER_MODE,
    task_eager_propagates=EAGER_MODE,
    broker_use_ssl=broker_use_ssl,
    redis_backend_use_ssl=redis_backend_use_ssl,
    broker_connection_retry_on_startup=True,
    broker_transport_options={
        "heartbeat": heartbeat_interval,
        "visibility_timeout": int(os.getenv("CELERY_VISIBILITY_TIMEOUT", "3600")),
        "max_retries": 3,
        "interval_start": 0,
        "interval_step": 0.5,
        "interval_max": 3.0,
    },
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

def _mask_broker_url(url: str) -> str:
    if not url or "://" not in url:
        return url
    from urllib.parse import urlsplit, urlunsplit
    parts = urlsplit(url)
    if parts.password:
        host = parts.hostname or ""
        port = f":{parts.port}" if parts.port else ""
        user = f"{parts.username}:" if parts.username else ""
        netloc = f"{user}***@{host}{port}"
        return urlunsplit((parts.scheme, netloc, parts.path, parts.query, parts.fragment))
    return url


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
        "broker_url": "memory://" if EAGER_MODE else _mask_broker_url(REDIS_URL),
        "redis_connected": redis_live,
        "eager_mode": EAGER_MODE,
        "active_workers": active_workers,
        "task_queues": ["media_processing", "rendering"],
        "timestamp": os.path.getmtime(__file__) if os.path.exists(__file__) else 0.0
    }
