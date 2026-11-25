"""Add V4.1 human evaluation tables, consent fields, and integrity constraints.

Revision ID: 0004_v4_human_evaluation
Revises: 0003b_reconcile_auth_admin_schema
Create Date: 2026-11-25 18:45:00.000000
"""

from typing import Sequence, Union
from alembic import context, op
import sqlalchemy as sa

revision: str = "0004_v4_human_evaluation"
down_revision: Union[str, None] = "0003b_reconcile_auth_admin_schema"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def _preflight_validate_existing(conn, insp) -> None:
    """Detects duplicate or invalid historical records before applying unique/check constraints."""
    tables = set(insp.get_table_names())

    if "blind_highlight_pairs" in tables:
        bad_pairs = conn.execute(
            sa.text(
                "SELECT COUNT(*) FROM blind_highlight_pairs "
                "WHERE clip_a_source NOT IN ('heuristic', 'highlightnet_v2') "
                "OR clip_b_source NOT IN ('heuristic', 'highlightnet_v2') "
                "OR clip_a_source = clip_b_source"
            )
        ).scalar()
        if bad_pairs and bad_pairs > 0:
            raise RuntimeError(
                f"Cannot apply CheckConstraints on blind_highlight_pairs: found {bad_pairs} invalid rows. "
                "Remediate rows where clip_a_source/clip_b_source are invalid or identical before migrating."
            )

    if "blind_highlight_reviews" in tables:
        dups = conn.execute(
            sa.text(
                "SELECT COUNT(*) FROM ("
                "  SELECT pair_id, reviewer_id FROM blind_highlight_reviews "
                "  GROUP BY pair_id, reviewer_id HAVING COUNT(*) > 1"
                ") t"
            )
        ).scalar()
        if dups and dups > 0:
            raise RuntimeError(
                f"Cannot apply uq_blind_review_pair_reviewer: found {dups} duplicate (pair_id, reviewer_id) groups. "
                "Deduplicate blind_highlight_reviews before migrating."
            )
        bad_revs = conn.execute(
            sa.text(
                "SELECT COUNT(*) FROM blind_highlight_reviews "
                "WHERE preference NOT IN ('clip_a', 'clip_b', 'equally_good', 'neither') "
                "OR engagement_a NOT BETWEEN 1 AND 5 OR engagement_b NOT BETWEEN 1 AND 5 "
                "OR context_a NOT BETWEEN 1 AND 5 OR context_b NOT BETWEEN 1 AND 5 "
                "OR boundary_a NOT BETWEEN 1 AND 5 OR boundary_b NOT BETWEEN 1 AND 5 "
                "OR redundancy_a NOT BETWEEN 1 AND 5 OR redundancy_b NOT BETWEEN 1 AND 5"
            )
        ).scalar()
        if bad_revs and bad_revs > 0:
            raise RuntimeError(
                f"Cannot apply CheckConstraints on blind_highlight_reviews: found {bad_revs} invalid rating/preference rows."
            )

    if "broll_human_reviews" in tables:
        br_dups = conn.execute(
            sa.text(
                "SELECT COUNT(*) FROM ("
                "  SELECT source_video_id, candidate_clip_id, reviewer_id FROM broll_human_reviews "
                "  GROUP BY source_video_id, candidate_clip_id, reviewer_id HAVING COUNT(*) > 1"
                ") t"
            )
        ).scalar()
        if br_dups and br_dups > 0:
            raise RuntimeError(
                f"Cannot apply uq_broll_human_review_clip_reviewer: found {br_dups} duplicate (source_video_id, candidate_clip_id, reviewer_id) groups."
            )
        bad_br = conn.execute(
            sa.text(
                "SELECT COUNT(*) FROM broll_human_reviews "
                "WHERE relevance_rating NOT IN ('positive', 'borderline', 'negative') "
                "OR label_provenance != 'human_reviewed'"
            )
        ).scalar()
        if bad_br and bad_br > 0:
            raise RuntimeError(
                f"Cannot apply CheckConstraints on broll_human_reviews: found {bad_br} invalid rating/provenance rows."
            )


