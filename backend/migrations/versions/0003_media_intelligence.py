"""Add media intelligence fields to media_segments for Phase 2E.

Revision ID: 0003_media_intelligence
Revises: 0002_media_processing_jobs
Create Date: 2026-11-06 12:00:00.000000

"""
from typing import Sequence, Union
from alembic import op
import sqlalchemy as sa

revision: str = '0003_media_intelligence'
down_revision: Union[str, None] = '0002_media_processing_jobs'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.add_column('media_segments', sa.Column('thumbnail_path', sa.String(length=512), nullable=True))
    op.add_column('media_segments', sa.Column('visual_description', sa.Text(), nullable=True))
    op.add_column('media_segments', sa.Column('visual_tags', sa.JSON(), nullable=True))
    op.add_column('media_segments', sa.Column('motion_score', sa.Float(), nullable=True, server_default='0.0'))
    op.add_column('media_segments', sa.Column('confidence_score', sa.Float(), nullable=True, server_default='1.0'))


def downgrade() -> None:
    op.drop_column('media_segments', 'confidence_score')
    op.drop_column('media_segments', 'motion_score')
    op.drop_column('media_segments', 'visual_tags')
    op.drop_column('media_segments', 'visual_description')
    op.drop_column('media_segments', 'thumbnail_path')
