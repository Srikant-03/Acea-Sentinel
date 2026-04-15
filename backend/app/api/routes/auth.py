# Authentication endpoints

from fastapi import APIRouter, HTTPException
from app.api.models import APIKeyRequest
from app.core.auth import create_access_token

router = APIRouter()


@router.post("/auth/token")
async def login(request: APIKeyRequest):
    """
    Exchange an API key for a JWT access token.
    
    The API key must match the JWT_SECRET configured in .env.
    Returns a Bearer token for authenticating subsequent requests.
    """
    from app.core.config import settings
    
    if request.api_key != settings.jwt_secret_key:
        raise HTTPException(status_code=401, detail="Invalid API key")
    
    token = create_access_token(data={"sub": "acea_user", "role": "admin"})
    return {
        "access_token": token,
        "token_type": "bearer",
        "expires_in": settings.ACCESS_TOKEN_EXPIRE_MINUTES * 60
    }
