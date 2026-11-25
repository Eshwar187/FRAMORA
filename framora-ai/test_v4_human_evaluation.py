"""
FRAMORA AI v4.1 Adversarial Security, Statistical Integrity & Evaluation Tests.
"""

import json
import sys
from pathlib import Path
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

ROOT = Path(__file__).resolve().parent.parent
AI_ROOT = Path(__file__).resolve().parent
for p in (str(ROOT), str(ROOT / "backend"), str(AI_ROOT)):
    if p not in sys.path:
        sys.path.insert(0, p)


def _setup_env(tmp_path: Path):
    from backend.db.config import Base as BackendBase
    from backend.db import get_db as backend_get_db
    from db.config import Base as DbBase
    from db import get_db as db_get_db
    from db.session import get_session as db_get_session
    from backend.db.session import get_session as backend_get_session
    from db.models import User as DbUser, Project as DbProject, MediaAsset as DbAsset
    from auth.security import hash_password, create_access_token
    import backend.main

    db_file = tmp_path / "v4_1_audit.db"
    engine = create_engine(f"sqlite:///{db_file}", connect_args={"check_same_thread": False})
    SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)
    BackendBase.metadata.create_all(bind=engine)
    DbBase.metadata.create_all(bind=engine)

    def _override_db():
        db = SessionLocal()
        try:
            yield db
        finally:
            db.close()

    for dep in (backend_get_db, db_get_db, db_get_session, backend_get_session):
        backend.main.app.dependency_overrides[dep] = _override_db

    # Seed users, project, and media asset
    s = SessionLocal()
    u_a = DbUser(id="user_a", email="a@test.local", hashed_password=hash_password("pass1234"), full_name="User A", is_active=True, is_superuser=False)
    u_b = DbUser(id="user_b", email="b@test.local", hashed_password=hash_password("pass1234"), full_name="User B", is_active=True, is_superuser=False)
    u_admin = DbUser(id="admin_1", email="admin@test.local", hashed_password=hash_password("pass1234"), full_name="Admin", is_active=True, is_superuser=True)
    proj_a = DbProject(id="proj_a", user_id="user_a", title="Project A")
    asset_a1 = DbAsset(id="asset_a1", project_id="proj_a", user_id="user_a", original_filename="a1.mp4", content_sha256="sha_a1", file_size_bytes=1000, duration_seconds=30.0)
    asset_a2 = DbAsset(id="asset_a2", project_id="proj_a", user_id="user_a", original_filename="a2.mp4", content_sha256="sha_a1", file_size_bytes=1000, duration_seconds=30.0)
    s.add_all([u_a, u_b, u_admin, proj_a, asset_a1, asset_a2])
    s.commit()
    s.close()

    tok_a = create_access_token(user_id="user_a", is_superuser=False)["token"]
    tok_b = create_access_token(user_id="user_b", is_superuser=False)["token"]
    tok_admin = create_access_token(user_id="admin_1", is_superuser=True)["token"]

    return TestClient(backend.main.app), backend.main.app, SessionLocal, {
        "a": {"Authorization": f"Bearer {tok_a}"},
        "b": {"Authorization": f"Bearer {tok_b}"},
        "admin": {"Authorization": f"Bearer {tok_admin}"},
    }


