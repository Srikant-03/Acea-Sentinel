"""
ACEA Sentinel — Auth.js JWT validation for FastAPI.

This module validates the encrypted Auth.js session JWT emitted by Next.js.
Both frontend and backend must share `AUTH_SECRET`.
"""

import os
from typing import Any, Dict, Annotated

from fastapi import Depends
from fastapi_nextauth_jwt import NextAuthJWT

# Reads AUTH_SECRET / AUTH_URL from environment.
# CSRF protection is enabled for production only.
_env = os.getenv("ENV", os.getenv("ENVIRONMENT", "development")).lower()
_auth_secret = os.getenv("AUTH_SECRET") or os.getenv("JWT_SECRET")
if not os.getenv("AUTH_URL"):
    os.environ["AUTH_URL"] = os.getenv("FRONTEND_URL", "http://localhost:3000")

if not _auth_secret:
    if _env in {"prod", "production"}:
        raise RuntimeError("AUTH_SECRET must be set in production.")
    # Dev fallback keeps local startup working until env is configured.
    _auth_secret = "dev-auth-secret-change-me"

_nextauth_jwt = NextAuthJWT(
    secret=_auth_secret,
    csrf_prevention_enabled=_env in {"prod", "production"},
)


async def get_current_user(
    payload: Annotated[Dict[str, Any], Depends(_nextauth_jwt)],
) -> Dict[str, Any]:
    """Validate Auth.js session cookie and return decoded payload."""
    return payload


# Alias for use as: dependencies=[Depends(require_auth)]
require_auth = get_current_user
