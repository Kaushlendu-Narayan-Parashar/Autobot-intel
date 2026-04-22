"""
Fallback Provider — Cascading multi-LLM with automatic failover.

PATTERN: Chain of Responsibility
WHY: LLM APIs fail: rate limits, outages, expired keys, network issues.
     Instead of crashing, the FallbackProvider tries the next provider in
     the chain. Users configure a priority list (e.g., Groq → Gemini →
     OpenAI → Ollama) and the system automatically degrades gracefully.
"""

from __future__ import annotations

import logging
from typing import Dict, List, Optional

from config import settings
from .base import LLMProvider, LLMResponse, ProviderInfo

logger = logging.getLogger(__name__)

# Registry of all known providers
_PROVIDER_REGISTRY: Dict[str, type] = {}


def _ensure_registry() -> None:
    """Lazily populate the provider registry."""
    if _PROVIDER_REGISTRY:
        return

    from .openai_provider import OpenAIProvider
    from .gemini_provider import GeminiProvider
    from .anthropic_provider import AnthropicProvider
    from .groq_provider import GroqProvider
    from .ollama_provider import OllamaProvider

    _PROVIDER_REGISTRY.update({
        "openai": OpenAIProvider,
        "gemini": GeminiProvider,
        "anthropic": AnthropicProvider,
        "groq": GroqProvider,
        "ollama": OllamaProvider,
    })


def create_provider(name: str, **kwargs) -> Optional[LLMProvider]:
    """
    Create a single LLM provider by name.

    Args:
        name: Provider name (openai, gemini, anthropic, groq, ollama)
        **kwargs: Override provider-specific settings

    Returns:
        Configured provider instance, or None if unknown name
    """
    _ensure_registry()
    name = name.lower().strip()

    if name not in _PROVIDER_REGISTRY:
        logger.warning("Unknown provider: %s (available: %s)", name, list(_PROVIDER_REGISTRY.keys()))
        return None

    # Resolve settings for this provider
    provider_settings = _get_provider_settings(name)
    provider_settings.update(kwargs)

    try:
        provider = _PROVIDER_REGISTRY[name](**provider_settings)
        logger.info("Created %s provider (available=%s)", name, provider.is_available())
        return provider
    except Exception as exc:
        logger.warning("Failed to create %s provider: %s", name, exc)
        return None


def _get_provider_settings(name: str) -> dict:
    """Get provider-specific settings from config."""
    if name == "openai":
        return {
            "api_key": settings.openai_api_key,
            "model": settings.openai_model,
        }
    elif name == "gemini":
        return {
            "api_key": getattr(settings, "gemini_api_key", ""),
            "model": getattr(settings, "gemini_model", "gemini-2.0-flash"),
        }
    elif name == "anthropic":
        return {
            "api_key": getattr(settings, "anthropic_api_key", ""),
            "model": getattr(settings, "anthropic_model", "claude-3-5-sonnet-20241022"),
        }
    elif name == "groq":
        return {
            "api_key": getattr(settings, "groq_api_key", ""),
            "model": getattr(settings, "groq_model", "llama-3.3-70b-versatile"),
        }
    elif name == "ollama":
        return {
            "base_url": getattr(settings, "ollama_base_url", "http://localhost:11434"),
            "model": getattr(settings, "ollama_model", "llama3.2"),
        }
    return {}


def create_fallback_chain(
    provider_names: Optional[List[str]] = None,
) -> "FallbackProvider":
    """
    Create a FallbackProvider with the configured chain.

    Args:
        provider_names: Explicit order, or None for config default

    Returns:
        FallbackProvider with all available providers
    """
    if provider_names is None:
        chain_str = getattr(settings, "llm_fallback_chain", "openai,gemini,groq,ollama")
        provider_names = [n.strip() for n in chain_str.split(",") if n.strip()]

    providers = []
    for name in provider_names:
        provider = create_provider(name)
        if provider:
            providers.append(provider)

    return FallbackProvider(providers=providers)