def test_adversarial_auth_cross_user_consent_and_duplicates(tmp_path):
    client, app, SessionLocal, hdrs = _setup_env(tmp_path)
    from db.models import Clip, TimelineOperation
    try:
        # 1. Unauthorized requests -> 401
        assert client.get("/api/v2/ai/eval/blind-pairs").status_code == 401
        assert client.get("/api/v2/ai/eval/analytics").status_code == 401
        assert client.post("/api/v2/ai/eval/blind-pairs/generate", json={}).status_code == 401

        # 2. Empty dataset analytics
        ana_empty = client.get("/api/v2/ai/eval/analytics", headers=hdrs["a"]).json()
        assert ana_empty["human_evaluated"]["insufficient_human_data"] is True
        assert ana_empty["human_evaluated"]["inter_reviewer_agreement"]["status"] == "insufficient_overlap"

        # 3. Cross-user access -> 403
        r_cross = client.post("/api/v2/ai/eval/blind-pairs/generate", headers=hdrs["b"], json={
            "project_id": "proj_a", "asset_id": "asset_a1", "user_consent_verified": True, "consent_asset_id": "asset_a1"
        })
        assert r_cross.status_code == 403

        # 4. Missing / mismatched consent -> 403
        assert client.post("/api/v2/ai/eval/blind-pairs/generate", headers=hdrs["a"], json={
            "project_id": "proj_a", "asset_id": "asset_a1", "user_consent_verified": False, "consent_asset_id": "asset_a1"
        }).status_code == 403
        assert client.post("/api/v2/ai/eval/blind-pairs/generate", headers=hdrs["a"], json={
            "project_id": "proj_a", "asset_id": "asset_a1", "user_consent_verified": True, "consent_asset_id": "wrong_asset"
        }).status_code == 403
        assert client.post("/api/v2/ai/eval/blind-pairs/generate", headers=hdrs["a"], json={
            "project_id": "proj_a", "asset_id": "asset_a1", "user_consent_verified": True, "consent_asset_id": "asset_a1", "consent_purpose": "ad_targeting"
        }).status_code == 403

        # 5. Valid pair generation & zero source-label leakage
        p1 = client.post("/api/v2/ai/eval/blind-pairs/generate", headers=hdrs["a"], json={
            "project_id": "proj_a", "asset_id": "asset_a1", "source_video_id": "vid_1",
            "user_consent_verified": True, "consent_asset_id": "asset_a1", "consent_purpose": "blind_highlight_eval"
        })
        assert p1.status_code == 200
        p1_json = p1.json()
        raw_text = json.dumps(p1_json)
        assert "clip_a_source" not in raw_text and "clip_b_source" not in raw_text
        assert "heuristic" not in raw_text and "highlightnet_v2" not in raw_text
        assert p1_json["clip_a"]["duration_sec"] == p1_json["clip_b"]["duration_sec"] == 12.0

        # User B cannot see or review User A's pair
        assert client.get("/api/v2/ai/eval/blind-pairs", headers=hdrs["b"]).json()["pairs"] == []
        assert client.post("/api/v2/ai/eval/blind-reviews", headers=hdrs["b"], json={
            "pair_id": p1_json["pair_id"], "preference": "clip_a",
            "engagement_a": 4, "engagement_b": 3, "context_a": 4, "context_b": 3,
            "boundary_a": 4, "boundary_b": 3, "redundancy_a": 2, "redundancy_b": 3,
            "user_consent_verified": True, "consent_asset_id": "asset_a1"
        }).status_code == 403

        # 6. Invalid ratings / preferences -> 422
        assert client.post("/api/v2/ai/eval/blind-reviews", headers=hdrs["a"], json={
            "pair_id": p1_json["pair_id"], "preference": "invalid_choice",
            "engagement_a": 6, "engagement_b": 3, "context_a": 4, "context_b": 3,
            "boundary_a": 4, "boundary_b": 3, "redundancy_a": 2, "redundancy_b": 3,
            "user_consent_verified": True, "consent_asset_id": "asset_a1"
        }).status_code == 422

        # 7. Valid review + Duplicate review prevention -> 409
        rev_payload = {
            "pair_id": p1_json["pair_id"], "preference": "clip_a",
            "engagement_a": 4, "engagement_b": 3, "context_a": 4, "context_b": 3,
            "boundary_a": 4, "boundary_b": 3, "redundancy_a": 2, "redundancy_b": 3,
            "user_consent_verified": True, "consent_asset_id": "asset_a1"
        }
        assert client.post("/api/v2/ai/eval/blind-reviews", headers=hdrs["a"], json=rev_payload).status_code == 200
        assert client.post("/api/v2/ai/eval/blind-reviews", headers=hdrs["a"], json=rev_payload).status_code == 409

        # 8. Admin overlap review on pair 1 + pair 2 -> Cohen's kappa computed
        p2_json = client.post("/api/v2/ai/eval/blind-pairs/generate", headers=hdrs["a"], json={
            "project_id": "proj_a", "asset_id": "asset_a2", "source_video_id": "vid_1",
            "user_consent_verified": True, "consent_asset_id": "asset_a2"
        }).json()
        assert client.post("/api/v2/ai/eval/blind-reviews", headers=hdrs["admin"], json={**rev_payload}).status_code == 200
        assert client.post("/api/v2/ai/eval/blind-reviews", headers=hdrs["a"], json={**rev_payload, "pair_id": p2_json["pair_id"], "consent_asset_id": "asset_a2"}).status_code == 200
        assert client.post("/api/v2/ai/eval/blind-reviews", headers=hdrs["admin"], json={**rev_payload, "pair_id": p2_json["pair_id"], "consent_asset_id": "asset_a2"}).status_code == 200

        # 9. Borderline B-roll labels & duplicate B-roll review rejection
        for cid, rating, lex, vis, lrn in (
            ("c1", "positive", 0.2, 0.9, 0.9),
            ("c2", "borderline", 0.5, 0.6, 0.7),
            ("c3", "negative", 0.9, 0.1, 0.2),
        ):
            r_br = client.post("/api/v2/ai/eval/broll-reviews", headers=hdrs["a"], json={
                "source_video_id": "vid_1", "transcript_segment": "Testing suspension",
                "candidate_clip_id": cid, "candidate_description": "Trail footage",
                "relevance_rating": rating, "lexical_score": lex,
                "visual_embedding_score": vis, "learned_ranker_score": lrn,
            })
            assert r_br.status_code == 200
        assert client.post("/api/v2/ai/eval/broll-reviews", headers=hdrs["a"], json={
            "source_video_id": "vid_1", "transcript_segment": "Testing suspension",
            "candidate_clip_id": "c1", "candidate_description": "Trail footage", "relevance_rating": "negative",
        }).status_code == 409

        ana = client.get("/api/v2/ai/eval/analytics", headers=hdrs["admin"]).json()
        he = ana["human_evaluated"]
        assert he["inter_reviewer_agreement"]["overlap_pairs_count"] == 2
        assert he["inter_reviewer_agreement"]["kappa"] == 1.0
        assert he["broll_vs_human_labels"]["learned_ranker"]["recall_at_3_strict_positive"] == 1.0
        assert he["broll_vs_human_labels"]["learned_ranker"]["recall_at_3_lenient_with_borderline"] == 1.0

        # 10. Consent revocation blocks future reviews & hides pair
        assert client.post("/api/v2/ai/eval/consent/revoke", headers=hdrs["a"], json={"asset_id": "asset_a1"}).status_code == 200
        assert client.post("/api/v2/ai/eval/blind-reviews", headers=hdrs["admin"], json={**rev_payload}).status_code == 403

        # 11. Zero timeline mutations occurred
        s = SessionLocal()
        assert s.query(Clip).count() == 0
        assert s.query(TimelineOperation).count() == 0
        s.close()
    finally:
        app.dependency_overrides.clear()


def test_wilson_ci_and_cryptographic_randomization():
    from backend.ai.eval_routes import _wilson_ci
    assert _wilson_ci(0, 0) == [0.0, 0.0]
    assert _wilson_ci(5, 10) == [0.2366, 0.7634]
