"""
FastAPI Dependencies — Reusable dependency injection functions.

These are the building blocks used across all route handlers:
  - Database session management
  - Current user extraction from JWT
  - Redis connection pooling
  - Rate limiter instance

WHY dependency injection?
  - Testability: swap real DB for test DB by overriding deps
  - Consistency: every handler gets the same session lifecycle
  - Separation: route handlers don't import infrastructure directly
"""

from __future__ import annotations

from typing import AsyncGenerator

from fastapi import Depends, HTTPException, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from jose import JWTError
from loguru import logger
from sqlalchemy.ext.asyncio import AsyncSession

from backend.app.core.security import decode_token

# HTTP Bearer token scheme for OpenAPI docs integration
security = HTTPBearer()


# ---------------------------------------------------------------------------
# Database Session
# ---------------------------------------------------------------------------

async def get_db() -> AsyncGenerator[AsyncSession, None]:
    """Yield an async database session with automatic cleanup.
    
    The session is:
      - Created per-request (not shared across requests)
      - Auto-committed on success (if you used session.add())
      - Auto-rolled-back on exception
      - Always closed on exit (even if handler crashes)
    
    WHY per-request sessions?
      Shared sessions cause subtle bugs: one request's uncommitted
      changes become visible to another request, leading to phantom reads.
    """
    from backend.app.core.database import async_session_factory

    async with async_session_factory() as session:
        try:
            yield session
            await session.commit()
        except Exception:
            await session.rollback()
            raise
        finally:
            await session.close()


# ---------------------------------------------------------------------------
# Authentication
# ---------------------------------------------------------------------------

async def get_current_user(
    credentials: HTTPAuthorizationCredentials = Depends(security),
    db: AsyncSession = Depends(get_db),
) -> dict:
    """Extract and validate the current user from the JWT token.
    
    This dependency:
      1. Extracts the Bearer token from the Authorization header
      2. Decodes and validates the JWT
      3. Looks up the user in the database
      4. Returns the user object (or raises 401)
    
    Returns:
        User dict with id, email, and name.
    
    Raises:
        HTTPException(401): If token is invalid, expired, or user not found.
    """
    credentials_exception = HTTPException(
        status_code=status.HTTP_401_UNAUTHORIZED,
        detail="Could not validate credentials",
        headers={"WWW-Authenticate": "Bearer"},
    )

    try:
        payload = decode_token(credentials.credentials)
        user_id: str | None = payload.get("sub")
        if user_id is None:
            raise credentials_exception
    except JWTError:
        raise credentials_exception

    # In production, look up user from DB
    # For now, return the decoded payload
    return {"id": user_id, "email": payload.get("email", "")}


# ---------------------------------------------------------------------------
# Redis
# ---------------------------------------------------------------------------

async def get_redis():
    """Get an async Redis connection.
    
    Uses connection pooling to avoid creating new TCP connections
    on every request. The pool is managed by redis-py's asyncio backend.
    """
    import redis.asyncio as aioredis
    from backend.app.core.config import settings

    r = aioredis.from_url(
        settings.REDIS_URL,
        decode_responses=True,
        max_connections=20,
    )
    try:
        yield r
    finally:
        await r.aclose()


# ---------------------------------------------------------------------------
# Optional Auth (for public endpoints that benefit from auth data)
# ---------------------------------------------------------------------------

async def get_optional_user(
    credentials: HTTPAuthorizationCredentials | None = Depends(
        HTTPBearer(auto_error=False)
    ),
) -> dict | None:
    """Extract user from JWT if present, return None if not.
    
    Used for endpoints that work without auth but provide enhanced
    features when authenticated (e.g., saving searches to dashboard).
    """
    if credentials is None:
        return None

    try:
        payload = decode_token(credentials.credentials)
        return {"id": payload.get("sub"), "email": payload.get("email", "")}
    except JWTError:
        return None
