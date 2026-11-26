"""
FRAMORA Storage Abstraction Layer.
Supports dual backend providers:
1. Local Filesystem (development / test default)
2. Supabase Storage (private S3/REST bucket for production deployment)

Enforces:
- Private bucket access (never public)
- Object-key namespace separation:
    - originals/{user_id}/{asset_id}/{filename}
    - proxies/{user_id}/{asset_id}/{filename}
    - exports/{user_id}/{render_id}/{filename}
    - thumbnails/{user_id}/{asset_id}/{filename}
    - waveforms/{user_id}/{asset_id}/{filename}
- Time-limited signed URLs for uploads and downloads
- User tenancy & ownership isolation
"""

import os
import io
import shutil
from pathlib import Path
from typing import Optional, Dict, Any, Union, BinaryIO
from datetime import datetime, timezone

from backend.storage_security import sanitize_filename, validate_file_metadata

# Storage Provider types
STORAGE_PROVIDER_LOCAL = "local"
STORAGE_PROVIDER_SUPABASE = "supabase"


class BaseStorageProvider:
    """Abstract interface for FRAMORA media storage."""

    def put_object(
        self,
        key: str,
        data: Union[bytes, BinaryIO, str, Path],
        content_type: str = "application/octet-stream"
    ) -> Dict[str, Any]:
        raise NotImplementedError

    def get_object(self, key: str) -> bytes:
        raise NotImplementedError

    def download_to_file(self, key: str, dest_path: Union[str, Path]) -> Path:
        """Downloads storage object to a local file path without buffering unnecessarily."""
        data = self.get_object(key)
        target = Path(dest_path)
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes(data)
        return target

    def delete_object(self, key: str) -> bool:
        raise NotImplementedError

    def object_exists(self, key: str) -> bool:
        raise NotImplementedError

    def get_signed_url(self, key: str, expires_in_seconds: int = 3600) -> str:
        raise NotImplementedError

    def create_signed_upload_url(self, key: str, expires_in_seconds: int = 1800) -> Dict[str, Any]:
        raise NotImplementedError


class LocalStorageProvider(BaseStorageProvider):
    """Local disk-backed storage provider for local development and tests."""

    def __init__(self, base_dir: Optional[Path] = None):
        self.base_dir = (base_dir or Path(__file__).resolve().parent / "storage").resolve()
        self.base_dir.mkdir(parents=True, exist_ok=True)

    def _resolve_path(self, key: str) -> Path:
        raw_key = str(key).strip().replace("\\", "/")
        if ".." in raw_key:
            raise ValueError(f"Path traversal detected: {key}")
        clean_key = raw_key.lstrip("/")
        parts = [sanitize_filename(p) for p in clean_key.split("/") if p]
        target = self.base_dir.joinpath(*parts).resolve()
        if not str(target).startswith(str(self.base_dir)):
            raise ValueError(f"Path traversal detected: {key}")
        return target

    def put_object(
        self,
        key: str,
        data: Union[bytes, BinaryIO, str, Path],
        content_type: str = "application/octet-stream"
    ) -> Dict[str, Any]:
        path = self._resolve_path(key)
        path.parent.mkdir(parents=True, exist_ok=True)

        if isinstance(data, bytes):
            path.write_bytes(data)
            size = len(data)
        elif isinstance(data, (str, Path)) and os.path.exists(str(data)):
            shutil.copy2(str(data), str(path))
            size = path.stat().st_size
        elif hasattr(data, "read"):
            with open(path, "wb") as f:
                shutil.copyfileobj(data, f)
            size = path.stat().st_size
        else:
            raise ValueError(f"Unsupported data payload type: {type(data)}")

        return {
            "key": key,
            "path": str(path),
            "size": size,
            "provider": STORAGE_PROVIDER_LOCAL,
            "timestamp": datetime.now(timezone.utc).isoformat()
        }

    def get_object(self, key: str) -> bytes:
        path = self._resolve_path(key)
        if not path.exists():
            raise FileNotFoundError(f"Storage object '{key}' not found at {path}")
        return path.read_bytes()

    def download_to_file(self, key: str, dest_path: Union[str, Path]) -> Path:
        path = self._resolve_path(key)
        if not path.exists():
            raise FileNotFoundError(f"Storage object '{key}' not found at {path}")
        target = Path(dest_path)
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(str(path), str(target))
        return target

    def delete_object(self, key: str) -> bool:
        path = self._resolve_path(key)
        if path.exists() and path.is_file():
            path.unlink()
            return True
        return False

    def object_exists(self, key: str) -> bool:
        path = self._resolve_path(key)
        return path.exists() and path.is_file()

    def get_signed_url(self, key: str, expires_in_seconds: int = 3600) -> str:
        # For local development, return local API static path
        clean_key = str(key).replace("\\", "/").lstrip("/")
        return f"/api/media/stream/{clean_key}"

    def create_signed_upload_url(self, key: str, expires_in_seconds: int = 1800) -> Dict[str, Any]:
        clean_key = str(key).replace("\\", "/").lstrip("/")
        return {
            "upload_url": f"/api/media/upload?key={clean_key}",
            "key": key,
            "provider": STORAGE_PROVIDER_LOCAL,
            "expires_in": expires_in_seconds
        }


