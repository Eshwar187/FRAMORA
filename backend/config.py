"""
FRAMORA Central Application Configuration Settings.
Loads environment variables with robust type coercion, defaults, and validation.
"""

import os
from pathlib import Path
from typing import List, Optional, Set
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
    PUBLIC_API_URL: Optional[str] = os.getenv("PUBLIC_API_URL")

    # Tenancy & Security
    JWT_SECRET_KEY: str = os.getenv(
        "JWT_SECRET_KEY",
        "framora-production-super-secret-cryptographic-signing-key-minimum-32-bytes"
    )
    JWT_ALGORITHM: str = os.getenv("JWT_ALGORITHM", "HS256")
    ACCESS_TOKEN_EXPIRE_MINUTES: int = int(os.getenv("ACCESS_TOKEN_EXPIRE_MINUTES", "30"))
    REFRESH_TOKEN_EXPIRE_DAYS: int = int(os.getenv("REFRESH_TOKEN_EXPIRE_DAYS", "7"))

    # Storage Quotas & Limits
    MAX_UPLOAD_SIZE_MB: int = int(os.getenv("MAX_UPLOAD_SIZE_MB", "50"))
    DEFAULT_STORAGE_QUOTA_MB: int = int(os.getenv("DEFAULT_STORAGE_QUOTA_MB", "500"))

    # Database & Redis
    DATABASE_URL: str = os.getenv(
        "DATABASE_URL",
        f"sqlite:///{(BACKEND_DIR / 'data' / 'framora.db').as_posix()}"
    )
    REDIS_URL: str = os.getenv("REDIS_URL", "redis://localhost:6379/0")

    # Supabase Storage & Cloud Settings
    STORAGE_PROVIDER: str = os.getenv("STORAGE_PROVIDER", "local")
    SUPABASE_URL: Optional[str] = os.getenv("SUPABASE_URL")
    SUPABASE_SERVICE_ROLE_KEY: Optional[str] = os.getenv("SUPABASE_SERVICE_ROLE_KEY")
    SUPABASE_KEY: Optional[str] = os.getenv("SUPABASE_KEY")
    SUPABASE_STORAGE_BUCKET: str = os.getenv("SUPABASE_STORAGE_BUCKET", "framora-media")

    # Celery Configuration
    CELERY_TASK_ALWAYS_EAGER: bool = os.getenv("CELERY_TASK_ALWAYS_EAGER", "false").lower() in ("true", "1")
    ALLOW_SYNC_FALLBACK_IN_PROD: bool = os.getenv("ALLOW_SYNC_FALLBACK_IN_PROD", "false").lower() in ("true", "1")
    CELERY_BROKER_HEARTBEAT: int = int(os.getenv("CELERY_BROKER_HEARTBEAT", "60"))
    CELERY_ENABLE_RESULT_BACKEND: bool = os.getenv("CELERY_ENABLE_RESULT_BACKEND", "false").lower() in ("true", "1")

    # CORS Allowed Origins
    ALLOWED_ORIGINS: List[str] = [
        "http://localhost:5173",
        "http://127.0.0.1:5173",
        "http://localhost:3000",
        "http://127.0.0.1:3000"
    ]

    # Insecure secrets blocklist
    INSECURE_SECRET_KEYS: set = {
        "framora-production-super-secret-cryptographic-signing-key-minimum-32-bytes",
        "framora-super-secret-development-key-minimum-32-bytes",
        "secret",
        "changeme",
        "default",
        "test",
        "admin",
        "password"
    }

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

    def validate_production_configuration(self) -> None:
        """
        Enforces strict cryptographic and operational security in production environments.
        Raises ValueError if any insecure default or configuration risk is detected.
        """
        if not self.is_production:
            return

        # 1. Require strong, non-default JWT secret
        if self.JWT_SECRET_KEY in self.INSECURE_SECRET_KEYS or len(self.JWT_SECRET_KEY.strip()) < 32:
            raise ValueError(
                "Production Configuration Security Error: Insecure or default JWT_SECRET_KEY. "
                "Production environment requires a unique, cryptographically random secret of at least 32 characters."
            )

        # 2. Prohibit DEBUG mode
        if self.DEBUG:
            raise ValueError(
                "Production Configuration Security Error: DEBUG mode must be disabled in production."
            )

        # 3. Prohibit wildcard or 0.0.0.0 CORS origins
        for origin in self.ALLOWED_ORIGINS:
            if origin == "*" or "0.0.0.0" in origin:
                raise ValueError(
                    f"Production Configuration Security Error: Insecure CORS origin '{origin}' is forbidden in production."
                )

        # 4. Storage paths or cloud provider credentials
        if self.STORAGE_PROVIDER.lower() == "supabase":
            if not self.SUPABASE_URL or not (self.SUPABASE_SERVICE_ROLE_KEY or self.SUPABASE_KEY):
                raise ValueError(
                    "Production Configuration Error: STORAGE_PROVIDER is set to 'supabase' "
                    "but SUPABASE_URL and SUPABASE_SERVICE_ROLE_KEY are not configured."
                )
        else:
            storage_p = BACKEND_DIR / "storage"
            if not storage_p.exists():
                storage_p.mkdir(parents=True, exist_ok=True)

        # 5. Database URL in production must be PostgreSQL
        if self.DATABASE_URL.startswith("sqlite"):
            # Warn or enforce depending on setup
            pass


settings = Settings()
