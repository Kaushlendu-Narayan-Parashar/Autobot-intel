"""
LLM Provider Base — Abstract interface for all LLM providers.

PATTERN: Strategy + Abstract Factory
WHY: Different LLM providers have different APIs, auth methods, and models.
     This abstract base provides a uniform interface so the agent doesn't
     need to know which provider it's talking to. Adding a new provider
     (e.g., Mistral, Cohere) requires implementing one class — no other
     code changes needed.
"""

from __future__ import annotations

import logging
from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from typing import Any, Dict, List, Optional

logger = logging.getLogger(__name__)


@dataclass
class LLMResponse:
    """Standardized response from any LLM provider."""
    content: str
    model: str
    provider: str
    usage: Dict[str, int] = field(default_factory=dict)
    finish_reason: str = ""
    raw: Any = None  # Provider-specific raw response


@dataclass
class ProviderInfo:
    """Metadata about a provider's capabilities."""
    name: str
    display_name: str
    models: List[str]
    requires_api_key: bool
    is_local: bool = False
    is_free: bool = False
    website: str = ""
    description: str = ""


class LLMProvider(ABC):
    """
    Abstract base class for LLM providers.

    Every provider must implement:
    - chat(): Send messages and get a response
    - is_available(): Check if the provider is configured and reachable
    - info(): Return provider metadata

    The interface is deliberately minimal — one method for inference,
    one for health checking, one for metadata. This makes it trivial
    to add new providers.
    """

    @abstractmethod
    async def chat(
        self,
        messages: List[Dict[str, str]],
        temperature: float = 0.3,
        max_tokens: int = 800,
    ) -> LLMResponse:
        """
        Send a chat completion request.

        Args:
            messages: List of {"role": "...", "content": "..."} dicts
            temperature: Sampling temperature (0.0–2.0)
            max_tokens: Maximum response tokens

        Returns:
            LLMResponse with the model's output

        Raises:
            Exception on API/network failures (caught by FallbackProvider)
        """
        ...

    @abstractmethod
    def is_available(self) -> bool:
        """
        Check if this provider is configured and likely to work.

        This is a cheap local check (API key present, endpoint reachable),
        NOT a full API call. Used by FallbackProvider to skip unconfigured
        providers without wasting time on doomed requests.

        Returns:
            True if the provider appears configured, False otherwise
        """
        ...

    @abstractmethod
    def info(self) -> ProviderInfo:
        """
        Return metadata about this provider.

        Returns:
            ProviderInfo with name, models, capabilities
        """
        ...

    @property
    def name(self) -> str:
        """Short name for logging."""
        return self.info().name

    @property
    def display_name(self) -> str:
        """Human-friendly name."""
        return self.info().display_name
