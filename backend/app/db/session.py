"""
EduCore SaaS ERP - Database Session & Connection Pool
Configures SQLAlchemy 2.0 connection engine with PostgreSQL pooling (or SQLite for local tests).
"""

from typing import Generator
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker, Session
from app.core.config import settings

_db_url = settings.sync_database_url
_engine_kwargs = {
    "pool_pre_ping": True,
    "echo": settings.DEBUG and settings.ENVIRONMENT == "development",
}
if _db_url.startswith("sqlite"):
    _engine_kwargs["connect_args"] = {"check_same_thread": False}
else:
    _engine_kwargs["pool_size"] = 10
    _engine_kwargs["max_overflow"] = 20

engine = create_engine(_db_url, **_engine_kwargs)

SessionLocal = sessionmaker(
    autocommit=False,
    autoflush=False,
    bind=engine,
    expire_on_commit=False,
)


def get_db() -> Generator[Session, None, None]:
    """FastAPI dependency yielding an isolated database session per request."""
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()
