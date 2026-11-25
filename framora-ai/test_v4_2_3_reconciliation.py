"""
FRAMORA AI V4.2.3 Auth/Admin Schema Reconciliation & Alembic Graph Tests.
"""

import sys
from pathlib import Path
import pytest
import sqlalchemy as sa
from alembic import command
from alembic.config import Config

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT / "backend") not in sys.path:
    sys.path.insert(0, str(ROOT / "backend"))


def _cfg(db_url: str) -> Config:
    c = Config(str(ROOT / "alembic.ini"))
    c.set_main_option("script_location", str(ROOT / "backend" / "migrations"))
    c.set_main_option("sqlalchemy.url", db_url)
    return c


def test_fresh_database_upgrade_to_head_and_downgrade(tmp_path, monkeypatch):
    import db.config as db_cfg
    db_url = f"sqlite:///{tmp_path / 'fresh.db'}"
    monkeypatch.setattr(db_cfg, "DATABASE_URL", db_url, raising=False)
    cfg = _cfg(db_url)
    command.upgrade(cfg, "head")

    eng = sa.create_engine(db_url)
    tables = set(sa.inspect(eng).get_table_names()) - {"alembic_version"}
    assert len(tables) == 29  # 19 baseline + 7 auth/admin + 3 evaluation
    assert {"users", "refresh_tokens", "token_revocations", "admin_audit_logs", "feature_flags", "ai_service_configs", "system_settings"} <= tables
    assert {"blind_highlight_pairs", "blind_highlight_reviews", "broll_human_reviews"} <= tables

    command.downgrade(cfg, "0003_media_intelligence")
    tables_after = set(sa.inspect(eng).get_table_names()) - {"alembic_version"}
    assert len(tables_after) == 19
    eng.dispose()


def test_production_like_26_table_reconciliation_preserves_rows_and_null_ownership(tmp_path, monkeypatch):
    import db.config as db_cfg
    from db.config import Base
    import db.models  # noqa: F401

    db_url = f"sqlite:///{tmp_path / 'prod_like.db'}"
    monkeypatch.setattr(db_cfg, "DATABASE_URL", db_url, raising=False)
    eng = sa.create_engine(db_url)
    # Create all 26 pre-V4 tables (exclude the 3 V4 evaluation tables)
    pre_v4_tables = [
        t for name, t in Base.metadata.tables.items()
        if name not in ("blind_highlight_pairs", "blind_highlight_reviews", "broll_human_reviews")
    ]
    Base.metadata.create_all(bind=eng, tables=pre_v4_tables)
    with eng.begin() as conn:
        conn.execute(sa.text(
            "INSERT INTO users (id, email, hashed_password, is_active, is_superuser, role, is_suspended, storage_quota_bytes, used_storage_bytes, created_at, updated_at) "
            "VALUES ('u1', 'u1@example.com', 'hash', 1, 0, 'user', 0, 1000, 0, '2026-11-25 00:00:00', '2026-11-25 00:00:00')"
        ))
        conn.execute(sa.text(
            "INSERT INTO projects (id, user_id, title, current_version_number, created_at, updated_at) "
            "VALUES ('legacy_proj', NULL, 'Legacy Project', 1, '2026-11-25 00:00:00', '2026-11-25 00:00:00')"
        ))

    cfg = _cfg(db_url)
    command.stamp(cfg, "0003_media_intelligence")
    command.upgrade(cfg, "head")

    with eng.connect() as conn:
        u_row = conn.execute(sa.text("SELECT email FROM users WHERE id='u1'")).fetchone()
        p_row = conn.execute(sa.text("SELECT user_id FROM projects WHERE id='legacy_proj'")).fetchone()
        assert u_row[0] == "u1@example.com"
        assert p_row[0] is None  # Legacy NULL ownership preserved, never fabricated
    assert "blind_highlight_pairs" in set(sa.inspect(eng).get_table_names())
    eng.dispose()


def test_partial_auth_tables_and_incompatible_schema_rejection(tmp_path, monkeypatch):
    import db.config as db_cfg
    db_url = f"sqlite:///{tmp_path / 'partial.db'}"
    monkeypatch.setattr(db_cfg, "DATABASE_URL", db_url, raising=False)
    cfg = _cfg(db_url)
    command.upgrade(cfg, "0003_media_intelligence")

    # Create incompatible users table (missing 'role' column)
    eng = sa.create_engine(db_url)
    with eng.begin() as conn:
        conn.execute(sa.text("CREATE TABLE users (id VARCHAR(36) PRIMARY KEY, email VARCHAR(255) UNIQUE NOT NULL)"))

    with pytest.raises(RuntimeError, match="Incompatible existing table 'users'"):
        command.upgrade(cfg, "0003b_reconcile_auth_admin_schema")
    eng.dispose()


def test_postgresql_offline_ddl_0003_to_head(monkeypatch, capsys):
    import db.config as db_cfg
    pg_url = "postgresql+psycopg2://user:pass@localhost/framora"
    monkeypatch.setattr(db_cfg, "DATABASE_URL", pg_url, raising=False)
    cfg = _cfg(pg_url)
    command.upgrade(cfg, "0003_media_intelligence:0004_v4_human_evaluation", sql=True)
    ddl = capsys.readouterr().out
    assert "CREATE TABLE users" in ddl
    assert "ADD COLUMN user_id VARCHAR(36)" in ddl
    assert "CREATE TABLE blind_highlight_pairs" in ddl
    assert "uq_blind_review_pair_reviewer" in ddl
