"""
FRAMORA AI V4.2 Migration Tests: Upgrade, Preservation, Duplicate/Invalid Detection,
Rollback, and PostgreSQL Offline DDL Compilation.
"""

import io
import os
import sys
from pathlib import Path
import pytest
import sqlalchemy as sa
from alembic import command
from alembic.config import Config

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT / "backend") not in sys.path:
    sys.path.insert(0, str(ROOT / "backend"))


def _alembic_cfg(db_url: str, stdout_buf=None) -> Config:
    cfg = Config(str(ROOT / "alembic.ini"), stdout=stdout_buf or sys.stdout)
    cfg.set_main_option("script_location", str(ROOT / "backend" / "migrations"))
    cfg.set_main_option("sqlalchemy.url", db_url)
    return cfg


def test_alembic_upgrade_and_downgrade_from_0003(tmp_path, monkeypatch):
    db_path = tmp_path / "mig_test.db"
    db_url = f"sqlite:///{db_path}"
    monkeypatch.setenv("DATABASE_URL", db_url)
    # Also update already-imported env config if needed
    import db.config as db_cfg
    monkeypatch.setattr(db_cfg, "DATABASE_URL", db_url, raising=False)

    cfg = _alembic_cfg(db_url)
    command.upgrade(cfg, "0003b_reconcile_auth_admin_schema")
    command.upgrade(cfg, "0004_v4_human_evaluation")

    eng = sa.create_engine(db_url)
    insp = sa.inspect(eng)
    tables = set(insp.get_table_names())
    assert {"blind_highlight_pairs", "blind_highlight_reviews", "broll_human_reviews"} <= tables

    pair_cols = {c["name"] for c in insp.get_columns("blind_highlight_pairs")}
    assert {"owner_user_id", "consent_asset_id", "consent_purpose", "consent_revoked"} <= pair_cols
    uqs = {u["name"] for u in insp.get_unique_constraints("blind_highlight_reviews")}
    assert "uq_blind_review_pair_reviewer" in uqs

    # Rollback to 0003b and re-upgrade
    command.downgrade(cfg, "0003b_reconcile_auth_admin_schema")
    insp2 = sa.inspect(eng)
    assert "blind_highlight_pairs" not in set(insp2.get_table_names())
    command.upgrade(cfg, "0004_v4_human_evaluation")
    assert "blind_highlight_pairs" in set(sa.inspect(eng).get_table_names())
    eng.dispose()


def test_existing_record_preservation_and_duplicate_rejection(tmp_path, monkeypatch):
    import db.config as db_cfg
    db_path = tmp_path / "legacy_preserv.db"
    db_url = f"sqlite:///{db_path}"
    monkeypatch.setenv("DATABASE_URL", db_url)
    monkeypatch.setattr(db_cfg, "DATABASE_URL", db_url, raising=False)

    cfg = _alembic_cfg(db_url)
    command.upgrade(cfg, "0003b_reconcile_auth_admin_schema")

    # Simulate legacy V4 tables created without V4.1 columns/constraints
    eng = sa.create_engine(db_url)
    with eng.begin() as conn:
        conn.execute(sa.text(
            "CREATE TABLE blind_highlight_pairs ("
            "id VARCHAR(36) PRIMARY KEY, project_id VARCHAR(36) NOT NULL, asset_id VARCHAR(36) NOT NULL, "
            "source_video_id VARCHAR(128) NOT NULL, clip_a_source VARCHAR(32) NOT NULL, clip_b_source VARCHAR(32) NOT NULL, "
            "clip_a_json JSON NOT NULL, clip_b_json JSON NOT NULL, model_version VARCHAR(32) NOT NULL, "
            "checkpoint_sha256 VARCHAR(128), category VARCHAR(64) NOT NULL, content_type VARCHAR(64) NOT NULL, "
            "heuristic_neural_disagreement FLOAT NOT NULL, created_at DATETIME NOT NULL)"
        ))
        conn.execute(sa.text(
            "INSERT INTO blind_highlight_pairs VALUES "
            "('p_old', 'proj1', 'a1', 'v1', 'heuristic', 'highlightnet_v2', '{}', '{}', '2.0.0', NULL, 'gen', 'vid', 0.5, '2026-11-25 00:00:00')"
        ))

    command.upgrade(cfg, "0004_v4_human_evaluation")
    with eng.connect() as conn:
        row = conn.execute(sa.text("SELECT id, owner_user_id, consent_asset_id FROM blind_highlight_pairs WHERE id='p_old'")).fetchone()
        assert row is not None
        assert row[1] is None  # Ownership NOT silently invented
        assert row[2] is None  # Consent NOT silently invented

    # Test duplicate detection raises RuntimeError before applying unique constraint
    db_dup = tmp_path / "dup_test.db"
    dup_url = f"sqlite:///{db_dup}"
    monkeypatch.setenv("DATABASE_URL", dup_url)
    monkeypatch.setattr(db_cfg, "DATABASE_URL", dup_url, raising=False)
    cfg_dup = _alembic_cfg(dup_url)
    command.upgrade(cfg_dup, "0003b_reconcile_auth_admin_schema")
    eng_dup = sa.create_engine(dup_url)
    with eng_dup.begin() as conn:
        conn.execute(sa.text(
            "CREATE TABLE blind_highlight_reviews ("
            "id VARCHAR(36) PRIMARY KEY, pair_id VARCHAR(36) NOT NULL, project_id VARCHAR(36) NOT NULL, "
            "source_video_id VARCHAR(128) NOT NULL, reviewer_id VARCHAR(128) NOT NULL, preference VARCHAR(32) NOT NULL, "
            "engagement_a INT NOT NULL, engagement_b INT NOT NULL, context_a INT NOT NULL, context_b INT NOT NULL, "
            "boundary_a INT NOT NULL, boundary_b INT NOT NULL, redundancy_a INT NOT NULL, redundancy_b INT NOT NULL, "
            "notes TEXT, user_consent_verified BOOLEAN NOT NULL, created_at DATETIME NOT NULL)"
        ))
        for rid in ("r1", "r2"):
            conn.execute(sa.text(
                f"INSERT INTO blind_highlight_reviews VALUES ('{rid}', 'p1', 'proj1', 'v1', 'rev1', 'clip_a', 4,3,4,3,4,3,2,3, NULL, 1, '2026-11-25 00:00:00')"
            ))
    with pytest.raises(RuntimeError, match="uq_blind_review_pair_reviewer"):
        command.upgrade(cfg_dup, "0004_v4_human_evaluation")
    eng.dispose()
    eng_dup.dispose()


def test_postgresql_offline_ddl_compilation(monkeypatch, capsys):
    import db.config as db_cfg
    pg_url = "postgresql+psycopg2://user:pass@localhost/framora"
    monkeypatch.setattr(db_cfg, "DATABASE_URL", pg_url, raising=False)
    cfg = _alembic_cfg(pg_url)
    command.upgrade(cfg, "0003_media_intelligence:0004_v4_human_evaluation", sql=True)
    ddl = capsys.readouterr().out
    assert "CREATE TABLE blind_highlight_pairs" in ddl
    assert "uq_blind_review_pair_reviewer" in ddl
    assert "uq_broll_human_review_clip_reviewer" in ddl
    assert "ck_blind_pair_distinct_sources" in ddl
