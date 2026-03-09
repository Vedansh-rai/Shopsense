"""
Security — JWT authentication and password hashing.

Uses industry-standard bcrypt for passwords and HS256 JWTs for auth tokens.

WHY JWT over session-based auth?
  - Stateless: no server-side session storage needed
  - Scalable: works across multiple backend instances
  - Mobile-friendly: tokens work the same on web and mobile clients
  - Standard: widely supported by frontend frameworks (NextAuth, etc.)
"""

from __future__ import annotations

from datetime import datetime, timedelta
from typing import Any

from jose import JWTError, jwt
from passlib.context import CryptContext

from backend.app.core.config import settings

# Password hashing context using bcrypt
# WHY bcrypt? It's intentionally slow, making brute-force attacks expensive.
# The default 12 rounds take ~300ms per hash — fast enough for login,
# too slow for an attacker trying millions of passwords.
pwd_context = CryptContext(schemes=["bcrypt"], deprecated="auto")


def verify_password(plain_password: str, hashed_password: str) -> bool:
    """Verify a plaintext password against its bcrypt hash."""
    return pwd_context.verify(plain_password, hashed_password)


def get_password_hash(password: str) -> str:
    """Hash a password using bcrypt with automatic salt generation."""
    return pwd_context.hash(password)


def create_access_token(
    data: dict[str, Any],
    expires_delta: timedelta | None = None,
) -> str:
    """Create a JWT access token.
    
    Args:
        data: Payload to encode (typically {"sub": user_id}).
        expires_delta: Token lifetime. Defaults to settings value.
    
    Returns:
        Encoded JWT string.
    """
    to_encode = data.copy()
    expire = datetime.utcnow() + (
        expires_delta
        or timedelta(minutes=settings.ACCESS_TOKEN_EXPIRE_MINUTES)
    )
    to_encode.update({"exp": expire, "type": "access"})
    return jwt.encode(to_encode, settings.SECRET_KEY, algorithm=settings.ALGORITHM)


def create_refresh_token(
    data: dict[str, Any],
    expires_delta: timedelta | None = None,
) -> str:
    """Create a JWT refresh token (longer-lived than access tokens).
    
    Refresh tokens are used to obtain new access tokens without
    requiring the user to re-authenticate.
    """
    to_encode = data.copy()
    expire = datetime.utcnow() + (
        expires_delta
        or timedelta(days=settings.REFRESH_TOKEN_EXPIRE_DAYS)
    )
    to_encode.update({"exp": expire, "type": "refresh"})
    return jwt.encode(to_encode, settings.SECRET_KEY, algorithm=settings.ALGORITHM)


def decode_token(token: str) -> dict[str, Any]:
    """Decode and validate a JWT token.
    
    Raises:
        JWTError: If the token is invalid, expired, or tampered with.
    
    Returns:
        Decoded payload dict.
    """
    return jwt.decode(token, settings.SECRET_KEY, algorithms=[settings.ALGORITHM])
