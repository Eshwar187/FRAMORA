"""Reconcile Phase 2H Auth & Phase 2K Admin tables and user_id tenancy columns.

Revision ID: 0003b_reconcile_auth_admin_schema
Revises: 0003_media_intelligence
Create Date: 2026-11-25 19:10:00.000000
"""

from typing import Dict, List, Sequence, Set, Tuple, Union
from alembic import context, op
import sqlalchemy as sa

revision: str = "0003b_reconcile_auth_admin_schema"
down_revision: Union[str, None] = "0003_media_intelligence"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


EXPECTED_AUTH_ADMIN_SPECS: Dict[str, Dict[str, object]] = {
    "users": {
        "columns": {
            "id", "email", "hashed_password", "full_name", "is_active", "is_superuser",
            "role", "is_suspended", "suspended_at", "suspension_reason",
            "storage_quota_bytes", "used_storage_bytes", "preferences_json",
            "password_changed_at", "deleted_at", "created_at", "updated_at",
        },
        "pk": ["id"],
        "fks": [],
        "unique_cols": {"email"},
    },
    "token_revocations": {
        "columns": {"id", "jti", "token_type", "user_id", "expires_at", "revoked_at"},
        "pk": ["id"],
        "fks": [("user_id", "users")],
        "unique_cols": {"jti"},
    },
    "refresh_tokens": {
        "columns": {
            "id", "jti", "family_id", "user_id", "is_revoked", "is_used",
            "expires_at", "created_at", "rotated_at", "replaced_by_jti",
        },
        "pk": ["id"],
        "fks": [("user_id", "users")],
        "unique_cols": {"jti"},
    },
    "admin_audit_logs": {
        "columns": {
            "id", "actor_id", "actor_email", "action", "target_resource", "target_id",
            "previous_value_json", "new_value_json", "reason", "ip_address", "status", "created_at",
        },
        "pk": ["id"],
        "fks": [("actor_id", "users")],
        "unique_cols": set(),
    },
    "feature_flags": {
        "columns": {
            "id", "key", "name", "description", "is_enabled",
            "rollout_percentage", "user_targets_json", "updated_at", "updated_by",
        },
        "pk": ["id"],
        "fks": [],
        "unique_cols": {"key"},
    },
    "ai_service_configs": {
        "columns": {
            "id", "capability_id", "name", "is_enabled", "max_processing_duration_sec",
            "rate_limit_per_min", "config_json", "updated_at", "updated_by",
        },
        "pk": ["id"],
        "fks": [],
        "unique_cols": {"capability_id"},
    },
    "system_settings": {
        "columns": {"key", "value_json", "updated_at", "updated_by"},
        "pk": ["key"],
        "fks": [],
        "unique_cols": set(),
    },
}

TENANCY_TABLES = [
    "projects",
    "media_assets",
    "upload_sessions",
    "render_jobs",
    "media_processing_jobs",
]


def _validate_existing_table(insp, table_name: str, spec: Dict[str, object]) -> None:
    cols = {c["name"] for c in insp.get_columns(table_name)}
    expected_cols: Set[str] = spec["columns"]  # type: ignore[assignment]
    missing = sorted(expected_cols - cols)
    if missing:
        raise RuntimeError(
            f"Incompatible existing table '{table_name}': missing expected columns {missing}."
        )
    pk = insp.get_pk_constraint(table_name).get("constrained_columns", [])
    if pk != spec["pk"]:
        raise RuntimeError(
            f"Incompatible existing table '{table_name}': primary key {pk} != expected {spec['pk']}."
        )
    fk_pairs = {(tuple(fk["constrained_columns"]), fk["referred_table"]) for fk in insp.get_foreign_keys(table_name)}
    for col, ref_tbl in spec["fks"]:  # type: ignore[attr-defined]
        if ((col,), ref_tbl) not in fk_pairs:
            raise RuntimeError(
                f"Incompatible existing table '{table_name}': missing FK ({col}) -> {ref_tbl}."
            )
    uq_cols: Set[str] = set()
    for uq in insp.get_unique_constraints(table_name):
        if len(uq["column_names"]) == 1:
            uq_cols.add(uq["column_names"][0])
    for idx in insp.get_indexes(table_name):
        if idx.get("unique") and len(idx["column_names"]) == 1:
            uq_cols.add(idx["column_names"][0])
    for req_uq in spec["unique_cols"]:  # type: ignore[attr-defined]
        if req_uq not in uq_cols:
            raise RuntimeError(
                f"Incompatible existing table '{table_name}': missing unique constraint/index on '{req_uq}'."
            )


