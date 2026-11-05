"""Initial canonical schema for FRAMORA.

Revision ID: 0001_initial_schema
Revises: 
Create Date: 2026-11-05 13:40:00.000000

"""
from typing import Sequence, Union
from alembic import op
import sqlalchemy as sa

revision: str = '0001_initial_schema'
down_revision: Union[str, None] = None
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None

def upgrade() -> None:
    # 1. Projects
    op.create_table(
        'projects',
        sa.Column('id', sa.String(length=36), primary_key=True),
        sa.Column('title', sa.String(length=255), nullable=False),
        sa.Column('current_version_number', sa.Integer(), nullable=False, server_default='1'),
        sa.Column('created_at', sa.DateTime(timezone=True), nullable=False),
        sa.Column('updated_at', sa.DateTime(timezone=True), nullable=False),
        sa.Column('deleted_at', sa.DateTime(timezone=True), nullable=True)
    )

    # 2. Project Versions
    op.create_table(
        'project_versions',
        sa.Column('id', sa.String(length=36), primary_key=True),
        sa.Column('project_id', sa.String(length=36), sa.ForeignKey('projects.id', ondelete='CASCADE'), nullable=False),
        sa.Column('version_number', sa.Integer(), nullable=False),
        sa.Column('parent_version_id', sa.String(length=36), nullable=True),
        sa.Column('created_by', sa.String(length=50), nullable=False, server_default='user'),
        sa.Column('change_summary', sa.Text(), nullable=False),
        sa.Column('snapshot_json', sa.JSON(), nullable=False),
        sa.Column('created_at', sa.DateTime(timezone=True), nullable=False),
        sa.UniqueConstraint('project_id', 'version_number', name='uq_project_version_number'),
        sa.UniqueConstraint('project_id', 'id', name='uq_project_version_composite')
    )

    # 3. Sequences
    op.create_table(
        'sequences',
        sa.Column('id', sa.String(length=36), primary_key=True),
        sa.Column('project_id', sa.String(length=36), sa.ForeignKey('projects.id', ondelete='CASCADE'), nullable=False),
        sa.Column('version_id', sa.String(length=36), sa.ForeignKey('project_versions.id', ondelete='CASCADE'), nullable=False, unique=True),
        sa.Column('name', sa.String(length=255), nullable=False, server_default='Master Sequence'),
        sa.Column('fps_numerator', sa.Integer(), nullable=False, server_default='30'),
        sa.Column('fps_denominator', sa.Integer(), nullable=False, server_default='1'),
        sa.Column('width', sa.Integer(), nullable=False, server_default='1080'),
        sa.Column('height', sa.Integer(), nullable=False, server_default='1920'),
        sa.Column('sample_rate', sa.Integer(), nullable=False, server_default='48000'),
        sa.Column('duration_frames', sa.BigInteger(), nullable=False, server_default='0'),
        sa.Column('created_at', sa.DateTime(timezone=True), nullable=False),
        sa.UniqueConstraint('project_id', 'version_id', 'id', name='uq_sequence_composite')
    )

    # 4. Tracks
    op.create_table(
        'tracks',
        sa.Column('id', sa.String(length=36), primary_key=True),
        sa.Column('sequence_id', sa.String(length=36), sa.ForeignKey('sequences.id', ondelete='CASCADE'), nullable=False),
        sa.Column('track_identifier', sa.String(length=16), nullable=False),
        sa.Column('track_type', sa.String(length=32), nullable=False),
        sa.Column('z_index', sa.Integer(), nullable=False, server_default='0'),
        sa.Column('is_muted', sa.Boolean(), nullable=False, server_default='0'),
        sa.Column('is_locked', sa.Boolean(), nullable=False, server_default='0'),
        sa.Column('volume_db', sa.Float(), nullable=False, server_default='0.0'),
        sa.Column('pan', sa.Float(), nullable=False, server_default='0.0'),
        sa.Column('created_at', sa.DateTime(timezone=True), nullable=False),
        sa.UniqueConstraint('sequence_id', 'track_identifier', name='uq_sequence_track'),
        sa.UniqueConstraint('id', 'sequence_id', name='uq_track_composite')
    )

    # 5. Media Analysis Cache
    op.create_table(
        'media_analysis_cache',
        sa.Column('id', sa.String(length=36), primary_key=True),
        sa.Column('content_sha256', sa.String(length=64), nullable=False),
        sa.Column('analysis_type', sa.String(length=64), nullable=False),
        sa.Column('model_fingerprint', sa.String(length=128), nullable=False),
        sa.Column('data_payload', sa.JSON(), nullable=False),
        sa.Column('created_at', sa.DateTime(timezone=True), nullable=False),
        sa.Column('last_accessed_at', sa.DateTime(timezone=True), nullable=False),
        sa.UniqueConstraint('content_sha256', 'analysis_type', 'model_fingerprint', name='uq_media_analysis')
    )

    # 6. Media Assets
    op.create_table(
        'media_assets',
        sa.Column('id', sa.String(length=36), primary_key=True),
        sa.Column('project_id', sa.String(length=36), sa.ForeignKey('projects.id', ondelete='CASCADE'), nullable=False),
        sa.Column('original_filename', sa.String(length=512), nullable=False),
        sa.Column('content_sha256', sa.String(length=64), nullable=False),
        sa.Column('file_size_bytes', sa.BigInteger(), nullable=False),
        sa.Column('duration_seconds', sa.Float(), nullable=False),
        sa.Column('video_stream_timebase_num', sa.Integer(), nullable=False, server_default='1'),
        sa.Column('video_stream_timebase_den', sa.Integer(), nullable=False, server_default='90000'),
        sa.Column('audio_stream_timebase_num', sa.Integer(), nullable=True),
        sa.Column('audio_stream_timebase_den', sa.Integer(), nullable=True),
        sa.Column('audio_sample_rate', sa.Integer(), nullable=True),
        sa.Column('audio_channels', sa.SmallInteger(), nullable=True),
        sa.Column('width', sa.Integer(), nullable=False, server_default='1920'),
        sa.Column('height', sa.Integer(), nullable=False, server_default='1080'),
        sa.Column('fps_num', sa.Integer(), nullable=False, server_default='30'),
        sa.Column('fps_den', sa.Integer(), nullable=False, server_default='1'),
        sa.Column('has_alpha', sa.Boolean(), nullable=False, server_default='0'),
        sa.Column('indexing_status', sa.String(length=32), nullable=False, server_default='pending'),
        sa.Column('created_at', sa.DateTime(timezone=True), nullable=False),
        sa.Column('deleted_at', sa.DateTime(timezone=True), nullable=True)
    )

    # 7. Asset Analysis Links
    op.create_table(
        'asset_analysis_links',
        sa.Column('asset_id', sa.String(length=36), sa.ForeignKey('media_assets.id', ondelete='CASCADE'), primary_key=True),
        sa.Column('analysis_cache_id', sa.String(length=36), sa.ForeignKey('media_analysis_cache.id', ondelete='RESTRICT'), primary_key=True),
        sa.Column('linked_at', sa.DateTime(timezone=True), nullable=False)
    )

    # 8. Media Representations
    op.create_table(
        'media_representations',
        sa.Column('id', sa.String(length=36), primary_key=True),
        sa.Column('asset_id', sa.String(length=36), sa.ForeignKey('media_assets.id', ondelete='CASCADE'), nullable=False),
        sa.Column('representation_type', sa.String(length=32), nullable=False),
        sa.Column('storage_uri', sa.Text(), nullable=False),
        sa.Column('file_size_bytes', sa.BigInteger(), nullable=False),
        sa.Column('checksum_sha256', sa.String(length=64), nullable=False),
        sa.Column('width', sa.Integer(), nullable=True),
        sa.Column('height', sa.Integer(), nullable=True),
        sa.Column('codec', sa.String(length=32), nullable=False, server_default='h264'),
        sa.Column('is_ready', sa.Boolean(), nullable=False, server_default='0'),
        sa.Column('created_at', sa.DateTime(timezone=True), nullable=False),
        sa.UniqueConstraint('asset_id', 'representation_type', name='uq_asset_representation')
    )

    # 9. Clips
    op.create_table(
        'clips',
        sa.Column('id', sa.String(length=36), primary_key=True),
        sa.Column('track_id', sa.String(length=36), sa.ForeignKey('tracks.id', ondelete='CASCADE'), nullable=False),
        sa.Column('asset_id', sa.String(length=36), sa.ForeignKey('media_assets.id', ondelete='RESTRICT'), nullable=True),
        sa.Column('name', sa.String(length=255), nullable=False),
        sa.Column('timeline_start_frame', sa.BigInteger(), nullable=False),
        sa.Column('timeline_duration_frames', sa.BigInteger(), nullable=False),
        sa.Column('source_in_pts', sa.BigInteger(), nullable=False, server_default='0'),
        sa.Column('source_out_pts', sa.BigInteger(), nullable=False, server_default='0'),
        sa.Column('source_stream_timebase_num', sa.Integer(), nullable=False, server_default='1'),
        sa.Column('source_stream_timebase_den', sa.Integer(), nullable=False, server_default='90000'),
        sa.Column('speed_rational_num', sa.Integer(), nullable=False, server_default='1'),
        sa.Column('speed_rational_den', sa.Integer(), nullable=False, server_default='1'),
        sa.Column('transform_pan_x', sa.Float(), nullable=False, server_default='0.0'),
        sa.Column('transform_pan_y', sa.Float(), nullable=False, server_default='0.0'),
        sa.Column('transform_scale', sa.Float(), nullable=False, server_default='1.0'),
        sa.Column('transform_rotation_deg', sa.Float(), nullable=False, server_default='0.0'),
        sa.Column('opacity', sa.Float(), nullable=False, server_default='1.0'),
        sa.Column('blend_mode', sa.String(length=32), nullable=False, server_default='source-over'),
        sa.Column('volume_db', sa.Float(), nullable=False, server_default='0.0'),
        sa.Column('fade_in_frames', sa.Integer(), nullable=False, server_default='0'),
        sa.Column('fade_out_frames', sa.Integer(), nullable=False, server_default='0'),
        sa.Column('style_payload', sa.JSON(), nullable=True),
        sa.Column('created_at', sa.DateTime(timezone=True), nullable=False),
        sa.CheckConstraint('timeline_duration_frames > 0', name='chk_positive_duration'),
        sa.UniqueConstraint('track_id', 'id', name='uq_clip_track_composite')
    )

    # 10. Transitions
    op.create_table(
        'transitions',
        sa.Column('id', sa.String(length=36), primary_key=True),
        sa.Column('track_id', sa.String(length=36), sa.ForeignKey('tracks.id', ondelete='CASCADE'), nullable=False),
        sa.Column('outgoing_clip_id', sa.String(length=36), nullable=False),
        sa.Column('incoming_clip_id', sa.String(length=36), nullable=False),
        sa.Column('transition_type', sa.String(length=64), nullable=False, server_default='crossfade'),
        sa.Column('duration_frames', sa.Integer(), nullable=False),
        sa.Column('alignment', sa.String(length=32), nullable=False, server_default='centered'),
        sa.Column('created_at', sa.DateTime(timezone=True), nullable=False),
        sa.UniqueConstraint('outgoing_clip_id', 'incoming_clip_id', name='uq_adjacent_transition')
    )

    # 11. Media Segments
    op.create_table(
        'media_segments',
        sa.Column('id', sa.String(length=36), primary_key=True),
        sa.Column('asset_id', sa.String(length=36), sa.ForeignKey('media_assets.id', ondelete='CASCADE'), nullable=False),
        sa.Column('segment_type', sa.String(length=32), nullable=False),
        sa.Column('start_pts', sa.BigInteger(), nullable=False),
        sa.Column('end_pts', sa.BigInteger(), nullable=False),
        sa.Column('timebase_num', sa.Integer(), nullable=False),
        sa.Column('timebase_den', sa.Integer(), nullable=False),
        sa.Column('speaker_id', sa.String(length=64), nullable=False, server_default='SPEAKER_00'),
        sa.Column('transcript_text', sa.Text(), nullable=True),
        sa.Column('created_at', sa.DateTime(timezone=True), nullable=False)
    )

    # 12. Separate Embeddings Tables
    op.create_table(
        'visual_scene_embeddings',
        sa.Column('id', sa.String(length=36), primary_key=True),
        sa.Column('segment_id', sa.String(length=36), sa.ForeignKey('media_segments.id', ondelete='CASCADE'), nullable=False),
        sa.Column('keyframe_pts', sa.BigInteger(), nullable=False),
        sa.Column('embedding', sa.JSON(), nullable=False),
        sa.Column('created_at', sa.DateTime(timezone=True), nullable=False)
    )

    op.create_table(
        'transcript_text_embeddings',
        sa.Column('id', sa.String(length=36), primary_key=True),
        sa.Column('segment_id', sa.String(length=36), sa.ForeignKey('media_segments.id', ondelete='CASCADE'), nullable=False),
        sa.Column('embedding', sa.JSON(), nullable=False),
        sa.Column('created_at', sa.DateTime(timezone=True), nullable=False)
    )

    # 13. Transcript Words
    op.create_table(
        'transcript_words',
        sa.Column('id', sa.String(length=36), primary_key=True),
        sa.Column('asset_id', sa.String(length=36), sa.ForeignKey('media_assets.id', ondelete='CASCADE'), nullable=False),
        sa.Column('segment_id', sa.String(length=36), sa.ForeignKey('media_segments.id', ondelete='CASCADE'), nullable=True),
        sa.Column('word', sa.String(length=128), nullable=False),
        sa.Column('cleaned_word', sa.String(length=128), nullable=False),
        sa.Column('start_audio_pts', sa.BigInteger(), nullable=False),
        sa.Column('end_audio_pts', sa.BigInteger(), nullable=False),
        sa.Column('audio_timebase_num', sa.Integer(), nullable=False, server_default='1'),
        sa.Column('audio_timebase_den', sa.Integer(), nullable=False, server_default='48000'),
        sa.Column('confidence', sa.Float(), nullable=False, server_default='1.0'),
        sa.Column('speaker_id', sa.String(length=64), nullable=False, server_default='SPEAKER_00')
    )

    # 14. Operations & Mutation Log
    op.create_table(
        'timeline_operations',
        sa.Column('id', sa.String(length=36), primary_key=True),
        sa.Column('project_id', sa.String(length=36), sa.ForeignKey('projects.id', ondelete='CASCADE'), nullable=False),
        sa.Column('version_id', sa.String(length=36), sa.ForeignKey('project_versions.id', ondelete='CASCADE'), nullable=False),
        sa.Column('sequence_id', sa.String(length=36), sa.ForeignKey('sequences.id', ondelete='CASCADE'), nullable=False),
        sa.Column('batch_id', sa.String(length=36), nullable=False),
        sa.Column('operation_type', sa.String(length=64), nullable=False),
        sa.Column('target_entity_id', sa.String(length=36), nullable=False),
        sa.Column('parameters', sa.JSON(), nullable=False),
        sa.Column('inverse_parameters', sa.JSON(), nullable=False),
        sa.Column('origin', sa.String(length=32), nullable=False, server_default='user'),
        sa.Column('created_at', sa.DateTime(timezone=True), nullable=False)
    )

    op.create_table(
        'timeline_mutation_log',
        sa.Column('client_mutation_id', sa.String(length=36), primary_key=True),
        sa.Column('project_id', sa.String(length=36), sa.ForeignKey('projects.id', ondelete='CASCADE'), nullable=False),
        sa.Column('applied_version_number', sa.Integer(), nullable=False),
        sa.Column('response_payload', sa.JSON(), nullable=False),
        sa.Column('created_at', sa.DateTime(timezone=True), nullable=False)
    )

    # 15. Upload Sessions
    op.create_table(
        'upload_sessions',
        sa.Column('id', sa.String(length=36), primary_key=True),
        sa.Column('project_id', sa.String(length=36), sa.ForeignKey('projects.id', ondelete='CASCADE'), nullable=False),
        sa.Column('filename', sa.String(length=512), nullable=False),
        sa.Column('total_size_bytes', sa.BigInteger(), nullable=False),
        sa.Column('chunk_size_bytes', sa.Integer(), nullable=False, server_default='5242880'),
        sa.Column('total_chunks', sa.Integer(), nullable=False),
        sa.Column('uploaded_chunks_mask', sa.Text(), nullable=False),
        sa.Column('expected_checksum_sha256', sa.String(length=64), nullable=True),
        sa.Column('temp_directory', sa.Text(), nullable=False),
        sa.Column('status', sa.String(length=32), nullable=False, server_default='active'),
        sa.Column('expires_at', sa.DateTime(timezone=True), nullable=False),
        sa.Column('created_at', sa.DateTime(timezone=True), nullable=False)
    )

    # 16. Render Jobs
    op.create_table(
        'render_jobs',
        sa.Column('id', sa.String(length=36), primary_key=True),
        sa.Column('project_id', sa.String(length=36), sa.ForeignKey('projects.id', ondelete='CASCADE'), nullable=False),
        sa.Column('version_id', sa.String(length=36), sa.ForeignKey('project_versions.id', ondelete='RESTRICT'), nullable=False),
        sa.Column('status', sa.String(length=32), nullable=False, server_default='queued'),
        sa.Column('progress_percent', sa.Integer(), nullable=False, server_default='0'),
        sa.Column('current_stage', sa.String(length=64), nullable=False, server_default='queued'),
        sa.Column('timeline_snapshot', sa.JSON(), nullable=False),
        sa.Column('render_config', sa.JSON(), nullable=False),
        sa.Column('output_uri', sa.Text(), nullable=True),
        sa.Column('actual_size_bytes', sa.BigInteger(), nullable=True),
        sa.Column('error_message', sa.Text(), nullable=True),
        sa.Column('error_details', sa.JSON(), nullable=True),
        sa.Column('warnings_json', sa.JSON(), nullable=False),
        sa.Column('locked_by_worker_id', sa.String(length=128), nullable=True),
        sa.Column('lease_token', sa.String(length=36), nullable=True),
        sa.Column('lease_expires_at', sa.DateTime(timezone=True), nullable=True),
        sa.Column('retry_count', sa.Integer(), nullable=False, server_default='0'),
        sa.Column('created_at', sa.DateTime(timezone=True), nullable=False),
        sa.Column('started_at', sa.DateTime(timezone=True), nullable=True),
        sa.Column('completed_at', sa.DateTime(timezone=True), nullable=True)
    )

def downgrade() -> None:
    op.drop_table('render_jobs')
    op.drop_table('upload_sessions')
    op.drop_table('timeline_mutation_log')
    op.drop_table('timeline_operations')
    op.drop_table('transcript_words')
    op.drop_table('transcript_text_embeddings')
    op.drop_table('visual_scene_embeddings')
    op.drop_table('media_segments')
    op.drop_table('transitions')
    op.drop_table('clips')
    op.drop_table('media_representations')
    op.drop_table('asset_analysis_links')
    op.drop_table('media_assets')
    op.drop_table('media_analysis_cache')
    op.drop_table('tracks')
    op.drop_table('sequences')
    op.drop_table('project_versions')
    op.drop_table('projects')
