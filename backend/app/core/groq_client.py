# app/core/groq_client.py
# Centralized Groq client with per-agent model routing.
# Replaces the Gemini-based HybridModelClient for all LLM calls.

import asyncio
import base64
import logging
import time
from typing import Dict, List, Optional, Tuple

from langchain_groq import ChatGroq
from langchain_core.messages import HumanMessage, SystemMessage

logger = logging.getLogger(__name__)


# ── Model Routing Table ──────────────────────────────────────────
# Maps agent_name → (model_id, reasoning_effort | None)

AGENT_MODEL_ROUTING: Dict[str, Tuple[str, Optional[str]]] = {
    "virtuoso_generator":   ("moonshotai/kimi-k2-instruct-0905", None),
    "virtuoso_repairer":    ("llama-3.3-70b-versatile", None),
    "diagnostician":        ("openai/gpt-oss-120b", "high"),
    "planner":              ("openai/gpt-oss-120b", "low"),
    "sentinel":             ("qwen/qwen3-32b", None),
    "testing_agent":        ("qwen/qwen3-32b", None),
    "watcher":              ("qwen/qwen3-32b", None),
    "browser_validator":    ("meta-llama/llama-4-scout-17b-16e-instruct", None),
    "architect":            ("llama-3.3-70b-versatile", None),
    "analyzer":             ("llama-3.3-70b-versatile", None),
    "advisor":              ("llama-3.3-70b-versatile", None),
    "documenter":           ("llama-3.3-70b-versatile", None),
    "release":              ("llama-3.3-70b-versatile", None),
    "oracle":               ("llama-3.1-8b-instant", None),
}

DEFAULT_MODEL = ("llama-3.3-70b-versatile", None)


def resolve_model(agent_name: str) -> Tuple[str, Optional[str]]:
    """Resolve the Groq model and reasoning_effort for a given agent."""
    return AGENT_MODEL_ROUTING.get(agent_name, DEFAULT_MODEL)


def get_model_for_agent(agent_name: str) -> str:
    """Return just the model ID string for an agent."""
    model_id, _ = resolve_model(agent_name)
    return model_id


# ── Transient Error Detection (reused from old client) ───────────
_TRANSIENT_PATTERNS = [
    "rate_limit", "429", "500", "502", "503", "504",
    "ConnectionError", "ConnectionReset", "TimeoutError",
    "ServerDisconnectedError", "UNAVAILABLE", "INTERNAL",
    "overloaded",
]


def _is_transient(exc: Exception) -> bool:
    err_str = str(exc)
    status_code = getattr(exc, "status_code", 0)
    if status_code in (429, 500, 502, 503, 504):
        return True
    return any(p.lower() in err_str.lower() for p in _TRANSIENT_PATTERNS)


def _is_quota_error(exc: Exception) -> bool:
    err_str = str(exc).lower()
    return "rate_limit" in err_str or "429" in err_str or getattr(exc, "status_code", 0) == 429


class GroqKeyManager:
    """Simple round-robin key manager for Groq API keys."""

    def __init__(self, keys: Optional[List[str]] = None):
        if keys is None:
            from app.core.config import settings
            keys = settings.groq_api_keys_list

        self.keys = keys or []
        self.index = 0
        self.exhausted: set = set()

    def get_key(self) -> str:
        if not self.keys:
            raise RuntimeError("No Groq API keys available.")
        if len(self.exhausted) >= len(self.keys):
            raise RuntimeError("All Groq API keys exhausted.")

        key = self.keys[self.index]
        if key in self.exhausted:
            self.rotate_key()
            key = self.keys[self.index]
        return key

    def rotate_key(self) -> None:
        if not self.keys:
            raise RuntimeError("No keys to rotate.")
        n = len(self.keys)
        for _ in range(n):
            self.index = (self.index + 1) % n
            if self.keys[self.index] not in self.exhausted:
                return
        raise RuntimeError("All Groq API keys exhausted.")

    def mark_exhausted(self, key: str) -> None:
        self.exhausted.add(key)


# ── Singleton ─────────────────────────────────────────────────────
_shared_groq_key_manager: Optional[GroqKeyManager] = None


def get_shared_groq_key_manager() -> GroqKeyManager:
    global _shared_groq_key_manager
    if _shared_groq_key_manager is None:
        from app.core.config import settings
        _shared_groq_key_manager = GroqKeyManager(settings.groq_api_keys_list)
    return _shared_groq_key_manager


