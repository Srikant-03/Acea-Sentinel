"""
ACEA Sentinel — SQLite User Store

Efficient, file-based user management with bcrypt password hashing.
No external database dependency — uses SQLite bundled with Python.
"""

import hashlib
import hmac
import logging
import os
import secrets
import sqlite3
import time
from pathlib import Path
from typing import Dict, Any, Optional

logger = logging.getLogger(__name__)

# Database location — same directory as other ACEA data
_DB_DIR = Path(__file__).parent.parent.parent  # backend/
_DB_PATH = _DB_DIR / "acea_users.db"


class UserStore:
    """
    SQLite-backed user management.
    
    Features:
    - PBKDF2-SHA256 password hashing (100k iterations)
    - Per-user salt
    - Thread-safe (SQLite WAL mode)
    - Auto-creates schema on first use
    """
    
    def __init__(self, db_path: str = None):
        self.db_path = db_path or str(_DB_PATH)
        self._ensure_schema()
    
    def _get_conn(self) -> sqlite3.Connection:
        conn = sqlite3.connect(self.db_path)
        conn.row_factory = sqlite3.Row
        conn.execute("PRAGMA journal_mode=WAL")  # Better concurrent performance
        conn.execute("PRAGMA busy_timeout=5000")
        return conn
    
    def _ensure_schema(self):
        """Create tables if they don't exist."""
        conn = self._get_conn()
        try:
            conn.executescript("""
                CREATE TABLE IF NOT EXISTS users (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    username TEXT UNIQUE NOT NULL,
                    password_hash TEXT NOT NULL,
                    salt TEXT NOT NULL,
                    role TEXT DEFAULT 'user',
                    created_at REAL NOT NULL,
                    last_login REAL
                );
                CREATE INDEX IF NOT EXISTS idx_users_username ON users(username);
            """)
            conn.commit()
        finally:
            conn.close()
    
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
        
        conn = self._get_conn()
        try:
            conn.execute(
                "INSERT INTO users (username, password_hash, salt, role, created_at) VALUES (?, ?, ?, ?, ?)",
                (username, password_hash, salt, role, now)
            )
            conn.commit()
            user_id = conn.execute("SELECT last_insert_rowid()").fetchone()[0]
            return {"id": user_id, "username": username, "role": role}
        except sqlite3.IntegrityError:
            raise ValueError(f"Username '{username}' already exists")
        finally:
            conn.close()
    
    def authenticate(self, username: str, password: str) -> Optional[Dict[str, Any]]:
        """
        Authenticate a user. Returns user dict or None.
        Uses constant-time comparison to prevent timing attacks.
        """
        username = username.strip().lower()
        conn = self._get_conn()
        try:
            row = conn.execute(
                "SELECT id, username, password_hash, salt, role FROM users WHERE username = ?",
                (username,)
            ).fetchone()
            
            if row is None:
                # Prevent timing attacks: hash anyway
                self._hash_password(password, "dummy_salt_for_timing")
                return None
            
            computed = self._hash_password(password, row["salt"])
            if not hmac.compare_digest(computed, row["password_hash"]):
                return None
            
            # Update last_login
            conn.execute("UPDATE users SET last_login = ? WHERE id = ?", (time.time(), row["id"]))
            conn.commit()
            
            return {
                "id": row["id"],
                "username": row["username"],
                "role": row["role"]
            }
        finally:
            conn.close()
    
    def get_user(self, user_id: int) -> Optional[Dict[str, Any]]:
        """Look up a user by ID."""
        conn = self._get_conn()
        try:
            row = conn.execute(
                "SELECT id, username, role, created_at, last_login FROM users WHERE id = ?",
                (user_id,)
            ).fetchone()
            return dict(row) if row else None
        finally:
            conn.close()
    
    def user_count(self) -> int:
        """Return total number of registered users."""
        conn = self._get_conn()
        try:
            return conn.execute("SELECT COUNT(*) FROM users").fetchone()[0]
        finally:
            conn.close()


# Singleton
_user_store: Optional[UserStore] = None

def get_user_store() -> UserStore:
    global _user_store
    if _user_store is None:
        _user_store = UserStore()
    return _user_store
