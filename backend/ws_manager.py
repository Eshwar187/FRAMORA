"""
FRAMORA WebSocket & Project-Scoped Event Broadcaster.
Handles real-time progress updates for asynchronous media processing.
"""

import asyncio
import threading
import json
from typing import Dict, Set, Any
from fastapi import WebSocket

class ProjectConnectionManager:
    """Manages active WebSockets scoped by project_id."""

    def __init__(self):
        # Map: project_id -> Set[WebSocket]
        self.active_connections: Dict[str, Set[WebSocket]] = {}
        self._lock = threading.Lock()

    def register_connection(self, project_id: str, websocket: Any):
        """Thread-safe registration of a client connection."""
        with self._lock:
            if project_id not in self.active_connections:
                self.active_connections[project_id] = set()
            self.active_connections[project_id].add(websocket)

    def unregister_connection(self, project_id: str, websocket: Any):
        """Thread-safe unregistration of a client connection."""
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
        """Dispatches event payload to all clients connected to project_id."""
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
    Synchronous helper called by background workers or sync endpoints.
    Dispatches to running asyncio event loop if available.
    """
    try:
        loop = asyncio.get_running_loop()
        if loop.is_running():
            asyncio.create_task(ws_manager.broadcast_to_project(project_id, event_data))
    except RuntimeError:
        # Worker running outside FastAPI event loop
        pass
