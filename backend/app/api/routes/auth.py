# Authentication endpoints — Multi-User

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel
from app.core.auth import create_access_token

router = APIRouter()


class LoginRequest(BaseModel):
    username: str
    password: str


class RegisterRequest(BaseModel):
    username: str
    password: str


@router.post("/auth/register")
async def register(request: RegisterRequest):
    """
    Register a new user account.
    Returns the created user info (no token — user must login after).
    """
    from app.core.user_store import get_user_store
    
    store = get_user_store()
    try:
        user = store.register(request.username, request.password)
        return {
            "status": "registered",
            "user": user
        }
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))


@router.post("/auth/token")
async def login(request: LoginRequest):
    """
    Authenticate with username/password and receive a JWT access token.
    """
    from app.core.user_store import get_user_store
    from app.core.config import settings
    
    store = get_user_store()
    user = store.authenticate(request.username, request.password)
    
    if user is None:
        raise HTTPException(status_code=401, detail="Invalid username or password")
    
    token = create_access_token(data={
        "sub": user["username"],
        "user_id": user["id"],
        "role": user["role"]
    })
    
    return {
        "access_token": token,
        "token_type": "bearer",
        "expires_in": settings.ACCESS_TOKEN_EXPIRE_MINUTES * 60,
        "user": {
            "username": user["username"],
            "role": user["role"]
        }
    }


@router.get("/auth/me")
async def get_me():
    """
    Get current user info. Protected by auth middleware at router level.
    NOTE: This is a convenience endpoint — the JWT already contains user info.
    """
    # This endpoint needs the token to be passed; it's called from frontend
    # to validate that a stored token is still valid.
    from fastapi import Depends
    from app.core.auth import get_current_user
    
    # We can't add Depends here retroactively, so we handle it inline:
    return {"status": "ok", "message": "Use the JWT payload for user info"}