def _create_table_by_name(name: str) -> None:
    if name == "users":
        op.create_table(
            "users",
            sa.Column("id", sa.String(length=36), primary_key=True),
            sa.Column("email", sa.String(length=255), nullable=False),
            sa.Column("hashed_password", sa.String(length=255), nullable=False),
            sa.Column("full_name", sa.String(length=255), nullable=True),
            sa.Column("is_active", sa.Boolean(), nullable=False, server_default=sa.true()),
            sa.Column("is_superuser", sa.Boolean(), nullable=False, server_default=sa.false()),
            sa.Column("role", sa.String(length=32), nullable=False, server_default="user"),
            sa.Column("is_suspended", sa.Boolean(), nullable=False, server_default=sa.false()),
            sa.Column("suspended_at", sa.DateTime(timezone=True), nullable=True),
            sa.Column("suspension_reason", sa.String(length=255), nullable=True),
            sa.Column("storage_quota_bytes", sa.BigInteger(), nullable=False, server_default="5368709120"),
            sa.Column("used_storage_bytes", sa.BigInteger(), nullable=False, server_default="0"),
            sa.Column("preferences_json", sa.JSON(), nullable=True),
            sa.Column("password_changed_at", sa.DateTime(timezone=True), nullable=True),
            sa.Column("deleted_at", sa.DateTime(timezone=True), nullable=True),
            sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
            sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        )
        op.create_index("ix_users_email", "users", ["email"], unique=True)
    elif name == "token_revocations":
        op.create_table(
            "token_revocations",
            sa.Column("id", sa.String(length=36), primary_key=True),
            sa.Column("jti", sa.String(length=64), nullable=False),
            sa.Column("token_type", sa.String(length=16), nullable=False),
            sa.Column("user_id", sa.String(length=36), sa.ForeignKey("users.id", ondelete="CASCADE"), nullable=False),
            sa.Column("expires_at", sa.DateTime(timezone=True), nullable=False),
            sa.Column("revoked_at", sa.DateTime(timezone=True), nullable=False),
        )
        op.create_index("ix_token_revocations_jti", "token_revocations", ["jti"], unique=True)
        op.create_index("ix_token_revocations_user_id", "token_revocations", ["user_id"])
    elif name == "refresh_tokens":
        op.create_table(
            "refresh_tokens",
            sa.Column("id", sa.String(length=36), primary_key=True),
            sa.Column("jti", sa.String(length=64), nullable=False),
            sa.Column("family_id", sa.String(length=64), nullable=False),
            sa.Column("user_id", sa.String(length=36), sa.ForeignKey("users.id", ondelete="CASCADE"), nullable=False),
            sa.Column("is_revoked", sa.Boolean(), nullable=False, server_default=sa.false()),
            sa.Column("is_used", sa.Boolean(), nullable=False, server_default=sa.false()),
            sa.Column("expires_at", sa.DateTime(timezone=True), nullable=False),
            sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
            sa.Column("rotated_at", sa.DateTime(timezone=True), nullable=True),
            sa.Column("replaced_by_jti", sa.String(length=64), nullable=True),
        )
        op.create_index("ix_refresh_tokens_jti", "refresh_tokens", ["jti"], unique=True)
        op.create_index("ix_refresh_tokens_family_id", "refresh_tokens", ["family_id"])
        op.create_index("ix_refresh_tokens_user_id", "refresh_tokens", ["user_id"])
    elif name == "admin_audit_logs":
        op.create_table(
            "admin_audit_logs",
            sa.Column("id", sa.String(length=36), primary_key=True),
            sa.Column("actor_id", sa.String(length=36), sa.ForeignKey("users.id", ondelete="SET NULL"), nullable=True),
            sa.Column("actor_email", sa.String(length=255), nullable=False),
            sa.Column("action", sa.String(length=64), nullable=False),
            sa.Column("target_resource", sa.String(length=64), nullable=False),
            sa.Column("target_id", sa.String(length=128), nullable=True),
            sa.Column("previous_value_json", sa.JSON(), nullable=True),
            sa.Column("new_value_json", sa.JSON(), nullable=True),
            sa.Column("reason", sa.String(length=500), nullable=True),
            sa.Column("ip_address", sa.String(length=64), nullable=True),
            sa.Column("status", sa.String(length=32), nullable=False, server_default="success"),
            sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        )
        op.create_index("ix_admin_audit_logs_actor_email", "admin_audit_logs", ["actor_email"])
        op.create_index("ix_admin_audit_logs_action", "admin_audit_logs", ["action"])
        op.create_index("ix_admin_audit_logs_target_resource", "admin_audit_logs", ["target_resource"])
        op.create_index("ix_admin_audit_logs_created_at", "admin_audit_logs", ["created_at"])
        op.create_index("idx_audit_actor_action", "admin_audit_logs", ["actor_email", "action"])
        op.create_index("idx_audit_target", "admin_audit_logs", ["target_resource", "target_id"])
    elif name == "feature_flags":
        op.create_table(
            "feature_flags",
            sa.Column("id", sa.String(length=36), primary_key=True),
            sa.Column("key", sa.String(length=64), nullable=False),
            sa.Column("name", sa.String(length=128), nullable=False),
            sa.Column("description", sa.String(length=500), nullable=True),
            sa.Column("is_enabled", sa.Boolean(), nullable=False, server_default=sa.true()),
            sa.Column("rollout_percentage", sa.Integer(), nullable=False, server_default="100"),
            sa.Column("user_targets_json", sa.JSON(), nullable=False),
            sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
            sa.Column("updated_by", sa.String(length=255), nullable=True),
        )
        op.create_index("ix_feature_flags_key", "feature_flags", ["key"], unique=True)
    elif name == "ai_service_configs":
        op.create_table(
            "ai_service_configs",
            sa.Column("id", sa.String(length=36), primary_key=True),
            sa.Column("capability_id", sa.String(length=64), nullable=False),
            sa.Column("name", sa.String(length=128), nullable=False),
            sa.Column("is_enabled", sa.Boolean(), nullable=False, server_default=sa.true()),
            sa.Column("max_processing_duration_sec", sa.Float(), nullable=False, server_default="300.0"),
            sa.Column("rate_limit_per_min", sa.Integer(), nullable=False, server_default="30"),
            sa.Column("config_json", sa.JSON(), nullable=False),
            sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
            sa.Column("updated_by", sa.String(length=255), nullable=True),
        )
        op.create_index("ix_ai_service_configs_capability_id", "ai_service_configs", ["capability_id"], unique=True)
    elif name == "system_settings":
        op.create_table(
            "system_settings",
            sa.Column("key", sa.String(length=64), primary_key=True),
            sa.Column("value_json", sa.JSON(), nullable=False),
            sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
            sa.Column("updated_by", sa.String(length=255), nullable=True),
        )


