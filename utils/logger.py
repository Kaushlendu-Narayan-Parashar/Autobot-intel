"""
Logger Configuration — Centralized, structured logging for the entire application.

PATTERN: Centralized Logger Factory
WHY: The original code had logging.basicConfig() in api/main.py AND a separate
     setup_logging() function in utils/logger.py — two competing configurations.
     This module is the single source for all logging setup. Every module does:
         from utils.logging_config import get_logger
         logger = get_logger(__name__)
HOW TO RECOGNIZE: When you see logging.basicConfig() or logging.getLogger()
     configured differently in multiple files, centralize into one factory.
"""

from __future__ import annotations

import logging
import logging.handlers
import sys
from pathlib import Path

from config import settings

# Track whether root logging has been configured
_logging_configured = False


def setup_logging(
    name: str = "root",
    level: int | None = None,
) -> logging.Logger:
    """
    Set up a named logger with console and rotating file handlers.

    This function is idempotent — calling it multiple times with the same
    name returns the same configured logger without adding duplicate handlers.

    Args:
        name: Logger name (typically __name__ of the calling module)
        level: Override log level (default: from settings.log_level)

    Returns:
        Configured logger instance
    """
    global _logging_configured

    # Resolve log level from config if not explicitly provided
    if level is None:
        level = getattr(logging, settings.log_level, logging.INFO)

    # Configure the root logger once (sets baseline for all loggers)
    if not _logging_configured:
        _configure_root_logger(level)
        _logging_configured = True

    # Get or create the named logger
    logger = logging.getLogger(name)
    logger.setLevel(level)

    # Only add handlers if this specific logger has none yet
    # (prevents duplicate handlers on repeated calls)
    if not logger.handlers:
        _add_handlers(logger, name, level)

    return logger


def get_logger(name: str) -> logging.Logger:
    """
    Get a configured logger for a module.

    Convenience function — equivalent to setup_logging(name) but reads better:
        logger = get_logger(__name__)

    Args:
        name: Logger name (typically __name__)

    Returns:
        Configured logger instance
    """
    return setup_logging(name)


def _configure_root_logger(level: int) -> None:
    """Configure the root logger to set baseline for all loggers."""
    root_logger = logging.getLogger()
    root_logger.setLevel(level)

    # Prevent duplicate handlers on the root logger
    root_logger.handlers.clear()

    # Minimal console handler on root (modules add their own file handlers)
    formatter = _create_formatter()
    console = logging.StreamHandler(sys.stderr)
    console.setLevel(level)
    console.setFormatter(formatter)
    root_logger.addHandler(console)


def _add_handlers(logger: logging.Logger, name: str, level: int) -> None:
    """Add console and file handlers to a logger."""
    formatter = _create_formatter()

    # Console handler
    console_handler = logging.StreamHandler(sys.stderr)
    console_handler.setLevel(level)
    console_handler.setFormatter(formatter)
    logger.addHandler(console_handler)

    # Rotating file handler (10 MB max, keep 5 backups)
    log_dir = Path(settings.log_dir)
    log_dir.mkdir(parents=True, exist_ok=True)

    # Sanitize the log filename from the module name
    safe_name = name.replace(".", "_").replace("/", "_").replace("\\", "_")
    log_file = log_dir / f"{safe_name}.log"

    try:
        file_handler = logging.handlers.RotatingFileHandler(
            log_file,
            maxBytes=10_000_000,  # 10 MB
            backupCount=5,
            encoding="utf-8",
        )
        file_handler.setLevel(level)
        file_handler.setFormatter(formatter)
        logger.addHandler(file_handler)
    except (OSError, PermissionError) as exc:
        # If we can't write to the log file, don't crash — just warn
        logger.warning("Cannot create log file %s: %s", log_file, exc)

    # Prevent log messages from propagating to the root logger
    # (avoids duplicate console output)
    logger.propagate = False


def _create_formatter() -> logging.Formatter:
    """Create a consistent log formatter with timestamp and context."""
    return logging.Formatter(
        fmt="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
        datefmt="%Y-%m-%d %H:%M:%S",
    )
