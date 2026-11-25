"""
FRAMORA Database Configuration & Connection Management.
Supports PostgreSQL (with pgvector in production) and SQLite fallback for local development/testing.
"""

import os
from pathlib import Path
from typing import Optional
from sqlalchemy import create_engine, event
from sqlalchemy.orm import sessionmaker, declarative_base, scoped_session
from sqlalchemy.engine import Engine

# Root project directory
BACKEND_DIR = Path(__file__).resolve().parent.parent
DATA_DIR = BACKEND_DIR / "data"
DATA_DIR.mkdir(parents=True, exist_ok=True)

DEFAULT_SQLITE_PATH = DATA_DIR / "framora.db"
DEFAULT_SQLITE_URL = f"sqlite:///{DEFAULT_SQLITE_PATH.as_posix()}"

def normalize_database_url(url: str) -> str:
    """
    Normalizes PostgreSQL connection strings to explicitly use the installed
    psycopg2 driver (from psycopg2-binary), preserving SSL query parameters
    and leaving SQLite URLs untouched.
    """
    if url.startswith("postgres://"):
        return "postgresql+psycopg2://" + url[len("postgres://"):]
    if url.startswith("postgresql://"):
        return "postgresql+psycopg2://" + url[len("postgresql://"):]
    if url.startswith("postgresql+psycopg://"):
        return "postgresql+psycopg2://" + url[len("postgresql+psycopg://"):]
    return url


# Database URL from environment or default local SQLite
DATABASE_URL = normalize_database_url(os.getenv("DATABASE_URL", DEFAULT_SQLITE_URL))

IS_SQLITE = DATABASE_URL.startswith("sqlite")
IS_POSTGRES = DATABASE_URL.startswith("postgresql")

# Configure Engine
connect_args = {}
engine_kwargs = {
    "echo": os.getenv("SQL_ECHO", "false").lower() in ("true", "1"),
    "pool_pre_ping": True,
}

if IS_SQLITE:
    connect_args["check_same_thread"] = False
    connect_args["timeout"] = 15.0
else:
    # Production PostgreSQL / Supabase pooler options
    engine_kwargs.update({
        "pool_size": int(os.getenv("DB_POOL_SIZE", "10")),
        "max_overflow": int(os.getenv("DB_MAX_OVERFLOW", "20")),
        "pool_recycle": int(os.getenv("DB_POOL_RECYCLE", "1800")), # 30 min recycle
        "pool_timeout": float(os.getenv("DB_POOL_TIMEOUT", "30.0"))
    })

engine = create_engine(
    DATABASE_URL,
    connect_args=connect_args,
    **engine_kwargs
)

# Enable Foreign Keys & WAL Mode for SQLite
if IS_SQLITE:
    @event.listens_for(engine, "connect")
    def set_sqlite_pragma(dbapi_connection, connection_record):
        cursor = dbapi_connection.cursor()
        cursor.execute("PRAGMA foreign_keys=ON")
        cursor.execute("PRAGMA journal_mode=WAL")
        cursor.execute("PRAGMA synchronous=NORMAL")
        cursor.execute("PRAGMA busy_timeout=5000")
        cursor.close()

# Session Factories
SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)
ScopedSession = scoped_session(SessionLocal)
Base = declarative_base()

def get_engine() -> Engine:
    """Returns the active SQLAlchemy Engine."""
    return engine

def get_db():
    """FastAPI Dependency for database session injection with auto-cleanup."""
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()
