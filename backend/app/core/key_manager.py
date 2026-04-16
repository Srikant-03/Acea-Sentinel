# app/core/key_manager.py
# Generic API key manager with round-robin rotation and exhaustion tracking.
# Previously tied to google.genai GeminiClient; now provider-agnostic.

from typing import List, Optional, Set
import os


class KeyManager:
    """
    Provider-agnostic API key manager.
    
    Tracks a list of API keys, rotates through them round-robin,
    and marks exhausted keys so they are skipped.
    """

    def __init__(self, keys: Optional[List[str]] = None):
        if keys is None:
            from app.core.config import settings
            keys = settings.groq_api_keys_list

        if not keys:
            print("Warning: KeyManager initialized with no keys.")

        self.keys = keys or []
        self.index = 0
        self.exhausted: Set[str] = set()

    def get_key(self) -> str:
        """Return the current API key string."""
        if not self.keys:
            raise RuntimeError("No API keys available in KeyManager.")

        if len(self.exhausted) >= len(self.keys):
            raise RuntimeError("All API keys have been exhausted.")

        key = self.keys[self.index]

        # If current key is exhausted, try to rotate immediately
        if key in self.exhausted:
            self.rotate_key()
            key = self.keys[self.index]

        return key

    # Backward-compat alias: old code called get_client() to get a GeminiClient.
    # Now returns the key string; callers that still call get_client() will get
    # a string which is fine for basic key-management purposes.
    def get_client(self):
        """Backward-compat: returns the current API key string."""
        return self.get_key()

    def rotate_key(self) -> None:
        """Advance index to the next non-exhausted key (wrap-around)."""
        if not self.keys:
            raise RuntimeError("No keys to rotate.")

        n = len(self.keys)
        for _ in range(n):
            self.index = (self.index + 1) % n
            if self.keys[self.index] not in self.exhausted:
                return

        raise RuntimeError("All API keys have been exhausted.")

    def mark_exhausted(self, key: str) -> None:
        """Mark a key as exhausted (e.g. after a quota error)."""
        self.exhausted.add(key)


# ── Singleton shared KeyManager ──────────────────────────────────
_shared_key_manager: Optional[KeyManager] = None


def get_shared_key_manager() -> KeyManager:
    """
    Return the process-wide shared KeyManager singleton.

    Creates it on first call using settings.groq_api_keys_list.
    All agents share the same instance so that exhausted keys
    are tracked globally — no wasted retry cycles.
    """
    global _shared_key_manager
    if _shared_key_manager is None:
        from app.core.config import settings
        _shared_key_manager = KeyManager(settings.groq_api_keys_list)
    return _shared_key_manager
