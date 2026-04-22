"""
LLM Provider Package — Multi-provider AI with automatic fallback.

Supports: OpenAI, Google Gemini, Anthropic Claude, Groq, Ollama (local).
Provides a FallbackProvider that cascades through providers until one succeeds.

Usage:
    from llm import create_provider, FallbackProvider

    # Single provider
    provider = create_provider("openai")

    # Fallback chain (tries each in order)
    provider = FallbackProvider()  # Uses config-defined chain
"""

from .base import LLMProvider, LLMResponse, ProviderInfo
from .fallback import FallbackProvider, create_provider, create_fallback_chain

__all__ = [
    "LLMProvider",
    "LLMResponse",
    "ProviderInfo",
    "FallbackProvider",
    "create_provider",
    "create_fallback_chain",
]