def upgrade() -> None:
    if context.is_offline_mode():
        insp = None
        tables = set()
    else:
        conn = op.get_bind()
        insp = sa.inspect(conn)
        tables = set(insp.get_table_names())
        _preflight_validate_existing(conn, insp)

    # 1. blind_highlight_pairs
    if "blind_highlight_pairs" not in tables:
        op.create_table(
            "blind_highlight_pairs",
            sa.Column("id", sa.String(length=36), primary_key=True),
            sa.Column("project_id", sa.String(length=36), nullable=False),
            sa.Column("asset_id", sa.String(length=36), nullable=False),
            sa.Column("source_video_id", sa.String(length=128), nullable=False),
            sa.Column("owner_user_id", sa.String(length=36), nullable=True),
            sa.Column("clip_a_source", sa.String(length=32), nullable=False),
            sa.Column("clip_b_source", sa.String(length=32), nullable=False),
            sa.Column("clip_a_json", sa.JSON(), nullable=False),
            sa.Column("clip_b_json", sa.JSON(), nullable=False),
            sa.Column("model_version", sa.String(length=32), nullable=False, server_default="2.0.0"),
            sa.Column("checkpoint_sha256", sa.String(length=128), nullable=True),
            sa.Column("category", sa.String(length=64), nullable=False, server_default="general"),
            sa.Column("content_type", sa.String(length=64), nullable=False, server_default="video"),
            sa.Column("heuristic_neural_disagreement", sa.Float(), nullable=False, server_default="0.0"),
            sa.Column("consent_asset_id", sa.String(length=36), nullable=True),
            sa.Column("consent_purpose", sa.String(length=64), nullable=True, server_default="blind_highlight_eval"),
            sa.Column("consent_revoked", sa.Boolean(), nullable=False, server_default=sa.false()),
            sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
            sa.CheckConstraint("clip_a_source IN ('heuristic', 'highlightnet_v2')", name="ck_blind_pair_clip_a_src"),
            sa.CheckConstraint("clip_b_source IN ('heuristic', 'highlightnet_v2')", name="ck_blind_pair_clip_b_src"),
            sa.CheckConstraint("clip_a_source != clip_b_source", name="ck_blind_pair_distinct_sources"),
        )
        op.create_index("ix_blind_highlight_pairs_project_id", "blind_highlight_pairs", ["project_id"])
        op.create_index("ix_blind_highlight_pairs_source_video_id", "blind_highlight_pairs", ["source_video_id"])
        op.create_index("ix_blind_highlight_pairs_owner_user_id", "blind_highlight_pairs", ["owner_user_id"])
    else:
        existing_cols = {c["name"] for c in insp.get_columns("blind_highlight_pairs")}
        existing_cks = {c["name"] for c in insp.get_check_constraints("blind_highlight_pairs")}
        existing_idx = {i["name"] for i in insp.get_indexes("blind_highlight_pairs")}
        with op.batch_alter_table("blind_highlight_pairs") as batch:
            if "owner_user_id" not in existing_cols:
                batch.add_column(sa.Column("owner_user_id", sa.String(length=36), nullable=True))
            if "consent_asset_id" not in existing_cols:
                batch.add_column(sa.Column("consent_asset_id", sa.String(length=36), nullable=True))
            if "consent_purpose" not in existing_cols:
                batch.add_column(sa.Column("consent_purpose", sa.String(length=64), nullable=True))
            if "consent_revoked" not in existing_cols:
                batch.add_column(sa.Column("consent_revoked", sa.Boolean(), nullable=False, server_default=sa.false()))
            if "ck_blind_pair_clip_a_src" not in existing_cks:
                batch.create_check_constraint("ck_blind_pair_clip_a_src", "clip_a_source IN ('heuristic', 'highlightnet_v2')")
            if "ck_blind_pair_clip_b_src" not in existing_cks:
                batch.create_check_constraint("ck_blind_pair_clip_b_src", "clip_b_source IN ('heuristic', 'highlightnet_v2')")
            if "ck_blind_pair_distinct_sources" not in existing_cks:
                batch.create_check_constraint("ck_blind_pair_distinct_sources", "clip_a_source != clip_b_source")
        if "ix_blind_highlight_pairs_owner_user_id" not in existing_idx:
            op.create_index("ix_blind_highlight_pairs_owner_user_id", "blind_highlight_pairs", ["owner_user_id"])

    # 2. blind_highlight_reviews
    if "blind_highlight_reviews" not in tables:
        op.create_table(
            "blind_highlight_reviews",
            sa.Column("id", sa.String(length=36), primary_key=True),
            sa.Column("pair_id", sa.String(length=36), sa.ForeignKey("blind_highlight_pairs.id", ondelete="CASCADE"), nullable=False),
            sa.Column("project_id", sa.String(length=36), nullable=False),
            sa.Column("source_video_id", sa.String(length=128), nullable=False),
            sa.Column("reviewer_id", sa.String(length=128), nullable=False),
            sa.Column("preference", sa.String(length=32), nullable=False),
            sa.Column("engagement_a", sa.Integer(), nullable=False),
            sa.Column("engagement_b", sa.Integer(), nullable=False),
            sa.Column("context_a", sa.Integer(), nullable=False),
            sa.Column("context_b", sa.Integer(), nullable=False),
            sa.Column("boundary_a", sa.Integer(), nullable=False),
            sa.Column("boundary_b", sa.Integer(), nullable=False),
            sa.Column("redundancy_a", sa.Integer(), nullable=False),
            sa.Column("redundancy_b", sa.Integer(), nullable=False),
            sa.Column("notes", sa.Text(), nullable=True),
            sa.Column("user_consent_verified", sa.Boolean(), nullable=False, server_default=sa.true()),
            sa.Column("consent_asset_id", sa.String(length=36), nullable=True),
            sa.Column("consent_purpose", sa.String(length=64), nullable=True, server_default="blind_highlight_eval"),
            sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
            sa.UniqueConstraint("pair_id", "reviewer_id", name="uq_blind_review_pair_reviewer"),
            sa.CheckConstraint("preference IN ('clip_a', 'clip_b', 'equally_good', 'neither')", name="ck_blind_review_pref"),
            sa.CheckConstraint("engagement_a BETWEEN 1 AND 5 AND engagement_b BETWEEN 1 AND 5", name="ck_blind_review_eng"),
            sa.CheckConstraint("context_a BETWEEN 1 AND 5 AND context_b BETWEEN 1 AND 5", name="ck_blind_review_ctx"),
            sa.CheckConstraint("boundary_a BETWEEN 1 AND 5 AND boundary_b BETWEEN 1 AND 5", name="ck_blind_review_bnd"),
            sa.CheckConstraint("redundancy_a BETWEEN 1 AND 5 AND redundancy_b BETWEEN 1 AND 5", name="ck_blind_review_red"),
        )
        op.create_index("ix_blind_highlight_reviews_pair_id", "blind_highlight_reviews", ["pair_id"])
        op.create_index("ix_blind_highlight_reviews_project_id", "blind_highlight_reviews", ["project_id"])
        op.create_index("ix_blind_highlight_reviews_source_video_id", "blind_highlight_reviews", ["source_video_id"])
        op.create_index("ix_blind_highlight_reviews_reviewer_id", "blind_highlight_reviews", ["reviewer_id"])
    else:
        existing_cols = {c["name"] for c in insp.get_columns("blind_highlight_reviews")}
        existing_uqs = {u["name"] for u in insp.get_unique_constraints("blind_highlight_reviews")}
        existing_cks = {c["name"] for c in insp.get_check_constraints("blind_highlight_reviews")}
        with op.batch_alter_table("blind_highlight_reviews") as batch:
            if "consent_asset_id" not in existing_cols:
                batch.add_column(sa.Column("consent_asset_id", sa.String(length=36), nullable=True))
            if "consent_purpose" not in existing_cols:
                batch.add_column(sa.Column("consent_purpose", sa.String(length=64), nullable=True))
            if "uq_blind_review_pair_reviewer" not in existing_uqs:
                batch.create_unique_constraint("uq_blind_review_pair_reviewer", ["pair_id", "reviewer_id"])
            if "ck_blind_review_pref" not in existing_cks:
                batch.create_check_constraint("ck_blind_review_pref", "preference IN ('clip_a', 'clip_b', 'equally_good', 'neither')")
            if "ck_blind_review_eng" not in existing_cks:
                batch.create_check_constraint("ck_blind_review_eng", "engagement_a BETWEEN 1 AND 5 AND engagement_b BETWEEN 1 AND 5")
            if "ck_blind_review_ctx" not in existing_cks:
                batch.create_check_constraint("ck_blind_review_ctx", "context_a BETWEEN 1 AND 5 AND context_b BETWEEN 1 AND 5")
            if "ck_blind_review_bnd" not in existing_cks:
                batch.create_check_constraint("ck_blind_review_bnd", "boundary_a BETWEEN 1 AND 5 AND boundary_b BETWEEN 1 AND 5")
            if "ck_blind_review_red" not in existing_cks:
                batch.create_check_constraint("ck_blind_review_red", "redundancy_a BETWEEN 1 AND 5 AND redundancy_b BETWEEN 1 AND 5")

    # 3. broll_human_reviews
    if "broll_human_reviews" not in tables:
        op.create_table(
            "broll_human_reviews",
            sa.Column("id", sa.String(length=36), primary_key=True),
            sa.Column("source_video_id", sa.String(length=128), nullable=False),
            sa.Column("transcript_segment", sa.Text(), nullable=False),
            sa.Column("candidate_clip_id", sa.String(length=128), nullable=False),
            sa.Column("candidate_description", sa.Text(), nullable=False),
            sa.Column("relevance_rating", sa.String(length=32), nullable=False),
            sa.Column("reviewer_id", sa.String(length=128), nullable=False),
            sa.Column("label_provenance", sa.String(length=64), nullable=False, server_default="human_reviewed"),
            sa.Column("category", sa.String(length=64), nullable=False, server_default="general"),
            sa.Column("content_type", sa.String(length=64), nullable=False, server_default="video"),
            sa.Column("lexical_score", sa.Float(), nullable=True),
            sa.Column("visual_embedding_score", sa.Float(), nullable=True),
            sa.Column("learned_ranker_score", sa.Float(), nullable=True),
            sa.Column("model_version", sa.String(length=32), nullable=False, server_default="1.0.0"),
            sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
            sa.UniqueConstraint("source_video_id", "candidate_clip_id", "reviewer_id", name="uq_broll_human_review_clip_reviewer"),
            sa.CheckConstraint("relevance_rating IN ('positive', 'borderline', 'negative')", name="ck_broll_human_rating"),
            sa.CheckConstraint("label_provenance = 'human_reviewed'", name="ck_broll_human_provenance"),
        )
        op.create_index("ix_broll_human_reviews_source_video_id", "broll_human_reviews", ["source_video_id"])
        op.create_index("ix_broll_human_reviews_reviewer_id", "broll_human_reviews", ["reviewer_id"])
    else:
        existing_uqs = {u["name"] for u in insp.get_unique_constraints("broll_human_reviews")}
        existing_cks = {c["name"] for c in insp.get_check_constraints("broll_human_reviews")}
        with op.batch_alter_table("broll_human_reviews") as batch:
            if "uq_broll_human_review_clip_reviewer" not in existing_uqs:
                batch.create_unique_constraint("uq_broll_human_review_clip_reviewer", ["source_video_id", "candidate_clip_id", "reviewer_id"])
            if "ck_broll_human_rating" not in existing_cks:
                batch.create_check_constraint("ck_broll_human_rating", "relevance_rating IN ('positive', 'borderline', 'negative')")
            if "ck_broll_human_provenance" not in existing_cks:
                batch.create_check_constraint("ck_broll_human_provenance", "label_provenance = 'human_reviewed'")


def downgrade() -> None:
    if context.is_offline_mode():
        tables = {"broll_human_reviews", "blind_highlight_reviews", "blind_highlight_pairs"}
    else:
        conn = op.get_bind()
        insp = sa.inspect(conn)
        tables = set(insp.get_table_names())
    if "broll_human_reviews" in tables:
        op.drop_table("broll_human_reviews")
    if "blind_highlight_reviews" in tables:
        op.drop_table("blind_highlight_reviews")
    if "blind_highlight_pairs" in tables:
        op.drop_table("blind_highlight_pairs")
