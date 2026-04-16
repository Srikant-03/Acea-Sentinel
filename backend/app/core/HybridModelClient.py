# app/core/HybridModelClient.py
# Cloud-first model client using Groq API with Ollama fallback.
# Previously used Google Gemini; now routes through GroqClient.

import asyncio
import base64
import logging
import time

from app.core.groq_client import GroqClient, get_shared_groq_key_manager, get_model_for_agent
from app.core.model_response import ModelResponse
from app.core.config import settings
from app.core.cache import cache as ai_cache

logger = logging.getLogger(__name__)


class HybridModelClient:
    """
    Core model client: Groq API (primary) with Ollama fallback.

    Provides the same public API as the old Gemini-based client:
    - generate(prompt, json_mode, agent_name) → ModelResponse
    - generate_stream(prompt, json_mode, agent_name) → async generator
    - generate_with_image(prompt, image_base64, ..., agent_name) → str

    The agent_name parameter selects the optimal Groq model from
    the centralized routing table in groq_client.py.
    """

    def __init__(self, key_manager=None):
        # key_manager param kept for backward-compat with callers that pass it;
        # internally we always use the Groq key manager.
        self._groq_client = GroqClient()

    async def generate(
        self,
        prompt: str,
        json_mode: bool = False,
        agent_name: str = "default",
        **kwargs,
    ) -> ModelResponse:
        """
        Send prompt to Groq, auto-rotating keys on rate-limit errors.
        Returns ModelResponse(output: str, thought_signature: str).
        """
        model_name = get_model_for_agent(agent_name)

        # --- Cache check: skip API call entirely on hit ---
        if settings.ENABLE_CACHE:
            try:
                cached = await ai_cache.get(prompt, model_name, json_mode=json_mode)
                if cached:
                    logger.info("HybridModelClient: Cache HIT — skipping API call")
                    return ModelResponse(output=cached, thought_signature="")
            except Exception:
                pass  # Cache failure never blocks generation

        try:
            text_out = await self._groq_client.generate(
                prompt, agent_name=agent_name, json_mode=json_mode
            )

            # --- Cache store: save successful response ---
            if settings.ENABLE_CACHE and text_out:
                try:
                    ttl = settings.CACHE_TTL_HOURS * 3600
                    await ai_cache.set(prompt, model_name, text_out, ttl=ttl, json_mode=json_mode)
                except Exception:
                    pass  # Cache failure never blocks response

            return ModelResponse(output=text_out, thought_signature="")

        except RuntimeError as e:
            if "exhausted" in str(e).lower():
                # All Groq keys exhausted — try Ollama fallback
                return await self._ollama_fallback(prompt, json_mode)
            raise

    async def _ollama_fallback(self, prompt: str, json_mode: bool) -> ModelResponse:
        """Ollama fallback when all Groq keys are exhausted."""
        try:
            from app.core.local_model import OllamaClient
            ollama = OllamaClient()
            if await ollama.is_available():
                logger.info("HybridModelClient: All Groq keys exhausted — falling back to Ollama")
                await ollama.select_best_model()
                ollama_result = await ollama.generate(prompt, json_mode=json_mode)
                return ModelResponse(output=ollama_result, thought_signature="")
        except Exception as ollama_err:
            logger.warning(f"HybridModelClient: Ollama fallback failed: {ollama_err}")

        raise RuntimeError(
            "Failed to generate: all Groq API keys exhausted and Ollama unavailable."
        )

    async def generate_stream(
        self,
        prompt: str,
        json_mode: bool = False,
        agent_name: str = "default",
        **kwargs,
    ):
        """
        Streaming generation — yields text chunks.
        Falls back to non-streaming generate() if streaming fails.
        """
        # ChatGroq supports streaming via astream; try it
        try:
            chat = self._groq_client._build_chat(agent_name, json_mode=json_mode)
            from langchain_core.messages import HumanMessage
            messages = [HumanMessage(content=prompt)]

            async for chunk in chat.astream(messages):
                if chunk.content:
                    yield chunk.content
        except Exception as e:
            logger.warning(
                f"HybridModelClient: Streaming failed ({str(e)[:60]}), falling back to generate()"
            )
            result = await self.generate(prompt, json_mode=json_mode, agent_name=agent_name)
            yield result.output

    async def generate_with_image(
        self,
        prompt: str,
        image_base64: str,
        image_mime_type: str = "image/png",
        agent_name: str = "browser_validator",
        **kwargs,
    ) -> str:
        """
        Send prompt with image to vision-capable Groq model.
        Uses meta-llama/llama-4-scout-17b-16e-instruct.

        Returns:
            String response from the model
        """
        try:
            return await self._groq_client.generate_with_image(
                prompt=prompt,
                image_base64=image_base64,
                image_mime_type=image_mime_type,
                agent_name=agent_name,
            )
        except RuntimeError as e:
            if "exhausted" in str(e).lower():
                logger.warning("HybridModelClient: Vision — all keys exhausted, no fallback for vision")
            raise
