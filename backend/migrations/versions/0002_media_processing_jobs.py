"""Add media_processing_jobs table for Phase 2B background workers.

Revision ID: 0002_media_processing_jobs
Revises: 0001_initial_schema
Create Date: 2026-11-05 20:00:00.000000

"""
from typing import Sequence, Union
from alembic import op
import sqlalchemy as sa

revision: str = '0002_media_processing_jobs'
down_revision: Union[str, None] = '0001_initial_schema'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None

def upgrade() -> None:
    op.create_table(
        'media_processing_jobs',
        sa.Column('id', sa.String(length=36), primary_key=True),
        sa.Column('project_id', sa.String(length=36), sa.ForeignKey('projects.id', ondelete='CASCADE'), nullable=False),
        sa.Column('asset_id', sa.String(length=36), sa.ForeignKey('media_assets.id', ondelete='CASCADE'), nullable=False),
        sa.Column('job_type', sa.String(length=64), nullable=False, server_default='ingest_pipeline'),
        sa.Column('status', sa.String(length=32), nullable=False, server_default='queued'),
        sa.Column('progress_percent', sa.Integer(), nullable=False, server_default='0'),
        sa.Column('current_stage', sa.String(length=64), nullable=False, server_default='queued'),
        sa.Column('celery_task_id', sa.String(length=128), nullable=True),
        sa.Column('error_message', sa.Text(), nullable=True),
        sa.Column('retry_count', sa.Integer(), nullable=False, server_default='0'),
        sa.Column('max_retries', sa.Integer(), nullable=False, server_default='3'),
        sa.Column('logs_json', sa.JSON(), nullable=False),
        sa.Column('result_json', sa.JSON(), nullable=True),
        sa.Column('created_at', sa.DateTime(timezone=True), nullable=False),
        sa.Column('updated_at', sa.DateTime(timezone=True), nullable=False),
        sa.Column('completed_at', sa.DateTime(timezone=True), nullable=True)
    )
    op.create_index('idx_media_jobs_project', 'media_processing_jobs', ['project_id'])
    op.create_index('idx_media_jobs_status', 'media_processing_jobs', ['status'])
    op.create_index('idx_media_jobs_asset', 'media_processing_jobs', ['asset_id'])

def downgrade() -> None:
    op.drop_index('idx_media_jobs_asset', table_name='media_processing_jobs')
    op.drop_index('idx_media_jobs_status', table_name='media_processing_jobs')
    op.drop_index('idx_media_jobs_project', table_name='media_processing_jobs')
    op.drop_table('media_processing_jobs')
