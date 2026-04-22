"""
Google Gemini Provider — Gemini 2.0 Flash, 1.5 Pro, 1.5 Flash.
"""

from __future__ import annotations

import logging
from typing import Any, Dict, List

from .base import LLMProvider, LLMResponse, ProviderInfo

logger = logging.getLogger(__name__)


class GeminiProvider(LLMProvider):
    """Google Gemini provider (free tier available)."""

    def __init__(self, api_key: str = "", model: str = "gemini-2.0-flash") -> None:
        self._api_key = api_key
        self._model = model
        self._client: Any = None

        if self._api_key:
            try:
                import google.generativeai as genai
                genai.configure(api_key=self._api_key)
                self._client = genai.GenerativeModel(self._model)
                self._genai = genai
            except ImportError:
                logger.warning("google-generativeai package not installed. Run: pip install google-generativeai")
            except Exception as exc:
                logger.warning("Failed to init Gemini client: %s", exc)

    async def chat(
        self,
        messages: List[Dict[str, str]],
        temperature: float = 0.3,
        max_tokens: int = 800,
    ) -> LLMResponse:
        if not self._client:
            raise RuntimeError("Gemini client not initialized")

        # Convert OpenAI-style messages to Gemini format
        gemini_messages = self._convert_messages(messages)

        generation_config = {
            "temperature": temperature,
            "max_output_tokens": max_tokens,
        }

        response = self._client.generate_content(
            gemini_messages,
            generation_config=generation_config,
        )

        content = response.text or ""
        usage = {}
        if hasattr(response, "usage_metadata") and response.usage_metadata:
            usage = {
                "prompt_tokens": getattr(response.usage_metadata, "prompt_token_count", 0),
                "completion_tokens": getattr(response.usage_metadata, "candidates_token_count", 0),
                "total_tokens": getattr(response.usage_metadata, "total_token_count", 0),
            }

        return LLMResponse(
            content=content,
            model=self._model,
            provider="gemini",
            usage=usage,
            raw=response,
        )

    def _convert_messages(self, messages: List[Dict[str, str]]) -> str:
        """Convert OpenAI-style messages to a single Gemini prompt."""
        parts = []
        for msg in messages:
            role = msg.get("role", "user")
            content = msg.get("content", "")
            if role == "system":
                parts.append(f"System instructions: {content}\n")
            elif role == "assistant":
                parts.append(f"Assistant: {content}\n")
            else:
                parts.append(f"User: {content}\n")
        return "\n".join(parts)

    def is_available(self) -> bool:
        return bool(self._api_key and self._client)

    def info(self) -> ProviderInfo:
        return ProviderInfo(
            name="gemini",
            display_name="Google Gemini",
            models=["gemini-2.0-flash", "gemini-1.5-pro", "gemini-1.5-flash"],
            requires_api_key=True,
            is_free=True,
            website="https://aistudio.google.com/apikey",
            description="Google's Gemini. Free tier with generous limits. Fast and capable.",
        )
