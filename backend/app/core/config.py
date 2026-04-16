# ACEA Sentinel - Production Configuration

import os
import tempfile
from pathlib import Path

from pydantic_settings import BaseSettings
from pydantic_settings import SettingsConfigDict
from typing import List
from dotenv import dotenv_values

ENV_FILE = Path(__file__).parent.parent.parent / ".env"
ENV_FILE_VALUES = dotenv_values(ENV_FILE)


def _env_or_default(name: str, default: str) -> str:
    """
    Prefer real environment variables, then backend/.env, and only then
    fall back to local development defaults.
    """
    value = os.getenv(name)
    if value not in (None, ""):
        return value

    env_file_value = ENV_FILE_VALUES.get(name)
    if env_file_value not in (None, ""):
        return str(env_file_value)

    return default

class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=str(ENV_FILE),
        case_sensitive=True,
        extra="ignore",
    )

    PROJECT_NAME: str = "ACEA Sentinel"
    VERSION: str = "3.0.0"
    API_V1_STR: str = "/api/v1"
    
    # ========== ENVIRONMENT ==========
    # Set to "production" on Railway via env var
    ENVIRONMENT: str = "development"
    # Railway injects PORT; local default is 8000
    PORT: int = 8000
    # Frontend URL for CORS (e.g. https://your-app.vercel.app)
    FRONTEND_URL: str = _env_or_default("FRONTEND_URL", "http://localhost:3000")
    
    # Gemini API (legacy — kept for backward compat; no longer used for LLM calls)
    GEMINI_API_KEYS: str = ""  # Comma separated
    
    # Groq API (primary LLM provider — all agents route through Groq)
    GROQ_API_KEYS: str = ""  # Comma separated
    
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
    def groq_api_keys_list(self) -> List[str]:
        return [k.strip() for k in self.GROQ_API_KEYS.split(",") if k.strip()]
    
    @property
    def is_production(self) -> bool:
        return self.ENVIRONMENT.lower() == "production"
    
    # MongoDB Atlas / local MongoDB connection
    MONGODB_URI: str = _env_or_default("MONGODB_URI", "mongodb://localhost:27017")
    MONGODB_DB_NAME: str = _env_or_default("MONGODB_DB_NAME", "acea_db")
    
    # Redis — localhost for dev, Upstash/Railway Redis for production
    REDIS_URL: str = _env_or_default("REDIS_URL", "redis://localhost:6379")
    USE_REDIS_PERSISTENCE: bool = False
    
    # Auth.js / fastapi-nextauth-jwt shared secret and canonical frontend URL.
    AUTH_SECRET: str = ""
    AUTH_URL: str = _env_or_default("AUTH_URL", "http://localhost:3000")
    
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
    
settings = Settings()
