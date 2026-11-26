"""
FRAMORA V5.3.9 — WebSocket First-Message Authentication & Refresh Rotation Tests.
"""

import uuid

import pytest
from fastapi.testclient import TestClient
from starlette.websockets import WebSocketDisconnect

from backend.auth.service import AuthService
from backend.db.init_db import init_database
from backend.db.models import User
from backend.db.repository import TimelineRepository
from backend.db.session import transactional_session
from backend.main import app


def _create_user_and_project(prefix: str):
    email = f"{prefix}_{uuid.uuid4().hex[:8]}@framora.test"
    with transactional_session() as s:
        u = AuthService.register_user(s, email=email, password="TestPass!123", full_name=prefix)
        s.flush()
        proj = TimelineRepository.create_project(s, title=f"WS Proj {prefix}", user_id=u.id)
        tokens = AuthService.issue_tokens(u, session=s)
        uid = u.id
        pid = proj.id
    return uid, pid, tokens


@pytest.fixture(autouse=True)
def _init_db():
    init_database()


def test_websocket_first_message_auth_and_cross_user_rejection():
    """
    1. Owner connects and sends {"type": "auth", "token": ...} -> receives connection_established.
    2. Cross-user sends User B's token for User A's project -> closed with 4001.
    3. Unauthenticated client sending invalid auth -> closed with 4001.
    """
    owner_id, proj_id, owner_tokens = _create_user_and_project("ws_owner")
    _, _, other_tokens = _create_user_and_project("ws_other")

    client = TestClient(app)

    # 1. Owner first-message auth succeeds (no token in query string)
    with client.websocket_connect(f"/ws/projects/{proj_id}") as ws:
        ws.send_json({"type": "auth", "token": owner_tokens["access_token"]})
        msg = ws.receive_json()
        assert msg["type"] == "connection_established"
        assert msg["authenticated"] is True
        assert msg["user_id"] == owner_id
        assert msg["project_id"] == proj_id
        ws.send_text("ping")
        assert ws.receive_text() == "pong"

    # 2. Cross-user rejection
    with pytest.raises(WebSocketDisconnect) as exc_info:
        with client.websocket_connect(f"/ws/projects/{proj_id}") as ws:
            ws.send_json({"type": "auth", "token": other_tokens["access_token"]})
            ws.receive_json()
    assert exc_info.value.code == 4001

    # 3. Invalid token rejection
    with pytest.raises(WebSocketDisconnect) as exc_info_bad:
        with client.websocket_connect(f"/ws/projects/{proj_id}") as ws:
            ws.send_json({"type": "auth", "token": "invalid.jwt.token"})
            ws.receive_json()
    assert exc_info_bad.value.code == 4001


def test_single_use_refresh_token_rotation_rejects_replay():
    """Single-use refresh token rotates on first use and rejects replay with 401."""
    _, _, tokens = _create_user_and_project("refresh_rot")
    client = TestClient(app)

    r1 = client.post("/api/auth/refresh", json={"refresh_token": tokens["refresh_token"]})
    assert r1.status_code == 200
    new_tokens = r1.json()
    assert new_tokens["access_token"]
    assert new_tokens["refresh_token"] != tokens["refresh_token"]

    # New rotated refresh token works
    r2 = client.post("/api/auth/refresh", json={"refresh_token": new_tokens["refresh_token"]})
    assert r2.status_code == 200

    # Replay of old refresh token must fail with 401 (and triggers family revocation)
    r_replay = client.post("/api/auth/refresh", json={"refresh_token": tokens["refresh_token"]})
    assert r_replay.status_code == 401
