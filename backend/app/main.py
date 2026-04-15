# Fix Windows event loop BEFORE any async imports.
# uvicorn reload=True spawns child processes that lose the policy set in run_backend.py.
# Playwright requires ProactorEventLoop for subprocess creation on Windows.
import sys
if sys.platform == "win32":
    import asyncio
    asyncio.set_event_loop_policy(asyncio.WindowsProactorEventLoopPolicy())

# Load environment variables from .env first
from dotenv import load_dotenv
load_dotenv()

from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
import socketio
from contextlib import asynccontextmanager
from slowapi import _rate_limit_exceeded_handler
from slowapi.errors import RateLimitExceeded
from app.core.rate_limiter import limiter
from app.core.database import create_db_and_tables

@asynccontextmanager
async def lifespan(app: FastAPI):
    # Startup: Create DB tables
    create_db_and_tables()
    yield
    # Shutdown logic if needed

# Initialize FastAPI app
fastapi_app = FastAPI(
    title="ACEA Sentinel API",
    description="Backend API for ACEA Sentinel Autonomous Software Engineering Platform",
    version="1.0.0",
    lifespan=lifespan
)

# Register rate limiter
fastapi_app.state.limiter = limiter
fastapi_app.add_exception_handler(RateLimitExceeded, _rate_limit_exceeded_handler)

# Configure CORS — works for both local dev and production
import os

origins = [
    "http://localhost:3000",
    "http://127.0.0.1:3000",
]

# Add production frontend URL if set (e.g. https://your-exact-app.vercel.app)
# IMPORTANT: Only the exact FRONTEND_URL is allowed — no wildcard subdomains.
frontend_url = os.getenv("FRONTEND_URL", "")
if frontend_url:
    origins.append(frontend_url)
    # Also allow the bare domain without trailing slash
    if frontend_url.endswith("/"):
        origins.append(frontend_url.rstrip("/"))

environment = os.getenv("ENVIRONMENT", "development")

fastapi_app.add_middleware(
    CORSMiddleware,
    allow_origins=origins,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# HTTPS enforcement in production
if environment == "production":
    from starlette.middleware.httpsredirect import HTTPSRedirectMiddleware
    from starlette.middleware.trustedhost import TrustedHostMiddleware

    # Force HTTP → HTTPS redirect
    fastapi_app.add_middleware(HTTPSRedirectMiddleware)

    # Restrict to trusted hosts (prevents host header attacks)
    allowed_hosts = [h.replace("https://", "").replace("http://", "").rstrip("/") for h in origins if h]
    if allowed_hosts:
        fastapi_app.add_middleware(TrustedHostMiddleware, allowed_hosts=allowed_hosts)

    # HSTS header via custom middleware
    from starlette.middleware.base import BaseHTTPMiddleware
    from starlette.requests import Request as StarletteRequest

    class HSTSMiddleware(BaseHTTPMiddleware):
        async def dispatch(self, request: StarletteRequest, call_next):
            response = await call_next(request)
            # max-age=31536000 (1 year), includeSubDomains
            response.headers["Strict-Transport-Security"] = (
                "max-age=31536000; includeSubDomains; preload"
            )
            return response

    fastapi_app.add_middleware(HSTSMiddleware)

# Import sio from socket_manager (no circular import)
from app.core.socket_manager import sio

# Import event handlers to register them with sio
# This import has NO circular dependency now because event_handlers imports sio from socket_manager, not from here
from app import event_handlers

# Include API Router
from app.api import endpoints
fastapi_app.include_router(endpoints.router, prefix="/api")

# Mount Static Files (Generated Projects) — works on both local and Railway
from fastapi.staticfiles import StaticFiles

PROJECTS_DIR = os.path.join(os.path.dirname(os.path.dirname(os.path.dirname(__file__))), "generated_projects")
os.makedirs(PROJECTS_DIR, exist_ok=True)
fastapi_app.mount("/preview", StaticFiles(directory=PROJECTS_DIR, html=True), name="preview")

# Mount Screenshots for Visual Verification
SCREENSHOTS_DIR = os.path.join(os.path.dirname(os.path.dirname(os.path.dirname(__file__))), "screenshots")
os.makedirs(SCREENSHOTS_DIR, exist_ok=True)
fastapi_app.mount("/screenshots", StaticFiles(directory=SCREENSHOTS_DIR), name="screenshots")

# Finalize Socket App - Wrap FastAPI with Socket.IO
# This ensures socket.io paths are handled first
app = socketio.ASGIApp(sio, fastapi_app)

# Health endpoints need to be attached to the inner FastAPI app
@fastapi_app.get("/")
async def root():
    return {"message": "ACEA Sentinel System Online", "status": "active", "environment": environment}

@fastapi_app.get("/health")
async def health_check():
    redis_status = "disabled"
    db_status = "active"
    
    if os.getenv("USE_REDIS_PERSISTENCE", "false").lower() == "true":
         try:
             import redis.asyncio as redis
             url = os.getenv("REDIS_URL", "redis://localhost:6379/0")
             client = redis.from_url(url, socket_connect_timeout=1)
             await client.ping()
             await client.close()
             redis_status = "connected"
         except Exception as e:
             redis_status = f"error: {str(e)}"

    return {
        "status": "healthy", 
        "environment": environment,
        "services": {
            "database": db_status, 
            "redis": redis_status
        }
    }
