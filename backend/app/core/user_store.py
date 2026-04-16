"""
ACEA Sentinel — MongoDB User Store

User management backed by MongoDB with password hashing.
"""

import hashlib
import hmac
import logging
import secrets
import time
from typing import Dict, Any, Optional

from bson import ObjectId
from bson.errors import InvalidId
from pymongo.errors import DuplicateKeyError

from app.core.database import get_database

logger = logging.getLogger(__name__)


class UserStore:
    """
    MongoDB-backed user management.
    
    Features:
    - PBKDF2-SHA256 password hashing (100k iterations)
    - Per-user salt
    - Unique username index
    - No local SQLite dependency
    """
    
    def __init__(self):
        self.db = get_database()
        self.users = self.db.users
        self._ensure_schema()
    
    def _ensure_schema(self):
        """Create required indexes if they don't exist."""
        self.users.create_index("username", unique=True)
    
    @staticmethod
    def _hash_password(password: str, salt: str) -> str:
        """PBKDF2-SHA256 with 100k iterations."""
        return hashlib.pbkdf2_hmac(
            'sha256',
            password.encode('utf-8'),
            salt.encode('utf-8'),
            100_000
        ).hex()
    
    def register(self, username: str, password: str, role: str = "user") -> Dict[str, Any]:
        """
        Register a new user.
        Returns user dict on success, raises ValueError on duplicate.
        """
        username = username.strip().lower()
        if not username or len(username) < 2:
            raise ValueError("Username must be at least 2 characters")
        if not password or len(password) < 4:
            raise ValueError("Password must be at least 4 characters")
        
        salt = secrets.token_hex(16)
        password_hash = self._hash_password(password, salt)
        now = time.time()
        
        try:
            result = self.users.insert_one(
                {
                    "username": username,
                    "password_hash": password_hash,
                    "salt": salt,
                    "role": role,
                    "created_at": now,
                    "last_login": None,
                }
            )
            return {"id": str(result.inserted_id), "username": username, "role": role}
        except DuplicateKeyError:
            raise ValueError(f"Username '{username}' already exists")
    
    def authenticate(self, username: str, password: str) -> Optional[Dict[str, Any]]:
        """
        Authenticate a user. Returns user dict or None.
        Uses constant-time comparison to prevent timing attacks.
        """
        username = username.strip().lower()
        row = self.users.find_one({"username": username})
        
        if row is None:
            # Prevent timing attacks: hash anyway
            self._hash_password(password, "dummy_salt_for_timing")
            return None
        
        computed = self._hash_password(password, row["salt"])
        if not hmac.compare_digest(computed, row["password_hash"]):
            return None
        
        self.users.update_one(
            {"_id": row["_id"]},
            {"$set": {"last_login": time.time()}},
        )
        
        return {
            "id": str(row["_id"]),
            "username": row["username"],
            "role": row["role"],
        }
    
    def get_user(self, user_id: int) -> Optional[Dict[str, Any]]:
        """Look up a user by ID."""
        try:
            object_id = ObjectId(str(user_id))
        except InvalidId:
            return None

        row = self.users.find_one({"_id": object_id})
        if not row:
            return None
        return {
            "id": str(row["_id"]),
            "username": row["username"],
            "role": row["role"],
            "created_at": row.get("created_at"),
            "last_login": row.get("last_login"),
        }
    
    def user_count(self) -> int:
        """Return total number of registered users."""
        return self.users.count_documents({})


# Singleton
_user_store: Optional[UserStore] = None

def get_user_store() -> UserStore:
    global _user_store
    if _user_store is None:
        _user_store = UserStore()
    return _user_store
