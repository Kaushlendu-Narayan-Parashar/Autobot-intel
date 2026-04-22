"""
Ollama Provider — Local models (no API key, no cost, full privacy).
"""

from __future__ import annotations

import logging
from typing import Any, Dict, List

import httpx

from .base import LLMProvider, LLMResponse, ProviderInfo

logger = logging.getLogger(__name__)


class OllamaProvider(LLMProvider):
    """Ollama provider — local model inference. No API key needed."""

    def __init__(
        self,
        base_url: str = "http://localhost:11434",
        model: str = "llama3.2",
    ) -> None:
        self._base_url = base_url.rstrip("/")
        self._model = model

    async def chat(
        self,
        messages: List[Dict[str, str]],
        temperature: float = 0.3,
        max_tokens: int = 800,
    ) -> LLMResponse:
        url = f"{self._base_url}/api/chat"
        payload = {
            "model": self._model,
            "messages": messages,
            "stream": False,
            "options": {
                "temperature": temperature,
                "num_predict": max_tokens,
            },
        }

        async with httpx.AsyncClient(timeout=120) as client:
            response = await client.post(url, json=payload)
            response.raise_for_status()
            data = response.json()

        content = data.get("message", {}).get("content", "")
        usage = {}
        if "eval_count" in data:
            usage = {
                "prompt_tokens": data.get("prompt_eval_count", 0),
                "completion_tokens": data.get("eval_count", 0),
                "total_tokens": data.get("prompt_eval_count", 0) + data.get("eval_count", 0),
            }

        return LLMResponse(
            content=content,
            model=self._model,
            provider="ollama",
            usage=usage,
            raw=data,
        )

    def is_available(self) -> bool:
        """Check if Ollama server is running (cached for 30s)."""
        import time
        now = time.time()
        if hasattr(self, '_avail_cache') and (now - self._avail_cache_time) < 30:
            return self._avail_cache
        try:
            import httpx as httpx_sync
            response = httpx_sync.get(f"{self._base_url}/api/tags", timeout=0.5)
            self._avail_cache = response.status_code == 200
        except Exception:
            self._avail_cache = False
        self._avail_cache_time = now
        return self._avail_cache

    def info(self) -> ProviderInfo:
        return ProviderInfo(
            name="ollama",
            display_name="Ollama (Local)",
            models=["llama3.2", "mistral", "codellama", "gemma2", "phi3"],
            requires_api_key=False,
            is_local=True,
            is_free=True,
            website="https://ollama.ai",
            description="Run models locally. Free, private, no API key. Requires Ollama installed.",
        )
