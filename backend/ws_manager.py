"""
FRAMORA WebSocket & Cross-Process Redis Pub/Sub Broadcaster.
Enables real-time progress updates across independent FastAPI web servers and Celery workers.
"""

import os
import asyncio
import threading
import json
import logging
from typing import Dict, Set, Any, Optional
from fastapi import WebSocket

logger = logging.getLogger("framora.ws")

REDIS_URL = os.getenv("REDIS_URL", "redis://localhost:6379/0")

_redis_publisher = None
_redis_lock = threading.Lock()


def get_redis_publisher():
    """Provides a thread-safe Redis client for cross-process event publication."""
    global _redis_publisher
    if _redis_publisher is None:
        with _redis_lock:
            if _redis_publisher is None:
                try:
                    try:
                        from worker.celery_app import is_redis_available, get_redis_tls_kwargs
                    except ImportError:
                        from backend.worker.celery_app import is_redis_available, get_redis_tls_kwargs
                    if not is_redis_available(REDIS_URL, timeout=0.2):
                        _redis_publisher = False
                        return None
                    import redis
                    client = redis.from_url(
                        REDIS_URL,
                        socket_timeout=1.0,
                        socket_connect_timeout=1.0,
                        **get_redis_tls_kwargs(REDIS_URL)
                    )
                    client.ping()
                    _redis_publisher = client
                except Exception:
                    _redis_publisher = False
    return _redis_publisher if _redis_publisher is not False else None


class ProjectConnectionManager:
    """Manages active WebSockets scoped by project_id."""

    def __init__(self):
        self.active_connections: Dict[str, Set[WebSocket]] = {}
        self._lock = threading.Lock()

    def register_connection(self, project_id: str, websocket: Any):
        with self._lock:
            if project_id not in self.active_connections:
                self.active_connections[project_id] = set()
            self.active_connections[project_id].add(websocket)

    def unregister_connection(self, project_id: str, websocket: Any):
        with self._lock:
            if project_id in self.active_connections:
                self.active_connections[project_id].discard(websocket)
                if not self.active_connections[project_id]:
                    del self.active_connections[project_id]

    async def connect(self, project_id: str, websocket: WebSocket):
        await websocket.accept()
        self.register_connection(project_id, websocket)

    async def disconnect(self, project_id: str, websocket: WebSocket):
        self.unregister_connection(project_id, websocket)

    async def broadcast_to_project(self, project_id: str, event_data: Dict[str, Any]):
        targets = []
        with self._lock:
            if project_id in self.active_connections:
                targets = list(self.active_connections[project_id])

        disconnected = []
        for ws in targets:
            try:
                await ws.send_json(event_data)
            except Exception:
                disconnected.append(ws)

        if disconnected:
            with self._lock:
                for ws in disconnected:
                    if project_id in self.active_connections:
                        self.active_connections[project_id].discard(ws)


ws_manager = ProjectConnectionManager()


def notify_job_progress_sync(project_id: str, event_data: Dict[str, Any]):
    """
    Called by background workers, Celery tasks, or API endpoints.
    Publishes to Redis pub/sub for external FastAPI listeners and dispatches locally if loop is present.
    """
    # 1. Publish to Redis Pub/Sub for cross-process delivery
    pub = get_redis_publisher()
    if pub:
        try:
            channel = f"framora:events:{project_id}"
            payload = json.dumps(event_data)
            pub.publish(channel, payload)
        except Exception:
            pass

    # 2. Local in-process broadcast
    try:
        loop = asyncio.get_running_loop()
        if loop.is_running():
            asyncio.create_task(ws_manager.broadcast_to_project(project_id, event_data))
    except RuntimeError:
        pass


async def redis_pubsub_listener_task():
    """
    Background worker task running inside FastAPI event loop.
    Subscribes to 'framora:events:*' and forwards events to local connected WebSockets.
    """
    while True:
        try:
            import redis.asyncio as aioredis
            try:
                from worker.celery_app import get_redis_tls_kwargs
            except ImportError:
                from backend.worker.celery_app import get_redis_tls_kwargs
            client = aioredis.from_url(
                REDIS_URL,
                socket_timeout=5.0,
                **get_redis_tls_kwargs(REDIS_URL)
            )
            pubsub = client.pubsub()
            await pubsub.psubscribe("framora:events:*")

            async for message in pubsub.listen():
                if message and message.get("type") == "pmessage":
                    channel = message.get("channel")
                    if isinstance(channel, bytes):
                        channel = channel.decode("utf-8")
                    project_id = channel.replace("framora:events:", "")
                    data_raw = message.get("data")
                    if isinstance(data_raw, bytes):
                        data_raw = data_raw.decode("utf-8")
                    try:
                        event_data = json.loads(data_raw)
                        await ws_manager.broadcast_to_project(project_id, event_data)
                    except Exception:
                        pass
        except asyncio.CancelledError:
            break
        except Exception:
            # Redis is unreachable or reconnecting; sleep before retry
            await asyncio.sleep(5.0)
