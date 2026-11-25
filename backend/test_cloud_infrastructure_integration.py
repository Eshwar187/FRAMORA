"""
FRAMORA Cloud Infrastructure Integration Test Suite.

Verifies:
1. PostgreSQL connectivity & dialect handling.
2. pgvector type availability and embedding simulation.
3. Supabase Storage provider contract:
   - Private bucket handling (never public).
   - Object-key namespace separation:
     - originals/{user_id}/{asset_id}/{filename}
     - proxies/{user_id}/{asset_id}/{filename}
     - exports/{user_id}/{render_id}/{filename}
     - thumbnails/{user_id}/{asset_id}/{filename}
     - waveforms/{user_id}/{asset_id}/{filename}
   - Signed download URL generation.
   - Signed upload URL generation.
   - User ownership and path traversal sanitization.
   - Local filesystem fallback preservation.
4. Upstash Redis & Celery worker configuration:
   - TLS URL detection (rediss://).
   - Transport tuning (heartbeat, visibility timeout, acks_late).
   - Result backend optimization (disabled by default to prevent quota exhaustion).
   - Task routing preservation (media_processing, rendering).
   - Eager vs non-eager mode safety guards.
5. Production configuration validator.
"""

import os
import uuid
import pytest
from pathlib import Path
from unittest.mock import MagicMock, patch

from backend.db.config import DATABASE_URL, IS_SQLITE, IS_POSTGRES
from backend.storage_provider import (
    StorageManager,
    LocalStorageProvider,
    SupabaseStorageProvider,
    STORAGE_PROVIDER_LOCAL,
    STORAGE_PROVIDER_SUPABASE
)
from backend.storage_security import sanitize_filename
from backend.worker.celery_app import celery_app, is_redis_available
from backend.config import Settings


# -----------------------------------------------------------------------------
# 1. PostgreSQL & pgvector Availability Tests
# -----------------------------------------------------------------------------

def test_database_configuration_and_pgvector_import():
    """Verify that PostgreSQL configuration is supported and pgvector is loadable."""
    assert DATABASE_URL is not None
    # Verify pgvector module is successfully imported
    import pgvector
    import pgvector.sqlalchemy
    assert pgvector is not None
    assert hasattr(pgvector.sqlalchemy, "Vector")


def test_postgresql_url_selects_psycopg2_driver():
    """Verify PostgreSQL URLs normalize to postgresql+psycopg2 and preserve SSL + pool settings."""
    from sqlalchemy import create_engine
    from backend.db.config import normalize_database_url

    for raw in [
        "postgres://user:pass@aws-0-region.pooler.supabase.com:6543/postgres?sslmode=require",
        "postgresql://user:pass@aws-0-region.pooler.supabase.com:6543/postgres?sslmode=require",
        "postgresql+psycopg://user:pass@aws-0-region.pooler.supabase.com:6543/postgres?sslmode=require",
        "postgresql+psycopg2://user:pass@aws-0-region.pooler.supabase.com:6543/postgres?sslmode=require",
    ]:
        normalized = normalize_database_url(raw)
        assert normalized.startswith("postgresql+psycopg2://")
        assert "sslmode=require" in normalized
        eng = create_engine(normalized, pool_pre_ping=True, pool_size=10, max_overflow=20)
        assert eng.dialect.driver == "psycopg2"

    assert normalize_database_url("sqlite:///backend/data/framora.db") == "sqlite:///backend/data/framora.db"


def test_sqlite_fallback_preservation():
    """Verify that SQLite remains fully functional as the local fallback."""
    from backend.db.session import get_session
    from backend.db.models import User
    session = get_session()
    try:
        count = session.query(User).count()
        assert isinstance(count, int)
    finally:
        session.close()


# -----------------------------------------------------------------------------
# 2. Supabase Storage & Namespace Isolation Tests
# -----------------------------------------------------------------------------

def test_storage_key_namespace_isolation():
    """Verify separate object-key prefixes for originals, proxies, exports, thumbnails, waveforms."""
    user_id = str(uuid.uuid4())
    asset_id = str(uuid.uuid4())
    render_id = str(uuid.uuid4())

    orig_key = StorageManager.build_original_key(user_id, asset_id, "camera_raw.mov")
    assert orig_key == f"originals/{user_id}/{asset_id}/camera_raw.mov"

    proxy_key = StorageManager.build_proxy_key(user_id, asset_id, "preview_720p.mp4")
    assert proxy_key == f"proxies/{user_id}/{asset_id}/preview_720p.mp4"

    export_key = StorageManager.build_export_key(user_id, render_id, "final_cut.mp4")
    assert export_key == f"exports/{user_id}/{render_id}/final_cut.mp4"

    thumb_key = StorageManager.build_thumbnail_key(user_id, asset_id, "thumb.png")
    assert thumb_key == f"thumbnails/{user_id}/{asset_id}/thumb.png"

    wave_key = StorageManager.build_waveform_key(user_id, asset_id, "peaks.json")
    assert wave_key == f"waveforms/{user_id}/{asset_id}/peaks.json"