def upgrade() -> None:
    if context.is_offline_mode():
        for tname in EXPECTED_AUTH_ADMIN_SPECS:
            _create_table_by_name(tname)
        for tbl in TENANCY_TABLES:
            op.add_column(tbl, sa.Column("user_id", sa.String(length=36), nullable=True))
            op.create_foreign_key(f"fk_{tbl}_user_id_users", tbl, "users", ["user_id"], ["id"], ondelete="SET NULL")
            op.create_index(f"ix_{tbl}_user_id", tbl, ["user_id"])
        return

    conn = op.get_bind()
    insp = sa.inspect(conn)
    existing_tables = set(insp.get_table_names())

    # 1. Reconcile the 7 Auth/Admin tables (create if missing, validate if present)
    for tname, spec in EXPECTED_AUTH_ADMIN_SPECS.items():
        if tname not in existing_tables:
            _create_table_by_name(tname)
        else:
            _validate_existing_table(insp, tname, spec)

    # 2. Reconcile the 5 user_id tenancy columns & FKs (preserve NULL for legacy rows)
    for tbl in TENANCY_TABLES:
        if tbl not in existing_tables:
            raise RuntimeError(f"Expected baseline table '{tbl}' missing from database.")
        cols = {c["name"]: c for c in insp.get_columns(tbl)}
        if "user_id" not in cols:
            with op.batch_alter_table(tbl) as batch:
                batch.add_column(sa.Column("user_id", sa.String(length=36), nullable=True))
                batch.create_foreign_key(f"fk_{tbl}_user_id_users", "users", ["user_id"], ["id"], ondelete="SET NULL")
            op.create_index(f"ix_{tbl}_user_id", tbl, ["user_id"])
        else:
            fk_pairs = {(tuple(fk["constrained_columns"]), fk["referred_table"]) for fk in insp.get_foreign_keys(tbl)}
            if (("user_id",), "users") not in fk_pairs:
                raise RuntimeError(
                    f"Incompatible existing column '{tbl}.user_id': missing FK to users(id)."
                )


def downgrade() -> None:
    if context.is_offline_mode():
        for tbl in reversed(TENANCY_TABLES):
            op.drop_index(f"ix_{tbl}_user_id", table_name=tbl)
            op.drop_constraint(f"fk_{tbl}_user_id_users", tbl, type_="foreignkey")
            op.drop_column(tbl, "user_id")
        for tname in reversed(list(EXPECTED_AUTH_ADMIN_SPECS.keys())):
            op.drop_table(tname)
        return

    conn = op.get_bind()
    insp = sa.inspect(conn)
    existing_tables = set(insp.get_table_names())
    for tbl in reversed(TENANCY_TABLES):
        if tbl in existing_tables:
            cols = {c["name"] for c in insp.get_columns(tbl)}
            if "user_id" in cols:
                idxs = {i["name"] for i in insp.get_indexes(tbl)}
                if f"ix_{tbl}_user_id" in idxs:
                    op.drop_index(f"ix_{tbl}_user_id", table_name=tbl)
                with op.batch_alter_table(tbl) as batch:
                    fks = {fk["name"] for fk in insp.get_foreign_keys(tbl) if fk.get("name")}
                    if f"fk_{tbl}_user_id_users" in fks:
                        batch.drop_constraint(f"fk_{tbl}_user_id_users", type_="foreignkey")
                    batch.drop_column("user_id")
    for tname in reversed(list(EXPECTED_AUTH_ADMIN_SPECS.keys())):
        if tname in existing_tables:
            op.drop_table(tname)
