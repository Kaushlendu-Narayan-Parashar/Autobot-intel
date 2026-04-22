"""
OpenAI Provider — GPT-4o, GPT-4, GPT-3.5-turbo.
"""

from __future__ import annotations

import logging
from typing import Any, Dict, List

from .base import LLMProvider, LLMResponse, ProviderInfo

logger = logging.getLogger(__name__)


class OpenAIProvider(LLMProvider):
    """OpenAI GPT provider (GPT-4o, GPT-4, GPT-3.5-turbo)."""

    def __init__(self, api_key: str = "", model: str = "gpt-4o") -> None:
        self._api_key = api_key
        self._model = model
        self._client: Any = None

        if self._api_key:
            try:
                from openai import OpenAI
                self._client = OpenAI(api_key=self._api_key)
            except ImportError:
                logger.warning("openai package not installed")
            except Exception as exc:
                logger.warning("Failed to init OpenAI client: %s", exc)

    async def chat(
        self,
        messages: List[Dict[str, str]],
        temperature: float = 0.3,
        max_tokens: int = 800,
    ) -> LLMResponse:
        if not self._client:
            raise RuntimeError("OpenAI client not initialized")

        response = self._client.chat.completions.create(
            model=self._model,
            messages=messages,
            temperature=temperature,
            max_tokens=max_tokens,
            timeout=30,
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
            provider="openai",
            usage=usage,
            finish_reason=response.choices[0].finish_reason or "",
            raw=response,
        )

    def is_available(self) -> bool:
        return bool(self._api_key and self._client)

    def info(self) -> ProviderInfo:
        return ProviderInfo(
            name="openai",
            display_name="OpenAI",
            models=["gpt-4o", "gpt-4o-mini", "gpt-4-turbo", "gpt-3.5-turbo"],
            requires_api_key=True,
            website="https://platform.openai.com/api-keys",
            description="Most capable models. GPT-4o recommended for complex tasks.",
        )