class SupabaseStorageProvider(BaseStorageProvider):
    """
    Supabase Storage client utilizing supabase-py.
    Operates on a strictly private bucket (`framora-media`).
    """

    def __init__(
        self,
        supabase_url: str,
        supabase_key: str,
        bucket_name: str = "framora-media"
    ):
        if not supabase_url or not supabase_key:
            raise ValueError("SUPABASE_URL and SUPABASE_KEY (or service_role key) are required for Supabase Storage.")

        self.supabase_url = supabase_url.rstrip("/")
        self.supabase_key = supabase_key
        self.bucket_name = bucket_name

        try:
            from supabase import create_client, Client
            self.client: Client = create_client(self.supabase_url, self.supabase_key)
        except Exception as e:
            raise RuntimeError(f"Failed to initialize Supabase client: {e}")

    def _clean_key(self, key: str) -> str:
        clean = str(key).strip().replace("\\", "/").lstrip("/")
        parts = [sanitize_filename(p) for p in clean.split("/") if p]
        return "/".join(parts)

    def put_object(
        self,
        key: str,
        data: Union[bytes, BinaryIO, str, Path],
        content_type: str = "application/octet-stream"
    ) -> Dict[str, Any]:
        clean_key = self._clean_key(key)
        file_options = {"content-type": content_type, "upsert": "true"}

        if isinstance(data, bytes):
            size_bytes = len(data)
            res = self.client.storage.from_(self.bucket_name).upload(
                path=clean_key,
                file=data,
                file_options=file_options,
            )
        elif isinstance(data, (str, Path)) and os.path.exists(str(data)):
            size_bytes = os.path.getsize(str(data))
            with open(str(data), "rb") as fh:
                res = self.client.storage.from_(self.bucket_name).upload(
                    path=clean_key,
                    file=fh,
                    file_options=file_options,
                )
        elif hasattr(data, "read"):
            # Stream file-like handle without buffering entire file when possible
            try:
                cur = data.tell()
                data.seek(0, os.SEEK_END)
                size_bytes = data.tell()
                data.seek(cur)
            except Exception:
                size_bytes = 0
            res = self.client.storage.from_(self.bucket_name).upload(
                path=clean_key,
                file=data,
                file_options=file_options,
            )
        else:
            raise ValueError(f"Unsupported payload type for Supabase put_object: {type(data)}")

        return {
            "key": clean_key,
            "bucket": self.bucket_name,
            "size": size_bytes,
            "provider": STORAGE_PROVIDER_SUPABASE,
            "response": str(res)
        }

    def get_object(self, key: str) -> bytes:
        clean_key = self._clean_key(key)
        data = self.client.storage.from_(self.bucket_name).download(clean_key)
        return data

    def download_to_file(self, key: str, dest_path: Union[str, Path]) -> Path:
        """Streams object from Supabase Storage to local disk via a short-lived signed URL."""
        import httpx

        target = Path(dest_path)
        target.parent.mkdir(parents=True, exist_ok=True)
        signed_url = self.get_signed_url(key, expires_in_seconds=300)
        with httpx.Client(timeout=120.0) as client:
            with client.stream("GET", signed_url) as resp:
                resp.raise_for_status()
                with open(target, "wb") as f:
                    for chunk in resp.iter_bytes(chunk_size=1024 * 1024):
                        if chunk:
                            f.write(chunk)
        return target

    def delete_object(self, key: str) -> bool:
        clean_key = self._clean_key(key)
        try:
            self.client.storage.from_(self.bucket_name).remove([clean_key])
            return True
        except Exception:
            return False

    def object_exists(self, key: str) -> bool:
        clean_key = self._clean_key(key)
        try:
            dir_path = "/".join(clean_key.split("/")[:-1])
            filename = clean_key.split("/")[-1]
            files = self.client.storage.from_(self.bucket_name).list(dir_path)
            return any(f.get("name") == filename for f in files)
        except Exception:
            return False

    def get_signed_url(self, key: str, expires_in_seconds: int = 3600) -> str:
        clean_key = self._clean_key(key)
        res = self.client.storage.from_(self.bucket_name).create_signed_url(
            path=clean_key,
            expires_in=expires_in_seconds
        )
        if isinstance(res, dict) and "signedURL" in res:
            return res["signedURL"]
        if hasattr(res, "signed_url"):
            return res.signed_url
        if isinstance(res, dict) and "signedUrl" in res:
            return res["signedUrl"]
        return str(res)

    def create_signed_upload_url(self, key: str, expires_in_seconds: int = 1800) -> Dict[str, Any]:
        clean_key = self._clean_key(key)
        # Note: create_signed_upload_url requires Supabase Storage v2 API
        try:
            res = self.client.storage.from_(self.bucket_name).create_signed_upload_url(clean_key)
            return {
                "upload_url": res.get("url") if isinstance(res, dict) else str(res),
                "token": res.get("token") if isinstance(res, dict) else None,
                "key": clean_key,
                "bucket": self.bucket_name,
                "provider": STORAGE_PROVIDER_SUPABASE,
                "expires_in": expires_in_seconds
            }
        except Exception:
            # Fallback to standard signed url
            signed = self.get_signed_url(clean_key, expires_in_seconds=expires_in_seconds)
            return {
                "upload_url": signed,
                "key": clean_key,
                "bucket": self.bucket_name,
                "provider": STORAGE_PROVIDER_SUPABASE,
                "expires_in": expires_in_seconds
            }