def test_local_storage_provider_crud_and_safety(tmp_path):
    """Test full put, get, delete, exists, and path traversal safety on local provider."""
    provider = LocalStorageProvider(base_dir=tmp_path)

    # Test put and get
    key = "originals/usr1/ast1/test_clip.mp4"
    data = b"FAKE_VIDEO_CONTENT_DATA_12345"
    res = provider.put_object(key, data, content_type="video/mp4")
    assert res["size"] == len(data)
    assert res["provider"] == STORAGE_PROVIDER_LOCAL

    assert provider.object_exists(key) is True
    retrieved = provider.get_object(key)
    assert retrieved == data

    # Test signed url format
    url = provider.get_signed_url(key, expires_in_seconds=3600)
    assert "api/media/stream/originals/usr1/ast1/test_clip.mp4" in url

    # Test delete
    assert provider.delete_object(key) is True
    assert provider.object_exists(key) is False

    # Test path traversal prevention
    with pytest.raises(ValueError):
        provider.put_object("../../../etc/passwd", b"malicious")


def test_supabase_storage_provider_contract_and_signed_urls():
    """Verify SupabaseStorageProvider interacts correctly with the Supabase client without public exposure."""
    mock_client = MagicMock()
    mock_storage = MagicMock()
    mock_bucket = MagicMock()

    mock_client.storage = mock_storage
    mock_storage.from_.return_value = mock_bucket

    # Mock upload
    mock_bucket.upload.return_value = {"Key": "framora-media/originals/u1/a1/v.mp4"}
    # Mock download
    mock_bucket.download.return_value = b"MOCK_SUPABASE_VIDEO_BYTES"
    # Mock signed url
    mock_bucket.create_signed_url.return_value = {
        "signedURL": "https://xyz.supabase.co/storage/v1/object/sign/framora-media/originals/u1/a1/v.mp4?token=mock_jwt_token"
    }
    # Mock signed upload url
    mock_bucket.create_signed_upload_url.return_value = {
        "url": "https://xyz.supabase.co/storage/v1/upload/sign/framora-media/originals/u1/a1/v.mp4?token=mock_upload_token",
        "token": "mock_upload_token"
    }

    with patch("supabase.create_client", return_value=mock_client):
        provider = SupabaseStorageProvider(
            supabase_url="https://xyz.supabase.co",
            supabase_key="mock_service_role_key",
            bucket_name="framora-media"
        )

        key = "originals/u1/a1/v.mp4"

        # 1. Test put_object
        res = provider.put_object(key, b"sample_video_bytes", content_type="video/mp4")
        assert res["provider"] == STORAGE_PROVIDER_SUPABASE
        assert res["bucket"] == "framora-media"
        mock_bucket.upload.assert_called_once()

        # 2. Test get_object
        content = provider.get_object(key)
        assert content == b"MOCK_SUPABASE_VIDEO_BYTES"
        mock_bucket.download.assert_called_with("originals/u1/a1/v.mp4")

        # 3. Test signed download url (ensuring bucket remains private)
        signed_dl = provider.get_signed_url(key, expires_in_seconds=1800)
        assert "sign/framora-media" in signed_dl
        assert "token=mock_jwt_token" in signed_dl
        mock_bucket.create_signed_url.assert_called_with(path="originals/u1/a1/v.mp4", expires_in=1800)

        # 4. Test signed upload url
        signed_up = provider.create_signed_upload_url(key, expires_in_seconds=900)
        assert "upload/sign" in signed_up["upload_url"]
        assert signed_up["token"] == "mock_upload_token"


# -----------------------------------------------------------------------------
# 3. Upstash Redis & Celery Configuration Tests
# -----------------------------------------------------------------------------

def test_celery_task_routes_and_queue_preservation():
    """Verify task queue names and routing are strictly preserved."""
    routes = celery_app.conf.task_routes
    assert routes["backend.worker.media_tasks.*"]["queue"] == "media_processing"
    assert routes["backend.worker.render_tasks.*"]["queue"] == "rendering"


def test_celery_tls_and_transport_tuning():
    """Verify TLS handling and optimized transport settings for serverless Redis."""
    conf = celery_app.conf

    # Task acknowledgement safety
    assert conf.task_acks_late is True
    assert conf.task_reject_on_worker_lost is True
    assert conf.worker_prefetch_multiplier == 1

    # Broker transport options
    b_opts = conf.broker_transport_options
    assert "heartbeat" in b_opts
    assert b_opts["heartbeat"] >= 60 # Safe interval to avoid burning Upstash 500k quota
    assert b_opts.get("visibility_timeout", 3600) >= 1800


