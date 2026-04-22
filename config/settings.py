"""
Application Configuration — Single source of truth for all settings.

PATTERN: Centralized Configuration with Pydantic Validation
WHY: The original codebase had os.getenv() calls scattered across 6 files,
     each with its own hardcoded default value. Changing a default (e.g., timeout)
     meant hunting through every file. This module:
     - Declares every setting ONCE with its type, default, and validation rules
     - Validates on startup (catches bad config before runtime)
     - Provides IDE autocomplete on all settings
     - Loads .env automatically via python-dotenv
HOW TO RECOGNIZE: When you see os.getenv() in more than one file, or the
     same default value duplicated across files, centralize into a Settings class.
"""

from __future__ import annotations

import json
import logging
import os
from pathlib import Path
from typing import List, Optional

from dotenv import load_dotenv
from pydantic import BaseModel, Field, field_validator

# Load .env ONCE at module level — no other file should call load_dotenv().
# PATTERN: Single Entry Point for Environment Loading
# WHY: Calling load_dotenv() in 5 different files creates race conditions
#      and makes it unclear which .env file is loaded. One call, one place.
_project_root = Path(__file__).parent.parent
load_dotenv(_project_root / ".env")


def _parse_cors_origins() -> List[str]:
    """Parse CORS origins from env var (JSON array or comma-separated)."""
    raw = os.getenv("CORS_ORIGINS", "")
    if not raw:
        return ["http://localhost:3000", "http://localhost:8000"]
    try:
        parsed = json.loads(raw)
        if isinstance(parsed, list):
            return [str(item).strip() for item in parsed if item]
    except (json.JSONDecodeError, TypeError):
        # Fall back to comma-separated
        return [origin.strip() for origin in raw.split(",") if origin.strip()]
    return ["http://localhost:3000", "http://localhost:8000"]


