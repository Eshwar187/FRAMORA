"""
FRAMORA Database Session & Transaction Management.
Provides context managers for transactional execution and safe rollbacks.
"""

from contextlib import contextmanager
from typing import Generator
from sqlalchemy.orm import Session
try:
    from .config import SessionLocal
except ImportError:
    from config import SessionLocal

@contextmanager
def transactional_session() -> Generator[Session, None, None]:
    """
    Context manager providing an atomic database transaction.
    Commits on success; automatically rolls back on any exception.
    """
    session = SessionLocal()
    try:
        yield session
        session.commit()
    except Exception:
        session.rollback()
        raise
    finally:
        session.close()

def get_session() -> Session:
    """Returns a standalone database session. Caller must close it."""
    return SessionLocal()