class StorageManager:
    """
    Singleton / factory providing tenant-scoped storage operations
    with key isolation across originals, proxies, renders, and waveforms.
    """

    _provider: Optional[BaseStorageProvider] = None

    @classmethod
    def get_provider(cls) -> BaseStorageProvider:
        if cls._provider is None:
            # Check environment for Supabase Storage credentials
            provider_type = os.getenv("STORAGE_PROVIDER", "").lower()
            supabase_url = os.getenv("SUPABASE_URL", "")
            supabase_key = os.getenv("SUPABASE_SERVICE_ROLE_KEY") or os.getenv("SUPABASE_KEY") or os.getenv("SUPABASE_ANON_KEY", "")
            bucket_name = os.getenv("SUPABASE_STORAGE_BUCKET", "framora-media")

            if (provider_type == "supabase" or (supabase_url and supabase_key)) and provider_type != "local":
                cls._provider = SupabaseStorageProvider(
                    supabase_url=supabase_url,
                    supabase_key=supabase_key,
                    bucket_name=bucket_name
                )
            else:
                cls._provider = LocalStorageProvider()
        return cls._provider

    @classmethod
    def set_provider(cls, provider: BaseStorageProvider) -> None:
        cls._provider = provider

    @classmethod
    def reset(cls) -> None:
        cls._provider = None

    # Namespace key builders
    @staticmethod
    def build_original_key(user_id: str, asset_id: str, filename: str) -> str:
        clean_name = sanitize_filename(filename)
        return f"originals/{user_id}/{asset_id}/{clean_name}"

    @staticmethod
    def build_proxy_key(user_id: str, asset_id: str, filename: str) -> str:
        clean_name = sanitize_filename(filename)
        return f"proxies/{user_id}/{asset_id}/{clean_name}"

    @staticmethod
    def build_export_key(user_id: str, render_id: str, filename: str) -> str:
        clean_name = sanitize_filename(filename)
        return f"exports/{user_id}/{render_id}/{clean_name}"

    @staticmethod
    def build_thumbnail_key(user_id: str, asset_id: str, filename: str) -> str:
        clean_name = sanitize_filename(filename)
        return f"thumbnails/{user_id}/{asset_id}/{clean_name}"

    @staticmethod
    def build_waveform_key(user_id: str, asset_id: str, filename: str) -> str:
        clean_name = sanitize_filename(filename)
        return f"waveforms/{user_id}/{asset_id}/{clean_name}"