class Settings(BaseModel):
    """
    Validated application configuration loaded from environment variables.

    Every setting has a type, a sensible default, and validation constraints.
    The `settings` singleton at module level is the only instance needed.
    """

    # --- LLM Providers ---
    openai_api_key: Optional[str] = Field(
        default=None,
        description="OpenAI API key (GPT-4o, GPT-3.5)",
    )
    openai_model: str = Field(
        default="gpt-4o",
        description="OpenAI model identifier",
    )
    gemini_api_key: Optional[str] = Field(
        default=None,
        description="Google Gemini API key (free tier available)",
    )
    gemini_model: str = Field(
        default="gemini-2.0-flash",
        description="Gemini model identifier",
    )
    anthropic_api_key: Optional[str] = Field(
        default=None,
        description="Anthropic Claude API key",
    )
    anthropic_model: str = Field(
        default="claude-3-5-sonnet-20241022",
        description="Claude model identifier",
    )
    groq_api_key: Optional[str] = Field(
        default=None,
        description="Groq API key (ultra-fast, free tier)",
    )
    groq_model: str = Field(
        default="llama-3.3-70b-versatile",
        description="Groq model identifier",
    )
    ollama_base_url: str = Field(
        default="http://localhost:11434",
        description="Ollama local server URL",
    )
    ollama_model: str = Field(
        default="llama3.2",
        description="Ollama model name",
    )
    llm_fallback_chain: str = Field(
        default="openai,gemini,groq,ollama",
        description="Comma-separated provider fallback order",
    )
    primary_provider: str = Field(
        default="openai",
        description="Primary LLM provider name",
    )

    # --- Browser ---
    browser_headless: bool = Field(
        default=True,
        description="Run browser without visible GUI",
    )
    browser_timeout_ms: int = Field(
        default=30000,
        ge=1000,
        le=120000,
        description="Browser operation timeout in milliseconds",
    )
    screenshot_dir: str = Field(
        default="data/screenshots",
        description="Directory for page screenshots",
    )

    # --- Agent ---
    max_steps: int = Field(
        default=20,
        ge=1,
        le=100,
        description="Maximum agent actions per task",
    )
    step_delay_min: float = Field(
        default=0.5,
        ge=0.0,
        le=10.0,
        description="Minimum delay between actions (seconds)",
    )
    step_delay_max: float = Field(
        default=2.0,
        ge=0.0,
        le=30.0,
        description="Maximum delay between actions (seconds)",
    )
    max_conversation_history: int = Field(
        default=20,
        ge=5,
        le=100,
        description="Max conversation turns to keep in LLM context",
    )

    # --- Storage ---
    data_output_dir: str = Field(
        default="data/outputs",
        description="Directory for extracted data files",
    )

    # --- API ---
    api_host: str = Field(default="0.0.0.0", description="API server bind host")
    api_port: int = Field(
        default=8000, ge=1, le=65535, description="API server bind port"
    )
    cors_origins: List[str] = Field(
        default_factory=lambda: ["http://localhost:3000", "http://localhost:8000"],
        description="Allowed CORS origins",
    )

    # --- Logging ---
    log_level: str = Field(default="INFO", description="Application log level")
    log_dir: str = Field(default="logs", description="Log file directory")

    # --- App Metadata ---
    app_version: str = "1.0.0"
    app_name: str = "AI Web Agent"

    @field_validator("step_delay_max")
    @classmethod
    def delay_max_must_exceed_min(cls, v: float, info) -> float:
        """Ensure max delay is not less than min delay."""
        min_val = info.data.get("step_delay_min", 0.0)
        if v < min_val:
            return min_val
        return v

    @field_validator("log_level")
    @classmethod
    def validate_log_level(cls, v: str) -> str:
        """Normalize and validate log level string."""
        valid = {"DEBUG", "INFO", "WARNING", "ERROR", "CRITICAL"}
        upper = v.upper().strip()
        return upper if upper in valid else "INFO"

    @property
    def has_api_key(self) -> bool:
        """Check if ANY LLM provider has a valid API key or Ollama is available."""
        return bool(
            (self.openai_api_key and self.openai_api_key.strip())
            or (self.gemini_api_key and self.gemini_api_key.strip())
            or (self.anthropic_api_key and self.anthropic_api_key.strip())
            or (self.groq_api_key and self.groq_api_key.strip())
        )

    @property
    def configured_providers(self) -> List[str]:
        """List of provider names that have API keys configured."""
        providers = []
        if self.openai_api_key and self.openai_api_key.strip():
            providers.append("openai")
        if self.gemini_api_key and self.gemini_api_key.strip():
            providers.append("gemini")
        if self.anthropic_api_key and self.anthropic_api_key.strip():
            providers.append("anthropic")
        if self.groq_api_key and self.groq_api_key.strip():
            providers.append("groq")
        providers.append("ollama")  # Always available if server running
        return providers

    @property
    def api_key_hint(self) -> str:
        """Return a safe summary of configured providers."""
        configured = self.configured_providers
        if len(configured) <= 1:  # only ollama
            return "No API keys configured"
        names = [n for n in configured if n != "ollama"]
        return f"Configured: {', '.join(names)}"

    @classmethod
    def from_env(cls) -> "Settings":
        """
        Construct Settings from environment variables.

        This factory method is the ONLY place that reads os.getenv().
        Every other module imports the pre-built `settings` singleton.
        """
        def _int(key: str, default: int) -> int:
            try:
                return int(os.getenv(key, str(default)))
            except (ValueError, TypeError):
                return default

        def _float(key: str, default: float) -> float:
            try:
                return float(os.getenv(key, str(default)))
            except (ValueError, TypeError):
                return default

        return cls(
            # LLM Providers
            openai_api_key=os.getenv("OPENAI_API_KEY") or None,
            openai_model=os.getenv("OPENAI_MODEL", "gpt-4o"),
            gemini_api_key=os.getenv("GEMINI_API_KEY") or None,
            gemini_model=os.getenv("GEMINI_MODEL", "gemini-2.0-flash"),
            anthropic_api_key=os.getenv("ANTHROPIC_API_KEY") or None,
            anthropic_model=os.getenv("ANTHROPIC_MODEL", "claude-3-5-sonnet-20241022"),
            groq_api_key=os.getenv("GROQ_API_KEY") or None,
            groq_model=os.getenv("GROQ_MODEL", "llama-3.3-70b-versatile"),
            ollama_base_url=os.getenv("OLLAMA_BASE_URL", "http://localhost:11434"),
            ollama_model=os.getenv("OLLAMA_MODEL", "llama3.2"),
            llm_fallback_chain=os.getenv("LLM_FALLBACK_CHAIN", "openai,gemini,groq,ollama"),
            primary_provider=os.getenv("PRIMARY_PROVIDER", "openai"),
            # Browser
            browser_headless=os.getenv("BROWSER_HEADLESS", "true").lower() == "true",
            browser_timeout_ms=_int("BROWSER_TIMEOUT", 30000),
            screenshot_dir=os.getenv("SCREENSHOT_DIR", "data/screenshots"),
            # Agent
            max_steps=_int("MAX_STEPS", 20),
            step_delay_min=_float("STEP_DELAY_MIN", 0.5),
            step_delay_max=_float("STEP_DELAY_MAX", 2.0),
            max_conversation_history=_int("MAX_CONVERSATION_HISTORY", 20),
            # Storage
            data_output_dir=os.getenv("DATA_OUTPUT_DIR", "data/outputs"),
            # API
            api_host=os.getenv("API_HOST", "0.0.0.0"),
            api_port=_int("API_PORT", 8000),
            cors_origins=_parse_cors_origins(),
            # Logging
            log_level=os.getenv("LOG_LEVEL", "INFO"),
            log_dir=os.getenv("LOG_DIR", "logs"),
        )


# ─── Module-level Singleton ────────────────────────────────────────
# PATTERN: Module-level Singleton
# WHY: Configuration should be parsed and validated exactly once.
#      Every module that needs config does: `from config import settings`
#      instead of re-reading environment variables independently.
# HOW TO RECOGNIZE: Any expensive-to-create, read-only, globally-needed
#      resource (config, DB connection pool, logger) should be initialized
#      once at module level, not re-created per function call.
settings = Settings.from_env()
