"""
Helper Utilities — Reusable functions used across the application.

All functions in this module are pure or near-pure: they take input, return
output, and don't depend on global state or external I/O. This makes them
trivially testable.
"""

from __future__ import annotations

import asyncio
import json
import logging
import re
from functools import wraps
from typing import Any, Callable, Optional
from urllib.parse import urlparse

logger = logging.getLogger(__name__)


# ─── JSON Parsing ───────────────────────────────────────────────────

def parse_json_safe(text: Optional[str], default: Any = None) -> Any:
    """
    Safely parse JSON from text, extracting JSON even if embedded in markdown.

    Handles three common LLM output patterns:
    1. Clean JSON: '{"action": "click", ...}'
    2. Markdown-wrapped: '```json\\n{"action": "click"}\\n```'
    3. Text-wrapped: 'Here is my decision: {"action": "click", ...}'

    Args:
        text: Text that may contain JSON (can be None or empty)
        default: Value to return if parsing fails

    Returns:
        Parsed JSON object, or `default` if all parsing strategies fail
    """
    if not text or not isinstance(text, str):
        return default

    text = text.strip()

    # Strategy 1: Direct parse (fastest path)
    try:
        return json.loads(text)
    except (json.JSONDecodeError, ValueError):
        pass

    # Strategy 2: Extract from markdown code fence
    json_fence_pattern = r"```(?:json)?\s*([\s\S]*?)```"
    match = re.search(json_fence_pattern, text)
    if match:
        try:
            return json.loads(match.group(1).strip())
        except (json.JSONDecodeError, ValueError):
            pass

    # Strategy 3: Find first {...} or [...] block
    for pattern in [r"\{[\s\S]*\}", r"\[[\s\S]*\]"]:
        match = re.search(pattern, text)
        if match:
            try:
                return json.loads(match.group(0))
            except (json.JSONDecodeError, ValueError):
                pass

    logger.warning(
        "Could not parse JSON from text (length=%d): %.200s",
        len(text),
        text,
    )
    return default


# ─── Input Sanitization ─────────────────────────────────────────────

# Characters that should NEVER appear in a CSS selector value
# but are valid in JS injection attempts
_DANGEROUS_PATTERNS = frozenset(["javascript:", "<script", "onload=", "onerror="])

# Valid CSS selector special characters (must not be blocked)
_VALID_CSS_CHARS = frozenset("abcdefghijklmnopqrstuvwxyz"
                              "ABCDEFGHIJKLMNOPQRSTUVWXYZ"
                              "0123456789"
                              " .-_:#[]()>+~*='^$|,\"'@")


def sanitize_selector(selector: Optional[str]) -> str:
    """
    Sanitize a CSS selector to prevent JavaScript injection.

    The original version incorrectly blocked '>' which is a valid CSS
    child combinator (e.g., 'div > p'). This version allows valid CSS
    characters while blocking actual injection patterns.

    PATTERN: Input Sanitization / Allowlist
    WHY: The browser controller interpolates CSS selectors into
         page.evaluate() JavaScript calls. An unsanitized selector like
         "'); alert('xss');//" would execute arbitrary JavaScript.
    HOW TO RECOGNIZE: Any user input that gets interpolated into code
         (SQL, JS, HTML, shell commands) needs sanitization.

    Args:
        selector: Raw CSS selector string

    Returns:
        Sanitized selector, or empty string if dangerous
    """
    if not selector or not isinstance(selector, str):
        return ""

    selector = selector.strip()

    if not selector:
        return ""

    # Check for known dangerous patterns
    selector_lower = selector.lower()
    for pattern in _DANGEROUS_PATTERNS:
        if pattern in selector_lower:
            logger.warning(
                "Blocked potentially dangerous selector: %.100s", selector
            )
            return ""

    # Block selectors containing characters that could break out of
    # JavaScript string interpolation
    # Semicolons, backticks, and control characters are never valid in CSS selectors
    dangerous_chars = ["\n", "\r", "\x00", "\\", ";", "`"]
    if any(char in selector for char in dangerous_chars):
        logger.warning("Blocked selector with dangerous characters: %.100s", selector)
        return ""

    # Block patterns that look like JS injection attempts:
    # - closing quote + paren: ') or ") — attempts to break out of a string
    # - alert(, eval(, Function( — common injection payloads
    js_injection_patterns = ["');", '");', "alert(", "eval(", "Function(", "prompt("]
    for pattern in js_injection_patterns:
        if pattern in selector:
            logger.warning(
                "Blocked JS injection pattern in selector: %.100s", selector
            )
            return ""

    # Length limit to prevent DoS via extremely long selectors
    max_length = 500
    if len(selector) > max_length:
        logger.warning(
            "Selector exceeds max length (%d): %.100s...", max_length, selector
        )
        return ""

    return selector


