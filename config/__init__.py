"""
Config Package — Single source of truth for application settings.

Import the singleton `settings` object anywhere in the codebase:
    from config import settings
"""

from .settings import Settings, settings

__all__ = ["Settings", "settings"]
