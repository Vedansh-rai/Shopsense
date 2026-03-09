"""
Database Setup — Async SQLAlchemy engine and session factory.

WHY async SQLAlchemy?
  FastAPI is async-first. Using sync DB calls would block the event loop,
  defeating the purpose. asyncpg is the fastest PostgreSQL driver for Python,
  and SQLAlchemy 2.0 has first-class async support.
"""

from __future__ import annotations

from sqlalchemy.ext.asyncio import (
    AsyncSession,
    async_sessionmaker,
    create_async_engine,
)
from sqlalchemy.orm import DeclarativeBase

from backend.app.core.config import settings

# Create async engine with connection pooling
# pool_pre_ping=True catches stale connections before they fail queries
engine = create_async_engine(
    settings.DATABASE_URL,
    echo=settings.DEBUG,
    pool_size=settings.DB_POOL_SIZE,
    max_overflow=settings.DB_MAX_OVERFLOW,
    pool_pre_ping=True,
)

# Session factory — used by the get_db() dependency
async_session_factory = async_sessionmaker(
    engine,
    class_=AsyncSession,
    expire_on_commit=False,  # Keep objects accessible after commit
)


class Base(DeclarativeBase):
    """Base class for all SQLAlchemy models.
    
    All models inherit from this to get:
      - Declarative mapping
      - Automatic table name generation
      - Shared metadata for Alembic migrations
    """
    pass
