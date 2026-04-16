import logging
from urllib.parse import urlparse

from pymongo import MongoClient
from pymongo.database import Database
from app.core.config import settings

logger = logging.getLogger(__name__)
client: MongoClient | None = None
db: Database | None = None

def _resolve_database_name() -> str:
    parsed = urlparse(settings.MONGODB_URI)
    path_name = parsed.path.lstrip("/")
    return path_name or settings.MONGODB_DB_NAME

def _get_client() -> MongoClient:
    global client
    if client is None:
        client = MongoClient(
            settings.MONGODB_URI,
            serverSelectionTimeoutMS=5000,
            connectTimeoutMS=5000,
        )
    return client

def _get_db() -> Database:
    global db
    if db is None:
        db = _get_client()[_resolve_database_name()]
    return db

def create_db_and_tables():
    """
    Initialize MongoDB collections and indexes.
    Kept for compatibility with the existing FastAPI startup flow.
    """
    mongo_client = _get_client()
    database = _get_db()
    mongo_client.admin.command("ping")
    database.users.create_index("username", unique=True)
    database.projects.create_index("id", unique=True, sparse=True)
    database.agent_logs.create_index("project_id")

def get_session():
    """Compatibility helper for older imports expecting a session dependency."""
    yield _get_db()

def get_database() -> Database:
    return _get_db()