def sanitize_url(url: Optional[str]) -> str:
    """
    Validate and sanitize a URL, ensuring it uses a safe protocol.

    Args:
        url: Raw URL string

    Returns:
        Sanitized URL, or empty string if invalid/dangerous
    """
    if not url or not isinstance(url, str):
        return ""

    url = url.strip()

    if not url:
        return ""

    # Only allow http and https protocols
    try:
        parsed = urlparse(url)
        if parsed.scheme not in ("http", "https"):
            logger.warning("Blocked URL with non-HTTP scheme: %.100s", url)
            return ""
        if not parsed.netloc:
            logger.warning("Blocked URL with no host: %.100s", url)
            return ""
    except Exception:
        logger.warning("Failed to parse URL: %.100s", url)
        return ""

    return url


# ─── Async Retry Decorator ──────────────────────────────────────────

def retry_async(
    max_attempts: int = 3,
    delay: float = 1.0,
    backoff: float = 2.0,
    exceptions: tuple = (Exception,),
):
    """
    Decorator for retrying async functions with exponential backoff.

    PATTERN: Retry with Exponential Backoff
    WHY: Network calls (browser, API) fail transiently. Instead of crashing
         on the first failure, retry with increasing delays. This is
         standard practice for any I/O-dependent operation.
    HOW TO RECOGNIZE: Any async function that calls an external service
         (HTTP API, database, browser) should have retry logic.

    Args:
        max_attempts: Maximum number of attempts (including initial)
        delay: Initial delay between retries (seconds)
        backoff: Multiplier for delay after each retry
        exceptions: Tuple of exception types to catch and retry

    Returns:
        Decorated async function with retry behavior
    """
    def decorator(func: Callable) -> Callable:
        @wraps(func)
        async def wrapper(*args: Any, **kwargs: Any) -> Any:
            current_delay = delay
            last_exception: Optional[Exception] = None

            for attempt in range(1, max_attempts + 1):
                try:
                    return await func(*args, **kwargs)
                except exceptions as exc:
                    last_exception = exc
                    if attempt >= max_attempts:
                        logger.error(
                            "%s failed after %d attempts: %s",
                            func.__name__,
                            max_attempts,
                            exc,
                        )
                        raise
                    logger.warning(
                        "%s attempt %d/%d failed: %s — retrying in %.1fs",
                        func.__name__,
                        attempt,
                        max_attempts,
                        exc,
                        current_delay,
                    )
                    await asyncio.sleep(current_delay)
                    current_delay *= backoff

            # Should never reach here, but satisfy type checker
            raise last_exception  # type: ignore[misc]

        return wrapper

    return decorator


# ─── Text Utilities ──────────────────────────────────────────────────

def truncate_text(
    text: str,
    max_length: int = 500,
    suffix: str = "...",
) -> str:
    """
    Truncate text to a maximum length, appending a suffix if truncated.

    Args:
        text: Text to truncate
        max_length: Maximum allowed length (must be > len(suffix))
        suffix: String to append when truncated

    Returns:
        Original text if within limit, or truncated text with suffix
    """
    if not text or not isinstance(text, str):
        return ""

    if len(text) <= max_length:
        return text

    # Ensure we don't create a result longer than max_length
    cut_point = max(0, max_length - len(suffix))
    return text[:cut_point] + suffix


def extract_domain(url: str) -> str:
    """
    Extract the domain name from a URL.

    Uses urllib.parse instead of string manipulation for correctness.
    The original version had a bare `except:` clause that silently
    swallowed all exceptions including KeyboardInterrupt.

    Args:
        url: Full URL string

    Returns:
        Domain name (e.g., "example.com"), or "unknown" for invalid URLs
    """
    if not url or not isinstance(url, str):
        return "unknown"

    try:
        parsed = urlparse(url)
        hostname = parsed.hostname or ""
        # Remove www. prefix for cleaner domain names
        if hostname.startswith("www."):
            hostname = hostname[4:]
        return hostname or "unknown"
    except (ValueError, AttributeError):
        # PATTERN: Specific exception types
        # WHY: The original code had `except:` (bare except) which catches
        #      SystemExit, KeyboardInterrupt, and MemoryError — things you
        #      should NEVER silently swallow. Always catch the specific
        #      exceptions you expect.
        return "unknown"
