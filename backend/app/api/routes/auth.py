# Authentication endpoints — Multi-User

from fastapi import APIRouter, HTTPException, Depends
from pydantic import BaseModel
from app.core.auth import require_auth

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
    Authenticate username/password for Auth.js credentials provider.
    Returns user profile only (session cookie is handled by Next.js/Auth.js).
    """
    from app.core.user_store import get_user_store

    store = get_user_store()
    user = store.authenticate(request.username, request.password)

    if user is None:
        raise HTTPException(status_code=401, detail="Invalid username or password")

    return {
        "status": "authenticated",
        "user": {
            "id": user["id"],
            "username": user["username"],
            "role": user["role"]
        }
    }


@router.get("/auth/me")
async def get_me(current_user=Depends(require_auth)):
    """
    Return decoded Auth.js JWT payload for the current session.
    """
    return {"status": "ok", "user": current_user}
