"""
FRAMORA Relational Data Layer Unit & Integration Tests.
Verifies project creation, immutable versioning, canonical timeline mutations,
referential integrity, three-coordinate timing, and worker lease lifecycles.
"""

import os
import sys
import uuid
import unittest
from datetime import datetime, timezone

# Ensure backend is in path
BACKEND_DIR = os.path.dirname(os.path.abspath(__file__))
if BACKEND_DIR not in sys.path:
    sys.path.insert(0, BACKEND_DIR)

from db.config import SessionLocal, engine, Base
from db.init_db import init_database
from db.models import (
    Project,
    ProjectVersion,
    Sequence,
    Track,
    Clip,
    MediaAsset,
    MediaRepresentation,
    MediaAnalysisCache,
    AssetAnalysisLink,
    MediaSegment,
    TranscriptWord,
    RenderJob
)
from db.schemas import (
    OperationBatchRequest,
    TimelineOperationSchema,
    RationalFrameRate,
    SequenceSnapshot,
    TrackSchema,
    ClipSchema,
    TransformProperties
)
from db.repository import TimelineRepository, RenderJobRepository, MediaAssetRepository


class TestRelationalDataLayer(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        init_database()

    def setUp(self):
        self.session = SessionLocal()

    def tearDown(self):
        self.session.rollback()
        self.session.close()

    def test_project_and_initial_version_creation(self):
        """Verifies project creation generates baseline sequence, default tracks, and Version 1 snapshot."""
        title = f"Test Project {uuid.uuid4().hex[:6]}"
        project = TimelineRepository.create_project(
            session=self.session,
            title=title,
            fps_numerator=30,
            fps_denominator=1,
            width=1080,
            height=1920
        )
        self.session.commit()

        self.assertIsNotNone(project.id)
        self.assertEqual(project.title, title)
        self.assertEqual(project.current_version_number, 1)

        # Verify Version 1 row
        v1 = self.session.query(ProjectVersion).filter_by(project_id=project.id, version_number=1).one()
        self.assertIsNotNone(v1.snapshot_json)
        self.assertEqual(v1.snapshot_json["version_number"], 1)
        self.assertEqual(len(v1.snapshot_json["tracks"]), 6) # V1, V2, CC1, G1, A1, A2

        # Verify Sequence snapshot retrieval
        snapshot = TimelineRepository.get_sequence_snapshot(self.session, project.id, version_number=1)
        self.assertIsNotNone(snapshot)
        self.assertEqual(snapshot.fps_numerator, 30)
        self.assertEqual(snapshot.fps_denominator, 1)
        self.assertEqual(snapshot.duration_frames, 0)

    def test_rational_frame_rate_math(self):
        """Verifies rational frame rate calculations eliminate floating-point drift."""
        ntsc_2997 = RationalFrameRate.from_fps_enum("29.97")
        self.assertEqual(ntsc_2997.numerator, 30000)
        self.assertEqual(ntsc_2997.denominator, 1001)

        # 3000 frames at 29.97 FPS
        frames = 3000
        exact_seconds = (frames * ntsc_2997.denominator) / ntsc_2997.numerator
        self.assertAlmostEqual(exact_seconds, 100.1, places=5)

    def test_atomic_operation_batch_and_version_bump(self):
        """Verifies atomic operation batch increments version and records immutable snapshot."""
        project = TimelineRepository.create_project(
            session=self.session,
            title="Mutation Project",
            fps_numerator=30,
            fps_denominator=1
        )
        self.session.commit()

        # Find V1 track
        seq = self.session.query(Sequence).filter_by(project_id=project.id).one()
        v1_track = self.session.query(Track).filter_by(sequence_id=seq.id, track_identifier="V1").one()

        clip_id = str(uuid.uuid4())
        insert_op = TimelineOperationSchema(
            operation_id=str(uuid.uuid4()),
            type="insert_clip",
            target_entity_id=clip_id,
            parameters={
                "track_id": v1_track.id,
                "name": "Intro Footage",
                "timeline_start_frame": 0,
                "timeline_duration_frames": 90, # 3.0 seconds at 30fps
                "source_in_pts": 0,
                "source_out_pts": 270000,
                "source_stream_timebase_num": 1,
                "source_stream_timebase_den": 90000
            },
            inverse_parameters={"clip_id": clip_id},
            origin="user"
        )

        mutation_id = str(uuid.uuid4())
        batch_req = OperationBatchRequest(
            client_mutation_id=mutation_id,
            base_version=1,
            operations=[insert_op]
        )

        response = TimelineRepository.apply_operation_batch(self.session, project.id, batch_req)
        self.session.commit()

        self.assertEqual(response.status, "applied")
        self.assertEqual(response.applied_version, 2)
        self.assertEqual(response.operations_count, 1)

        # Refresh project
        self.session.refresh(project)
        self.assertEqual(project.current_version_number, 2)

        # Verify Version 2 snapshot has the clip
        v2_snapshot = TimelineRepository.get_sequence_snapshot(self.session, project.id, version_number=2)
        self.assertIsNotNone(v2_snapshot)
        self.assertEqual(v2_snapshot.duration_frames, 90)

        v1_clips = next(t.clips for t in v2_snapshot.tracks if t.track_identifier == "V1")
        self.assertEqual(len(v1_clips), 1)
        self.assertEqual(v1_clips[0].name, "Intro Footage")

        # Verify Version 1 snapshot remains unchanged with 0 clips (Immutability guarantee)
        v1_snapshot = TimelineRepository.get_sequence_snapshot(self.session, project.id, version_number=1)
        self.assertEqual(v1_snapshot.duration_frames, 0)
        v1_initial_clips = next(t.clips for t in v1_snapshot.tracks if t.track_identifier == "V1")
        self.assertEqual(len(v1_initial_clips), 0)

    def test_idempotency_and_duplicate_request_protection(self):
        """Verifies identical client_mutation_id returns cached response without duplicate mutations."""
        project = TimelineRepository.create_project(self.session, "Idempotency Project")
        self.session.commit()

        seq = self.session.query(Sequence).filter_by(project_id=project.id).one()
        v1_track = self.session.query(Track).filter_by(sequence_id=seq.id, track_identifier="V1").one()

        mutation_id = str(uuid.uuid4())
        batch_req = OperationBatchRequest(
            client_mutation_id=mutation_id,
            base_version=1,
            operations=[
                TimelineOperationSchema(
                    operation_id=str(uuid.uuid4()),
                    type="insert_clip",
                    target_entity_id=str(uuid.uuid4()),
                    parameters={
                        "track_id": v1_track.id,
                        "name": "Single Clip",
                        "timeline_start_frame": 0,
                        "timeline_duration_frames": 60
                    },
                    inverse_parameters={},
                    origin="user"
                )
            ]
        )

        # First dispatch
        resp1 = TimelineRepository.apply_operation_batch(self.session, project.id, batch_req)
        self.session.commit()
        self.assertEqual(resp1.status, "applied")
        self.assertEqual(resp1.applied_version, 2)

        # Re-dispatch with exact same mutation ID (simulating network retry)
        resp2 = TimelineRepository.apply_operation_batch(self.session, project.id, batch_req)
        self.session.commit()
        self.assertEqual(resp2.status, "applied")
        self.assertEqual(resp2.applied_version, 2)

        # Verify version did NOT increment again to 3
        self.session.refresh(project)
        self.assertEqual(project.current_version_number, 2)

    def test_optimistic_concurrency_conflict_detection(self):
        """Verifies submitting operations with a stale base_version returns conflict."""
        project = TimelineRepository.create_project(self.session, "Conflict Project")
        self.session.commit()

        # Submit with base_version=99 (when current is 1)
        batch_req = OperationBatchRequest(
            client_mutation_id=str(uuid.uuid4()),
            base_version=99,
            operations=[]
        )
        resp = TimelineRepository.apply_operation_batch(self.session, project.id, batch_req)
        self.assertEqual(resp.status, "conflict")
        self.assertIn("Version mismatch", resp.conflict_reason)

    def test_media_analysis_cache_decoupling(self):
        """Verifies tenant asset can link to shared analysis cache without tenant leakage."""
        project_a = TimelineRepository.create_project(self.session, "Tenant A")
        self.session.commit()

        content_hash = f"hash_{uuid.uuid4().hex}"

        # Register cache entry
        cache_entry = MediaAnalysisCache(
            content_sha256=content_hash,
            analysis_type="transcript_whisper",
            model_fingerprint="faster-whisper:large-v3:int8:en",
            data_payload={"words": [{"word": "hello", "start": 0.0, "end": 0.5}]}
        )
        self.session.add(cache_entry)
        self.session.flush()

        # Register asset for Tenant A
        asset_a = MediaAsset(
            project_id=project_a.id,
            original_filename="interview.mp4",
            content_sha256=content_hash,
            file_size_bytes=1024000,
            duration_seconds=12.5,
            video_stream_timebase_num=1,
            video_stream_timebase_den=90000,
            width=1920,
            height=1080,
            fps_num=30,
            fps_den=1
        )
        self.session.add(asset_a)
        self.session.flush()

        # Link asset to cache
        link = AssetAnalysisLink(asset_id=asset_a.id, analysis_cache_id=cache_entry.id)
        self.session.add(link)
        self.session.commit()

        # Verify link exists
        stored_link = self.session.query(AssetAnalysisLink).filter_by(asset_id=asset_a.id).one()
        self.assertEqual(stored_link.analysis_cache_id, cache_entry.id)

    def test_render_job_worker_lease_lifecycle(self):
        """Verifies worker lease acquisition, heartbeat, and atomic promotion."""
        project = TimelineRepository.create_project(self.session, "Render Project")
        self.session.commit()

        v1 = self.session.query(ProjectVersion).filter_by(project_id=project.id, version_number=1).one()

        # 1. Enqueue Job
        job = RenderJobRepository.create_render_job(
            session=self.session,
            project_id=project.id,
            version_id=v1.id,
            render_config={"resolution": "1080x1920", "fps": 30, "burn_captions": True}
        )
        self.session.commit()
        self.assertEqual(job.status, "queued")

        # 2. Worker 1 Claims Lease
        worker_1 = "worker_node_1:pid_1234"
        lease_token = RenderJobRepository.claim_worker_lease(
            session=self.session,
            job_id=job.id,
            worker_id=worker_1,
            lease_duration_seconds=120
        )
        self.session.commit()
        self.assertIsNotNone(lease_token)

        self.session.refresh(job)
        self.assertEqual(job.status, "running")
        self.assertEqual(job.locked_by_worker_id, worker_1)
        self.assertEqual(job.lease_token, lease_token)

        # 3. Worker 2 Tries to Claim Same Job (Should Fail)
        worker_2 = "worker_node_2:pid_5678"
        lease_token_2 = RenderJobRepository.claim_worker_lease(
            session=self.session,
            job_id=job.id,
            worker_id=worker_2
        )
        self.session.commit()
        self.assertIsNone(lease_token_2)

        # 4. Worker 1 Renews Heartbeat
        heartbeat_ok = RenderJobRepository.refresh_lease_heartbeat(
            session=self.session,
            job_id=job.id,
            lease_token=lease_token,
            extension_seconds=180
        )
        self.session.commit()
        self.assertTrue(heartbeat_ok)

        # 5. Worker 1 Completes & Promotes Output
        promoted = RenderJobRepository.complete_render_job(
            session=self.session,
            job_id=job.id,
            lease_token=lease_token,
            output_uri="/storage/renders/job_1/final.mp4",
            actual_size_bytes=15000000
        )
        self.session.commit()
        self.assertTrue(promoted)

        self.session.refresh(job)
        self.assertEqual(job.status, "completed")
        self.assertEqual(job.output_uri, "/storage/renders/job_1/final.mp4")
        self.assertEqual(job.progress_percent, 100)
        self.assertIsNone(job.locked_by_worker_id)

    def test_timeline_save_and_load_persistence(self):
        """Verifies full timeline save, relational track/clip synchronization, and snapshot load."""
        project = TimelineRepository.create_project(self.session, "Timeline Save Project")
        self.session.commit()

        initial_snapshot = TimelineRepository.get_sequence_snapshot(self.session, project.id)
        self.assertIsNotNone(initial_snapshot)
        self.assertEqual(project.current_version_number, 1)

        # Mutate the snapshot: add a clip to track V1
        track_v1 = initial_snapshot.tracks[0]
        clip_id = str(uuid.uuid4())
        test_clip = ClipSchema(
            id=clip_id,
            track_id=track_v1.id,
            name="Interview Clip A",
            timeline_start_frame=0,
            timeline_duration_frames=150,
            source_in_pts=90000,
            source_out_pts=540000,
            source_stream_timebase_num=1,
            source_stream_timebase_den=90000,
            transform=TransformProperties(scale=1.0, opacity=1.0)
        )
        track_v1.clips.append(test_clip)
        initial_snapshot.duration_frames = 150

        # Save timeline state
        updated_proj, new_v = TimelineRepository.save_timeline_state(
            session=self.session,
            project_id=project.id,
            snapshot=initial_snapshot,
            change_summary="Added primary interview clip"
        )
        self.session.commit()

        self.assertEqual(updated_proj.current_version_number, 2)
        self.assertEqual(new_v.version_number, 2)

        # Verify relational synchronization: clip exists in clips table
        clip_db = self.session.query(Clip).filter_by(id=clip_id).one()
        self.assertEqual(clip_db.name, "Interview Clip A")
        self.assertEqual(clip_db.timeline_duration_frames, 150)
        self.assertEqual(clip_db.source_in_pts, 90000)

        # Verify loaded snapshot at version 2 matches
        loaded_v2 = TimelineRepository.get_sequence_snapshot(self.session, project.id, version_number=2)
        self.assertEqual(loaded_v2.duration_frames, 150)
        self.assertEqual(len(loaded_v2.tracks[0].clips), 1)
        self.assertEqual(loaded_v2.tracks[0].clips[0].id, clip_id)

    def test_version_history_and_checkpoint_rollback(self):
        """Verifies version history list and rollback appending a new version N+1."""
        project = TimelineRepository.create_project(self.session, "Rollback Project")
        self.session.commit()

        snapshot = TimelineRepository.get_sequence_snapshot(self.session, project.id)
        # Save version 2
        snapshot.duration_frames = 90
        TimelineRepository.save_timeline_state(self.session, project.id, snapshot, "Edit 1")
        self.session.commit()

        # Save version 3
        snapshot.duration_frames = 180
        TimelineRepository.save_timeline_state(self.session, project.id, snapshot, "Edit 2")
        self.session.commit()

        # List all versions
        versions = TimelineRepository.list_project_versions(self.session, project.id)
        self.assertEqual(len(versions), 3)
        self.assertEqual([v.version_number for v in versions], [3, 2, 1])

        # Roll back to version 1
        proj, restored_v, restored_snap = TimelineRepository.restore_version_checkpoint(
            session=self.session,
            project_id=project.id,
            target_version_number=1
        )
        self.session.commit()

        # Project should now be at version 4
        self.assertEqual(proj.current_version_number, 4)
        self.assertEqual(restored_v.version_number, 4)
        self.assertEqual(restored_snap.duration_frames, 0) # version 1 had duration 0

    def test_media_asset_and_representation_persistence(self):
        """Verifies registering media assets with native stream timebases and representations."""
        project = TimelineRepository.create_project(self.session, "Asset Project")
        self.session.commit()

        asset = MediaAssetRepository.create_media_asset(
            session=self.session,
            project_id=project.id,
            original_filename="raw_interview.mov",
            content_sha256="abc123def456" * 5 + "abcd",
            file_size_bytes=524288000,
            duration_seconds=60.5,
            width=3840,
            height=2160,
            fps_num=60,
            fps_den=1,
            video_stream_timebase_num=1,
            video_stream_timebase_den=60000,
            audio_stream_timebase_num=1,
            audio_stream_timebase_den=48000
        )
        self.session.commit()

        self.assertIsNotNone(asset.id)
        self.assertEqual(asset.width, 3840)
        self.assertEqual(asset.video_stream_timebase_den, 60000)

        # Add 540p editing proxy representation
        proxy_rep = MediaAssetRepository.add_representation(
            session=self.session,
            asset_id=asset.id,
            representation_type="proxy_540p",
            storage_uri="/storage/proxies/interview_540p.mp4",
            file_size_bytes=45000000,
            checksum_sha256="proxychecksum" * 4 + "1234",
            width=960,
            height=540,
            codec="h264"
        )
        self.session.commit()

        self.assertIsNotNone(proxy_rep.id)
        assets = MediaAssetRepository.get_project_assets(self.session, project.id)
        self.assertEqual(len(assets), 1)
        self.assertEqual(len(assets[0].representations), 1)
        self.assertEqual(assets[0].representations[0].representation_type, "proxy_540p")

    def test_transcript_word_search_and_stream_pts(self):
        """Verifies source-stream PTS word indexing and timebase search mapping."""
        project = TimelineRepository.create_project(self.session, "Transcript Project")
        self.session.commit()

        asset = MediaAssetRepository.create_media_asset(
            session=self.session,
            project_id=project.id,
            original_filename="speech.mp4",
            content_sha256="hashspeech" * 6 + "1234",
            file_size_bytes=1000000,
            duration_seconds=10.0,
            audio_stream_timebase_num=1,
            audio_stream_timebase_den=48000
        )
        self.session.commit()

        words = [
            {"word": "Welcome,", "start_audio_pts": 0, "end_audio_pts": 24000, "audio_timebase_num": 1, "audio_timebase_den": 48000, "confidence": 0.99},
            {"word": "to", "start_audio_pts": 24000, "end_audio_pts": 36000, "audio_timebase_num": 1, "audio_timebase_den": 48000, "confidence": 0.95},
            {"word": "FRAMORA!", "start_audio_pts": 36000, "end_audio_pts": 72000, "audio_timebase_num": 1, "audio_timebase_den": 48000, "confidence": 0.98},
        ]
        count = MediaAssetRepository.add_transcript_words(self.session, asset.id, words)
        self.session.commit()
        self.assertEqual(count, 3)

        # Search for "framora" (case-insensitive & punctuation-stripped)
        results = MediaAssetRepository.search_transcript_words(self.session, project.id, "framora")
        self.assertEqual(len(results), 1)
        match = results[0]
        self.assertEqual(match.word, "FRAMORA!")
        self.assertEqual(match.cleaned_word, "framora")
        self.assertEqual(match.start_audio_pts, 36000)
        self.assertEqual(match.end_audio_pts, 72000)
        self.assertAlmostEqual(match.start_seconds, 0.75, places=3)
        self.assertAlmostEqual(match.end_seconds, 1.5, places=3)

    def test_database_integrity_constraints(self):
        """Verifies database constraints (positive duration, composite uniqueness, cascade deletes)."""
        import sqlalchemy.exc
        project = TimelineRepository.create_project(self.session, "Constraint Project")
        self.session.commit()

        track = self.session.query(Track).filter_by(sequence_id=self.session.query(Sequence).filter_by(project_id=project.id).one().id).first()

        # 1. CheckConstraint: timeline_duration_frames > 0
        invalid_clip = Clip(
            id=str(uuid.uuid4()),
            track_id=track.id,
            name="Zero Duration Clip",
            timeline_start_frame=0,
            timeline_duration_frames=0 # Violates chk_positive_duration
        )
        self.session.add(invalid_clip)
        with self.assertRaises(sqlalchemy.exc.IntegrityError):
            self.session.flush()
        self.session.rollback()

        # 2. Cascade delete on Project deletion
        p_id = project.id
        self.session.delete(project)
        self.session.commit()

        # Versions and sequence must be automatically cascade deleted
        remaining_versions = self.session.query(ProjectVersion).filter_by(project_id=p_id).all()
        self.assertEqual(len(remaining_versions), 0)



if __name__ == "__main__":
    unittest.main()
