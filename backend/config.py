"""
FRAMORA Central Application Configuration Settings.
Loads environment variables with robust type coercion, defaults, and validation.
"""

import os
from pathlib import Path
from typing import List
from pydantic_settings import BaseSettings

BACKEND_DIR = Path(__file__).resolve().parent
PROJECT_ROOT = BACKEND_DIR.parent


class Settings(BaseSettings):
    """Application runtime configuration parameters."""

    # Environment & Host
    APP_ENV: str = os.getenv("APP_ENV", os.getenv("ENV", "development"))
    DEBUG: bool = os.getenv("DEBUG", "false").lower() in ("true", "1")
    PORT: int = int(os.getenv("PORT", "8000"))
    HOST: str = os.getenv("HOST", "0.0.0.0")

    # Tenancy & Security
    JWT_SECRET_KEY: str = os.getenv(
        "JWT_SECRET_KEY",
        "framora-production-super-secret-cryptographic-signing-key-minimum-32-bytes"
    )
    JWT_ALGORITHM: str = os.getenv("JWT_ALGORITHM", "HS256")
    ACCESS_TOKEN_EXPIRE_MINUTES: int = int(os.getenv("ACCESS_TOKEN_EXPIRE_MINUTES", "30"))
    REFRESH_TOKEN_EXPIRE_DAYS: int = int(os.getenv("REFRESH_TOKEN_EXPIRE_DAYS", "7"))

    # Storage Quotas & Limits
    MAX_UPLOAD_SIZE_MB: int = int(os.getenv("MAX_UPLOAD_SIZE_MB", "500"))
    DEFAULT_STORAGE_QUOTA_MB: int = int(os.getenv("DEFAULT_STORAGE_QUOTA_MB", "5120")) # 5 GB

    # Database & Redis
    DATABASE_URL: str = os.getenv(
        "DATABASE_URL",
        f"sqlite:///{(BACKEND_DIR / 'data' / 'framora.db').as_posix()}"
    )
    REDIS_URL: str = os.getenv("REDIS_URL", "redis://localhost:6379/0")

    # Celery Configuration
    CELERY_TASK_ALWAYS_EAGER: bool = os.getenv("CELERY_TASK_ALWAYS_EAGER", "false").lower() in ("true", "1")
    ALLOW_SYNC_FALLBACK_IN_PROD: bool = os.getenv("ALLOW_SYNC_FALLBACK_IN_PROD", "false").lower() in ("true", "1")

    # CORS Allowed Origins
    ALLOWED_ORIGINS: List[str] = [
        "http://localhost:5173",
        "http://127.0.0.1:5173",
        "http://localhost:3000",
        "http://127.0.0.1:3000",
        "http://0.0.0.0:5173"
    ]

    # Logging
    LOG_LEVEL: str = os.getenv("LOG_LEVEL", "INFO").upper()

    @property
    def is_production(self) -> bool:
        return self.APP_ENV.lower() in ("production", "prod")

    @property
    def max_upload_size_bytes(self) -> int:
        return self.MAX_UPLOAD_SIZE_MB * 1024 * 1024

    @property
    def default_storage_quota_bytes(self) -> int:
        return self.DEFAULT_STORAGE_QUOTA_MB * 1024 * 1024


settings = Settings()
