"""
ACEA Sentinel — JWT Authentication Module

Provides:
  - create_access_token()  : Mint a signed JWT
  - require_auth           : FastAPI Depends() guard for protected routes
  - get_current_user       : Extract user payload from a valid token

Usage in endpoints:
    from app.core.auth import require_auth
    
    @router.get("/protected", dependencies=[Depends(require_auth)])
    async def protected_route(): ...
"""

from datetime import datetime, timedelta, timezone
from typing import Any, Dict, Optional

import jwt
from fastapi import Depends, HTTPException, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer

from app.core.config import settings

# ---------- scheme ----------
_bearer_scheme = HTTPBearer(auto_error=True)


# ---------- token creation ----------
def create_access_token(
    data: Dict[str, Any],
    expires_delta: Optional[timedelta] = None,
) -> str:
    """Create a signed JWT access token."""
    to_encode = data.copy()
    expire = datetime.now(timezone.utc) + (
        expires_delta or timedelta(minutes=settings.ACCESS_TOKEN_EXPIRE_MINUTES)
    )
    to_encode.update({"exp": expire, "iat": datetime.now(timezone.utc)})
    return jwt.encode(to_encode, settings.jwt_secret_key, algorithm=settings.JWT_ALGORITHM)


# ---------- token verification ----------
def _decode_token(token: str) -> Dict[str, Any]:
    """Decode and validate a JWT. Raises HTTPException on failure."""
    try:
        payload = jwt.decode(
            token,
            settings.jwt_secret_key,
            algorithms=[settings.JWT_ALGORITHM],
        )
        return payload
    except jwt.ExpiredSignatureError:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Token has expired",
            headers={"WWW-Authenticate": "Bearer"},
        )
    except jwt.InvalidTokenError:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid authentication token",
            headers={"WWW-Authenticate": "Bearer"},
        )


# ---------- FastAPI dependencies ----------
async def get_current_user(
    credentials: HTTPAuthorizationCredentials = Depends(_bearer_scheme),
) -> Dict[str, Any]:
    """
    FastAPI dependency that extracts and validates the Bearer token.
    Returns the decoded JWT payload (contains 'sub', 'role', etc.).
    """
    return _decode_token(credentials.credentials)


# Alias for use as:  dependencies=[Depends(require_auth)]
require_auth = get_current_user
