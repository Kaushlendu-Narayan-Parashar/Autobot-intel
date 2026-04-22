"""
Groq Provider — Ultra-fast inference (LLaMA 3, Mixtral, Gemma).
"""

from __future__ import annotations

import logging
from typing import Any, Dict, List

from .base import LLMProvider, LLMResponse, ProviderInfo

logger = logging.getLogger(__name__)


class GroqProvider(LLMProvider):
    """Groq provider — ultra-fast inference with open models."""

    def __init__(self, api_key: str = "", model: str = "llama-3.3-70b-versatile") -> None:
        self._api_key = api_key
        self._model = model
        self._client: Any = None

        if self._api_key:
            try:
                from groq import Groq
                self._client = Groq(api_key=self._api_key)
            except ImportError:
                logger.warning("groq package not installed. Run: pip install groq")
            except Exception as exc:
                logger.warning("Failed to init Groq client: %s", exc)

    async def chat(
        self,
        messages: List[Dict[str, str]],
        temperature: float = 0.3,
        max_tokens: int = 800,
    ) -> LLMResponse:
        if not self._client:
            raise RuntimeError("Groq client not initialized")

        # Groq uses OpenAI-compatible API
        response = self._client.chat.completions.create(
            model=self._model,
            messages=messages,
            temperature=temperature,
            max_tokens=max_tokens,
        )

        content = response.choices[0].message.content or ""
        usage = {}
        if response.usage:
            usage = {
                "prompt_tokens": response.usage.prompt_tokens,
                "completion_tokens": response.usage.completion_tokens,
                "total_tokens": response.usage.total_tokens,
            }

        return LLMResponse(
            content=content,
            model=self._model,
            provider="groq",
            usage=usage,
            finish_reason=response.choices[0].finish_reason or "",
            raw=response,
        )

    def is_available(self) -> bool:
        return bool(self._api_key and self._client)

    def info(self) -> ProviderInfo:
        return ProviderInfo(
            name="groq",
            display_name="Groq",
            models=["llama-3.3-70b-versatile", "mixtral-8x7b-32768", "gemma2-9b-it"],
            requires_api_key=True,
            is_free=True,
            website="https://console.groq.com/keys",
            description="Ultra-fast inference. Free tier. LLaMA 3 70B in <1s response time.",
        )