class GroqClient:
    """
    Core Groq client wrapping langchain-groq's ChatGroq.

    Features:
    - Per-agent model routing via AGENT_MODEL_ROUTING
    - API key rotation on quota errors
    - Exponential backoff on transient errors
    - JSON mode support
    - Vision support (Llama 4 Scout)
    """

    def __init__(self, key_manager: Optional[GroqKeyManager] = None):
        self.key_manager = key_manager or get_shared_groq_key_manager()

    def _build_chat(self, agent_name: str, json_mode: bool = False) -> ChatGroq:
        """Build a ChatGroq instance configured for the given agent."""
        model_id, reasoning_effort = resolve_model(agent_name)
        api_key = self.key_manager.get_key()

        from app.core.config import settings
        timeout = settings.GEMINI_TIMEOUT_SECONDS  # reuse existing timeout setting

        kwargs = {
            "model": model_id,
            "api_key": api_key,
            "temperature": 0,
            "max_tokens": None,
            "timeout": timeout,
            "max_retries": 0,  # we handle retries ourselves
        }

        # Apply reasoning_effort explicitly
        if reasoning_effort:
            kwargs["reasoning_effort"] = reasoning_effort

        # JSON mode
        if json_mode:
            kwargs["model_kwargs"] = kwargs.get("model_kwargs", {})
            kwargs["model_kwargs"]["response_format"] = {"type": "json_object"}

        return ChatGroq(**kwargs)

    async def generate(
        self,
        prompt: str,
        agent_name: str = "default",
        json_mode: bool = False,
    ) -> str:
        """
        Generate text using the Groq model assigned to the given agent.
        Includes key rotation and exponential backoff.

        Returns:
            str: Generated text
        """
        keys = self.key_manager.keys or []
        max_retries = max(len(keys) + 2, 5)
        base_delay = 1.0
        max_delay = 30.0

        last_error = None
        for attempt in range(max_retries):
            try:
                chat = self._build_chat(agent_name, json_mode=json_mode)
                messages = [HumanMessage(content=prompt)]

                from app.core.config import settings
                response = await asyncio.wait_for(
                    chat.ainvoke(messages),
                    timeout=settings.GEMINI_TIMEOUT_SECONDS or 120,
                )

                text_out = response.content
                return text_out

            except asyncio.TimeoutError:
                last_error = TimeoutError(
                    f"Groq API timed out (attempt {attempt + 1}/{max_retries})"
                )
                logger.warning(f"GroqClient: Timeout on attempt {attempt + 1}/{max_retries}")
                delay = min(base_delay * (2 ** attempt), max_delay)
                await asyncio.sleep(delay)
                continue

            except Exception as e:
                last_error = e

                if _is_quota_error(e):
                    exhausted_key = self.key_manager.keys[self.key_manager.index]
                    self.key_manager.mark_exhausted(exhausted_key)
                    try:
                        self.key_manager.rotate_key()
                        logger.info(
                            f"GroqClient: Key rotated after quota error (attempt {attempt + 1})"
                        )
                        continue
                    except RuntimeError:
                        raise RuntimeError("All Groq API keys exhausted; generation failed.")

                elif _is_transient(e):
                    delay = min(base_delay * (2 ** attempt), max_delay)
                    logger.warning(
                        f"GroqClient: Transient error on attempt {attempt + 1}/{max_retries}: "
                        f"{str(e)[:80]}. Retrying in {delay:.1f}s..."
                    )
                    await asyncio.sleep(delay)
                    continue

                else:
                    raise

        raise RuntimeError(
            f"GroqClient: Failed after {max_retries} attempts. Last error: {last_error}"
        )

    async def generate_with_image(
        self,
        prompt: str,
        image_base64: str,
        image_mime_type: str = "image/png",
        agent_name: str = "browser_validator",
    ) -> str:
        """
        Generate text with an image using the vision-capable Groq model.
        Uses meta-llama/llama-4-scout-17b-16e-instruct.
        """
        keys = self.key_manager.keys or []
        max_retries = max(len(keys) + 2, 5)
        base_delay = 1.0
        max_delay = 30.0

        last_error = None
        for attempt in range(max_retries):
            try:
                chat = self._build_chat(agent_name, json_mode=False)

                # Build multimodal message with image
                message = HumanMessage(
                    content=[
                        {"type": "text", "text": prompt},
                        {
                            "type": "image_url",
                            "image_url": {
                                "url": f"data:{image_mime_type};base64,{image_base64}",
                            },
                        },
                    ]
                )

                from app.core.config import settings
                response = await asyncio.wait_for(
                    chat.ainvoke([message]),
                    timeout=settings.GEMINI_TIMEOUT_SECONDS,
                )

                return response.content

            except asyncio.TimeoutError:
                last_error = TimeoutError(
                    f"Vision API timed out (attempt {attempt + 1}/{max_retries})"
                )
                logger.warning(
                    f"GroqClient: Vision timeout on attempt {attempt + 1}/{max_retries}"
                )
                delay = min(base_delay * (2 ** attempt), max_delay)
                await asyncio.sleep(delay)
                continue

            except Exception as e:
                last_error = e

                if _is_quota_error(e):
                    exhausted_key = self.key_manager.keys[self.key_manager.index]
                    self.key_manager.mark_exhausted(exhausted_key)
                    try:
                        self.key_manager.rotate_key()
                        logger.info(
                            f"GroqClient: Vision key rotated (attempt {attempt + 1})"
                        )
                        continue
                    except RuntimeError:
                        raise RuntimeError(
                            "All Groq API keys exhausted; vision generation failed."
                        )

                elif _is_transient(e):
                    delay = min(base_delay * (2 ** attempt), max_delay)
                    logger.warning(
                        f"GroqClient: Vision transient error on attempt {attempt + 1}: "
                        f"{str(e)[:80]}. Retrying in {delay:.1f}s..."
                    )
                    await asyncio.sleep(delay)
                    continue

                else:
                    raise

        raise RuntimeError(
            f"GroqClient: Vision failed after {max_retries} attempts. Last error: {last_error}"
        )
