"""
Anthropic Claude Provider — Claude 3.5 Sonnet, Claude 3 Haiku.
"""

from __future__ import annotations

import logging
from typing import Any, Dict, List

from .base import LLMProvider, LLMResponse, ProviderInfo

logger = logging.getLogger(__name__)


class AnthropicProvider(LLMProvider):
    """Anthropic Claude provider (Claude 3.5 Sonnet, 3 Haiku)."""

    def __init__(self, api_key: str = "", model: str = "claude-3-5-sonnet-20241022") -> None:
        self._api_key = api_key
        self._model = model
        self._client: Any = None

        if self._api_key:
            try:
                from anthropic import Anthropic
                self._client = Anthropic(api_key=self._api_key)
            except ImportError:
                logger.warning("anthropic package not installed. Run: pip install anthropic")
            except Exception as exc:
                logger.warning("Failed to init Anthropic client: %s", exc)

    async def chat(
        self,
        messages: List[Dict[str, str]],
        temperature: float = 0.3,
        max_tokens: int = 800,
    ) -> LLMResponse:
        if not self._client:
            raise RuntimeError("Anthropic client not initialized")

        # Separate system message from conversation
        system_msg = ""
        chat_messages = []
        for msg in messages:
            if msg.get("role") == "system":
                system_msg += msg.get("content", "") + "\n"
            else:
                chat_messages.append({
                    "role": msg.get("role", "user"),
                    "content": msg.get("content", ""),
                })

        # Ensure messages alternate user/assistant
        if not chat_messages or chat_messages[0].get("role") != "user":
            chat_messages.insert(0, {"role": "user", "content": "Begin."})

        response = self._client.messages.create(
            model=self._model,
            max_tokens=max_tokens,
            temperature=temperature,
            system=system_msg.strip() if system_msg else None,
            messages=chat_messages,
        )

        content = ""
        if response.content:
            content = response.content[0].text or ""

        usage = {}
        if response.usage:
            usage = {
                "prompt_tokens": response.usage.input_tokens,
                "completion_tokens": response.usage.output_tokens,
                "total_tokens": response.usage.input_tokens + response.usage.output_tokens,
            }

        return LLMResponse(
            content=content,
            model=self._model,
            provider="anthropic",
            usage=usage,
            finish_reason=response.stop_reason or "",
            raw=response,
        )

    def is_available(self) -> bool:
        return bool(self._api_key and self._client)

    def info(self) -> ProviderInfo:
        return ProviderInfo(
            name="anthropic",
            display_name="Anthropic Claude",
            models=["claude-3-5-sonnet-20241022", "claude-3-haiku-20240307"],
            requires_api_key=True,
            website="https://console.anthropic.com/settings/keys",
            description="Anthropic's Claude. Excellent at following complex instructions.",
        )
