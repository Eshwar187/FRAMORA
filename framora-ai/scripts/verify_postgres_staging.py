"""
FRAMORA V4.2.4 PostgreSQL Staging Migration Verification Script.

Refuses to run unless STAGING_DATABASE_URL is set and differs from DATABASE_URL.
Reproduces the 26-table production starting schema, seeds representative Auth/Admin
and NULL-ownership records, runs `alembic stamp 0003_media_intelligence` +
`alembic upgrade head`, verifies all 29 tables & preserved rows, and tests downgrade
on the disposable staging database.
"""

import os
import sys
from pathlib import Path
import sqlalchemy as sa
from alembic import command
from alembic.config import Config

ROOT = Path(__file__).resolve().parent.parent.parent
sys.path.insert(0, str(ROOT / "backend"))


def main() -> None:
    staging_url = os.getenv("STAGING_DATABASE_URL", "").strip()
    prod_url = os.getenv("DATABASE_URL", "").strip()
    if not staging_url or not staging_url.startswith("postgresql"):
        raise SystemExit("ERROR: Set STAGING_DATABASE_URL to an isolated PostgreSQL staging database.")
    if prod_url and staging_url == prod_url:
        raise SystemExit("ABORT: STAGING_DATABASE_URL must NEVER equal production DATABASE_URL.")

    import db.config as db_cfg
    from db.config import Base
    import db.models  # noqa: F401

    db_cfg.DATABASE_URL = staging_url
    eng = sa.create_engine(staging_url)

    # 1. Verify clean staging DB & PostgreSQL version
    with eng.connect() as conn:
        pg_ver = conn.execute(sa.text("SELECT version()")).scalar()
        print("Staging PostgreSQL:", pg_ver)

    # 2. Reproduce 26-table production starting schema (without V4 eval tables & alembic_version)
    pre_v4_tables = [
        t for name, t in Base.metadata.tables.items()
        if name not in ("blind_highlight_pairs", "blind_highlight_reviews", "broll_human_reviews")
    ]
    Base.metadata.create_all(bind=eng, tables=pre_v4_tables)
    with eng.begin() as conn:
        conn.execute(sa.text(
            "INSERT INTO users (id, email, hashed_password, is_active, is_superuser, role, is_suspended, storage_quota_bytes, used_storage_bytes, created_at, updated_at) "
            "VALUES ('stg_u1', 'stg_u1@example.com', 'hash', true, false, 'user', false, 5368709120, 0, NOW(), NOW()) "
            "ON CONFLICT (id) DO NOTHING"
        ))
        conn.execute(sa.text(
            "INSERT INTO projects (id, user_id, title, current_version_number, created_at, updated_at) "
            "VALUES ('stg_legacy_proj', NULL, 'Legacy Staging Project', 1, NOW(), NOW()) "
            "ON CONFLICT (id) DO NOTHING"
        ))

    # 3. Stamp 0003_media_intelligence and upgrade head
    cfg = Config(str(ROOT / "alembic.ini"))
    cfg.set_main_option("script_location", str(ROOT / "backend" / "migrations"))
    cfg.set_main_option("sqlalchemy.url", staging_url)

    command.stamp(cfg, "0003_media_intelligence")
    command.upgrade(cfg, "head")

    # 4. Verify all 29 tables, revision, preserved user, and preserved NULL ownership
    insp = sa.inspect(eng)
    tables = set(insp.get_table_names()) - {"alembic_version"}
    assert len(tables) == 29, f"Expected 29 tables, found {len(tables)}"
    with eng.connect() as conn:
        rev = conn.execute(sa.text("SELECT version_num FROM alembic_version")).scalar()
        assert rev == "0004_v4_human_evaluation", f"Unexpected revision: {rev}"
        u_email = conn.execute(sa.text("SELECT email FROM users WHERE id='stg_u1'")).scalar()
        p_owner = conn.execute(sa.text("SELECT user_id FROM projects WHERE id='stg_legacy_proj'")).scalar()
        assert u_email == "stg_u1@example.com"
        assert p_owner is None

    # 5. Disposable downgrade verification
    command.downgrade(cfg, "0003b_reconcile_auth_admin_schema")
    assert "blind_highlight_pairs" not in set(sa.inspect(eng).get_table_names())
    command.upgrade(cfg, "head")
    assert "blind_highlight_pairs" in set(sa.inspect(eng).get_table_names())
    print("PostgreSQL staging migration verification PASSED (29 tables, head=0004_v4_human_evaluation).")


if __name__ == "__main__":
    main()