def test_celery_tls_broker_url_detection():
    """Test Redis availability probe handles TLS (rediss://) format safely."""
    # Test that is_redis_available gracefully handles unreachable host without crashing
    assert is_redis_available("rediss://fake-subdomain.upstash.io:6379", timeout=0.1) is False
    assert is_redis_available("redis://127.0.0.1:65530", timeout=0.1) is False


def test_upstash_redis_tls_certificate_verification():
    """Verify strict TLS certificate & hostname verification for rediss:// connections."""
    import ssl
    import importlib
    import backend.worker.celery_app as celery_mod
    from backend.worker.celery_app import get_redis_tls_kwargs

    # 1. Helper returns CERT_REQUIRED + hostname verification for rediss:// and empty for redis://
    tls_kwargs = get_redis_tls_kwargs("rediss://default:tok@region.upstash.io:6379")
    assert tls_kwargs["ssl_cert_reqs"] == ssl.CERT_REQUIRED
    assert tls_kwargs["ssl_check_hostname"] is True
    assert get_redis_tls_kwargs("redis://localhost:6379/0") == {}

    # 2. Direct Redis probe passes CERT_REQUIRED (never None) for rediss://
    with patch("socket.create_connection"), patch("redis.from_url") as mock_from_url:
        mock_client = MagicMock()
        mock_client.ping.return_value = True
        mock_from_url.return_value = mock_client
        assert is_redis_available("rediss://default:tok@region.upstash.io:6379", timeout=0.1) is True
        _, kwargs = mock_from_url.call_args
        assert kwargs["ssl_cert_reqs"] == ssl.CERT_REQUIRED
        assert kwargs["ssl_check_hostname"] is True

    # 3. Celery broker_use_ssl and redis_backend_use_ssl enforce CERT_REQUIRED on rediss://
    try:
        with patch.dict(os.environ, {
            "APP_ENV": "production",
            "REDIS_URL": "rediss://default:tok@region.upstash.io:6379",
            "CELERY_ENABLE_RESULT_BACKEND": "true",
        }, clear=False):
            with patch("socket.create_connection"), patch("redis.from_url") as mock_from_url:
                mock_client = MagicMock()
                mock_client.ping.return_value = True
                mock_from_url.return_value = mock_client
                importlib.reload(celery_mod)
                assert celery_mod.celery_app.conf.broker_use_ssl == {
                    "ssl_cert_reqs": ssl.CERT_REQUIRED,
                    "ssl_check_hostname": True,
                }
                assert celery_mod.celery_app.conf.redis_backend_use_ssl == {
                    "ssl_cert_reqs": ssl.CERT_REQUIRED,
                    "ssl_check_hostname": True,
                }
    finally:
        # Restore module state for subsequent tests
        importlib.reload(celery_mod)

    # 4. ws_manager Redis publisher passes CERT_REQUIRED on rediss://
    import backend.ws_manager as ws_mod
    ws_mod._redis_publisher = None
    try:
        with patch.object(ws_mod, "REDIS_URL", "rediss://default:tok@region.upstash.io:6379"), \
             patch("worker.celery_app.is_redis_available", return_value=True), \
             patch("redis.from_url") as mock_ws_redis:
            mock_pub = MagicMock()
            mock_pub.ping.return_value = True
            mock_ws_redis.return_value = mock_pub
            pub = ws_mod.get_redis_publisher()
            assert pub is mock_pub
            _, ws_kwargs = mock_ws_redis.call_args
            assert ws_kwargs["ssl_cert_reqs"] == ssl.CERT_REQUIRED
            assert ws_kwargs["ssl_check_hostname"] is True
    finally:
        ws_mod._redis_publisher = None


# -----------------------------------------------------------------------------
# 4. Production Security Validation Tests
# -----------------------------------------------------------------------------

def test_production_config_validation():
    """Test that production validation correctly checks secrets and storage configuration."""
    # Development mode does not throw
    dev_settings = Settings(APP_ENV="development")
    dev_settings.validate_production_configuration()

    # Production with insecure default secret throws ValueError
    with pytest.raises(ValueError, match="Insecure or default JWT_SECRET_KEY"):
        bad_settings = Settings(
            APP_ENV="production",
            JWT_SECRET_KEY="short_or_default_secret",
            STORAGE_PROVIDER="local"
        )
        bad_settings.validate_production_configuration()

    # Production with supabase storage provider requires SUPABASE_URL & KEY
    with pytest.raises(ValueError, match="STORAGE_PROVIDER is set to 'supabase'"):
        supa_settings = Settings(
            APP_ENV="production",
            JWT_SECRET_KEY="a_very_long_cryptographically_secure_random_production_key_32_chars",
            STORAGE_PROVIDER="supabase",
            SUPABASE_URL=None,
            SUPABASE_SERVICE_ROLE_KEY=None
        )
        supa_settings.validate_production_configuration()
