# ACEA Sentinel - Production Configuration

import os
import secrets
import tempfile
from pydantic_settings import BaseSettings
from typing import Optional, List
from pathlib import Path

# Ephemeral dev-only secret — regenerated each process start.
# Production MUST use JWT_SECRET env var instead.
_DEV_JWT_SECRET = secrets.token_hex(32)


class Settings(BaseSettings):
    PROJECT_NAME: str = "ACEA Sentinel"
    VERSION: str = "3.0.0"
    API_V1_STR: str = "/api/v1"
    
    # ========== ENVIRONMENT ==========
    # Set to "production" on Railway via env var
    ENVIRONMENT: str = "development"
    # Railway injects PORT; local default is 8000
    PORT: int = 8000
    # Frontend URL for CORS (e.g. https://your-app.vercel.app)
    FRONTEND_URL: str = ""
    
    # Gemini API
    GEMINI_API_KEYS: str = ""  # Comma separated
    
    # CodeSandbox API (deprecated - using Daytona now)
    CODESANDBOX_API_KEY: str = ""
    
    # Daytona SDK - for code execution sandboxes
    DAYTONA_API_KEY: str = ""
    
    # E2B SDK - for cloud code execution sandboxes
    E2B_API_KEY: str = ""
    E2B_TIMEOUT: int = 600  # Sandbox timeout in seconds
    
    # Self-healing / model defaults (previously hardcoded magic numbers)
    DEFAULT_MAX_RETRIES: int = 5          # Max self-healing retry budget
    GEMINI_TIMEOUT_SECONDS: int = 120     # Per-request timeout for Gemini API calls
    
    @property
    def api_keys_list(self) -> List[str]:
        return [k.strip() for k in self.GEMINI_API_KEYS.split(",") if k.strip()]
    
    @property
    def is_production(self) -> bool:
        return self.ENVIRONMENT.lower() == "production"
    
    # Database — SQLite locally, PostgreSQL on Railway
    # Railway: set DATABASE_URL=postgresql://user:pass@host/db
    DATABASE_URL: str = "sqlite:///./acea.db"
    
    # Redis — localhost for dev, Upstash/Railway Redis for production
    REDIS_URL: str = "redis://localhost:6379"
    USE_REDIS_PERSISTENCE: bool = False
    
    # Security — MUST be set via environment variable in production.
    # In development, a random ephemeral secret is generated per process.
    JWT_SECRET: str = ""
    JWT_ALGORITHM: str = "HS256"
    ACCESS_TOKEN_EXPIRE_MINUTES: int = 30
    
    @property
    def jwt_secret_key(self) -> str:
        """
        Returns the active JWT signing key.
        
        Production: requires JWT_SECRET env var — refuses to start without it.
        Development: falls back to a per-process random secret (sessions
                     won't survive restarts, which is acceptable for dev).
        """
        if self.JWT_SECRET:
            return self.JWT_SECRET
        if self.is_production:
            raise RuntimeError(
                "JWT_SECRET environment variable is required in production. "
                "Generate one with: python -c \"import secrets; print(secrets.token_hex(32))\""
            )
        # Dev-only: ephemeral random secret (generated once at import time)
        return _DEV_JWT_SECRET
    
    # ========== PHASE 3: PRODUCTION CONFIG ==========
    
    # File Storage — cross-platform temp directory
    PROJECTS_DIR: str = str(Path(tempfile.gettempdir()) / "acea_projects")
    MAX_PROJECT_SIZE_MB: int = 50
    
    # Rate Limiting
    MAX_REQUESTS_PER_HOUR: int = 100
    MAX_PROJECTS_PER_HOUR: int = 10
    
    # Cache
    ENABLE_CACHE: bool = True
    CACHE_TTL_HOURS: int = 24
    
    # Cleanup
    PROJECT_RETENTION_HOURS: int = 24
    ENABLE_AUTO_CLEANUP: bool = True
    
    # Logging
    LOG_LEVEL: str = "INFO"
    LOG_FILE: str = "acea_studio.log"
    
    class Config:
        env_file = str(Path(__file__).parent.parent.parent / ".env")
        case_sensitive = True


settings = Settings()