class FallbackProvider(LLMProvider):
    """
    Multi-provider LLM with automatic cascading fallback.

    Tries providers in order until one succeeds. Logs which provider
    was used for observability. Skips providers that report not available.

    Example chain: Groq (fast, free) → Gemini (free) → OpenAI (paid) → Ollama (local)
    """

    def __init__(self, providers: Optional[List[LLMProvider]] = None) -> None:
        if providers is None:
            # Auto-create from config
            chain = create_fallback_chain.__wrapped__ if hasattr(create_fallback_chain, '__wrapped__') else None
            self._providers: List[LLMProvider] = []
        else:
            self._providers = providers

        self._last_used_provider: Optional[str] = None
        self._attempt_log: List[dict] = []

        available = [p.name for p in self._providers if p.is_available()]
        all_names = [p.name for p in self._providers]
        logger.info(
            "FallbackProvider initialized: chain=%s, available=%s",
            all_names,
            available,
        )

    @property
    def providers(self) -> List[LLMProvider]:
        """All providers in the chain."""
        return self._providers

    @property
    def available_providers(self) -> List[LLMProvider]:
        """Only providers that are currently available."""
        return [p for p in self._providers if p.is_available()]

    @property
    def last_used_provider(self) -> Optional[str]:
        """Name of the last provider that successfully responded."""
        return self._last_used_provider

    @property
    def attempt_log(self) -> List[dict]:
        """Log of all provider attempts in the last call."""
        return self._attempt_log

    async def chat(
        self,
        messages: List[Dict[str, str]],
        temperature: float = 0.3,
        max_tokens: int = 800,
    ) -> LLMResponse:
        """
        Try each provider in order until one succeeds.

        Skips unavailable providers. Logs each attempt for observability.
        """
        self._attempt_log = []
        errors = []

        for provider in self._providers:
            if not provider.is_available():
                self._attempt_log.append({
                    "provider": provider.name,
                    "status": "skipped",
                    "reason": "not available/configured",
                })
                continue

            try:
                logger.info("Trying provider: %s", provider.name)
                response = await provider.chat(
                    messages=messages,
                    temperature=temperature,
                    max_tokens=max_tokens,
                )
                self._last_used_provider = provider.name
                self._attempt_log.append({
                    "provider": provider.name,
                    "status": "success",
                    "model": response.model,
                })
                logger.info(
                    "Provider %s succeeded (model=%s, tokens=%s)",
                    provider.name,
                    response.model,
                    response.usage.get("total_tokens", "?"),
                )
                return response

            except Exception as exc:
                error_msg = str(exc)[:200]
                errors.append(f"{provider.name}: {error_msg}")
                self._attempt_log.append({
                    "provider": provider.name,
                    "status": "failed",
                    "error": error_msg,
                })
                logger.warning(
                    "Provider %s failed: %s — trying next",
                    provider.name,
                    error_msg,
                )

        # All providers failed
        all_errors = "; ".join(errors) if errors else "No providers available"
        raise RuntimeError(
            f"All LLM providers failed. Configure at least one provider in .env. "
            f"Errors: {all_errors}"
        )

    def is_available(self) -> bool:
        """At least one provider in the chain is available."""
        return any(p.is_available() for p in self._providers)

    def info(self) -> ProviderInfo:
        available = [p.display_name for p in self._providers if p.is_available()]
        return ProviderInfo(
            name="fallback",
            display_name=f"Fallback Chain ({' → '.join(available) or 'none configured'})",
            models=[m for p in self._providers for m in p.info().models],
            requires_api_key=False,
            description="Cascading multi-provider with automatic failover.",
        )

    def get_provider_status(self) -> List[dict]:
        """
        Get status of all providers in the chain.

        Returns list of dicts with name, display_name, available, models, etc.
        Useful for the frontend to show provider health.
        """
        status = []
        for provider in self._providers:
            pinfo = provider.info()
            status.append({
                "name": pinfo.name,
                "display_name": pinfo.display_name,
                "available": provider.is_available(),
                "models": pinfo.models,
                "is_free": pinfo.is_free,
                "is_local": pinfo.is_local,
                "requires_api_key": pinfo.requires_api_key,
                "website": pinfo.website,
                "description": pinfo.description,
            })
        return status
