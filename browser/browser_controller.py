"""
Browser Controller — Manages browser automation using Playwright.

Handles all browser interactions: navigation, clicking, typing, scrolling, etc.
Simulates human-like behavior with realistic delays and user agents.

KEY FIXES from original:
- CSS selector sanitization now APPLIED (was defined but never called) [C4]
- Uses config.settings instead of os.getenv() [M12/M13]
- Removed redundant load_dotenv() call
- Improved error messages with context
"""

from __future__ import annotations

import asyncio
import logging
import os
import random
import time
from typing import Any, Dict, List, Optional

from playwright.async_api import (
    Browser,
    BrowserContext,
    Page,
    async_playwright,
)

from config import settings
from utils.helpers import retry_async, sanitize_selector

logger = logging.getLogger(__name__)

# ─── Realistic User Agents ──────────────────────────────────────────
# PATTERN: Named Constants at module level
# WHY: User agent strings were already at module level, but now they're
#      clearly labeled. Adding new agents only requires adding to this list.
USER_AGENTS: list[str] = [
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
    "(KHTML, like Gecko) Chrome/125.0.0.0 Safari/537.36",
    "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 "
    "(KHTML, like Gecko) Chrome/125.0.0.0 Safari/537.36",
    "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 "
    "(KHTML, like Gecko) Chrome/124.0.0.0 Safari/537.36",
]

# Browser viewport settings
_VIEWPORT_WIDTH = 1280
_VIEWPORT_HEIGHT = 800
_MAX_ELEMENTS_TO_EXTRACT = 50


class BrowserController:
    """
    Controls a Playwright browser instance for web automation.

    Provides high-level methods for browser interactions with
    built-in human-like delays, error handling, and retry logic.
    """

    def __init__(self) -> None:
        """Initialize browser controller with settings from config."""
        self._playwright: Any = None
        self._browser: Optional[Browser] = None
        self._context: Optional[BrowserContext] = None
        self._page: Optional[Page] = None
        self._headless: bool = settings.browser_headless
        self._timeout: int = settings.browser_timeout_ms
        self._screenshot_dir: str = settings.screenshot_dir

    @property
    def page(self) -> Optional[Page]:
        """The current browser page (for direct access when needed)."""
        return self._page

    async def start(self) -> None:
        """
        Launch the browser with realistic settings.

        Raises:
            RuntimeError: If browser fails to start
        """
        try:
            self._playwright = await async_playwright().start()
            self._browser = await self._playwright.chromium.launch(
                headless=self._headless,
                args=["--no-sandbox", "--disable-dev-shm-usage"],
            )
            self._context = await self._browser.new_context(
                user_agent=random.choice(USER_AGENTS),
                viewport={"width": _VIEWPORT_WIDTH, "height": _VIEWPORT_HEIGHT},
                locale="en-US",
                timezone_id="America/New_York",
            )
            self._page = await self._context.new_page()
            self._page.set_default_timeout(self._timeout)
            logger.info("Browser started (headless=%s)", self._headless)
        except Exception as exc:
            logger.error("Failed to start browser: %s", exc)
            # Clean up partial state
            await self.stop()
            raise RuntimeError(f"Browser failed to start: {exc}") from exc

    async def stop(self) -> None:
        """Close the browser gracefully, cleaning up all resources."""
        try:
            if self._browser:
                await self._browser.close()
            if self._playwright:
                await self._playwright.stop()
            logger.info("Browser stopped")
        except Exception as exc:
            logger.error("Error stopping browser: %s", exc)
        finally:
            self._browser = None
            self._context = None
            self._page = None
            self._playwright = None

    @retry_async(max_attempts=3, delay=1.0)
    async def navigate(self, url: str) -> bool:
        """
        Navigate to a URL with retry logic.

        Args:
            url: URL to navigate to

        Returns:
            True if navigation succeeded, False otherwise
        """
        if not url or not isinstance(url, str):
            logger.error("navigate() called with empty/invalid URL")
            return False

        if not self._page:
            logger.error("Browser not started — call start() first")
            return False

        try:
            await self._page.goto(url, wait_until="domcontentloaded")
            await self._human_pause(0.5, 1.5)
            logger.info("Navigated to: %s", url)
            return True
        except Exception as exc:
            logger.error("Navigation failed to %s: %s", url, exc)
            return False

    @retry_async(max_attempts=3, delay=0.5)
    async def click(self, selector: str) -> bool:
        """
        Click an element with human-like behavior.

        SECURITY FIX: Now sanitizes CSS selector before use [C4].

        Args:
            selector: CSS selector of element to click

        Returns:
            True if click succeeded, False otherwise
        """
        safe_selector = sanitize_selector(selector)
        if not safe_selector:
            logger.warning("Blocked invalid/dangerous selector for click: %.100s", selector)
            return False

        if not self._page:
            logger.error("Browser not started — call start() first")
            return False

        try:
            element = await self._page.wait_for_selector(safe_selector, timeout=5000)
            if element:
                await element.scroll_into_view_if_needed()
                await self._human_pause(0.2, 0.6)
                await element.click()
                await self._human_pause(0.3, 0.8)
                logger.info("Clicked: %s", safe_selector)
                return True
            return False
        except Exception as exc:
            logger.warning("Click failed on '%s': %s", safe_selector, exc)
            return False

    @retry_async(max_attempts=3, delay=0.5)
    async def type_text(
        self,
        selector: str,
        text: str,
        clear_first: bool = True,
    ) -> bool:
        """
        Type text into an input field with human-like character delays.

        Args:
            selector: CSS selector of input field
            text: Text to type
            clear_first: Whether to clear the field before typing

        Returns:
            True if typing succeeded, False otherwise
        """
        safe_selector = sanitize_selector(selector)
        if not safe_selector:
            logger.warning("Blocked invalid/dangerous selector for type: %.100s", selector)
            return False

        if not self._page:
            logger.error("Browser not started — call start() first")
            return False

        if text is None:
            text = ""

        try:
            element = await self._page.wait_for_selector(safe_selector, timeout=5000)
            if element:
                await element.click()
                if clear_first:
                    await element.fill("")
                # Type character by character with random delays for realism
                for char in text:
                    await element.type(char, delay=random.randint(50, 150))
                await self._human_pause(0.2, 0.5)
                logger.info("Typed into '%s': %s", safe_selector, text[:50])
                return True
            return False
        except Exception as exc:
            logger.warning("Type failed on '%s': %s", safe_selector, exc)
            return False

    async def scroll(self, direction: str = "down", amount: int = 300) -> bool:
        """
        Scroll the page in a direction.

        Args:
            direction: "up" or "down"
            amount: Number of pixels to scroll (0-10000)

        Returns:
            True if scrolling succeeded, False otherwise
        """
        if not self._page:
            logger.error("Browser not started — call start() first")
            return False

        # Input validation
        if direction not in ("up", "down"):
            direction = "down"
        amount = max(0, min(10000, amount))

        try:
            scroll_amount = amount if direction == "down" else -amount
            await self._page.evaluate(f"window.scrollBy(0, {int(scroll_amount)})")
            await self._human_pause(0.3, 0.7)
            logger.info("Scrolled %s by %dpx", direction, amount)
            return True
        except Exception as exc:
            logger.warning("Scroll failed: %s", exc)
            return False

    async def get_page_state(self) -> dict[str, Any]:
        """
        Extract comprehensive page state including elements, text, and metadata.

        Returns:
            Dictionary with page URL, title, elements, text summary, and HTML.
            Returns safe defaults on any failure (never raises).
        """
        if not self._page:
            return {
                "url": "unknown",
                "title": "unknown",
                "elements": [],
                "text_summary": "",
                "html": "",
            }

        try:
            url = self._page.url
            title = await self._page.title()
            elements = await self._extract_elements()

            # Get visible text content
            text_content = await self._page.evaluate(
                "document.body ? document.body.innerText : ''"
            )
            text_summary = (text_content or "")[:3000]

            # Get page HTML (limited for token efficiency)
            current_html = await self._page.content()

            return {
                "url": url,
                "title": title,
                "elements": elements,
                "text_summary": text_summary,
                "html": (current_html or "")[:5000],
            }
        except Exception as exc:
            logger.error("Failed to get page state: %s", exc)
            return {
                "url": "unknown",
                "title": "unknown",
                "elements": [],
                "text_summary": "",
                "html": "",
            }

    async def _extract_elements(self) -> List[Dict[str, Any]]:
        """
        Extract all interactive elements from the current page.

        Returns:
            List of element info dicts (tag, text, id, class, selector, etc.)
        """
        if not self._page:
            return []

        try:
            elements = await self._page.evaluate("""() => {
                const elements = [];
                const selectors = ['a', 'button', 'input', 'select', 'textarea', '[onclick]'];

                selectors.forEach(selector => {
                    document.querySelectorAll(selector).forEach((el) => {
                        if (el.offsetParent !== null) {
                            const text = (el.innerText || el.value || el.placeholder || el.getAttribute('aria-label') || '').substring(0, 100);
                            const tag = el.tagName.toLowerCase();
                            const id = el.id || '';
                            const cls = el.className || '';
                            const href = el.href || '';

                            elements.push({
                                tag: tag,
                                text: text,
                                id: id,
                                class: typeof cls === 'string' ? cls : '',
                                href: href,
                                selector: `${tag}${id ? '#' + id : ''}${typeof cls === 'string' && cls ? '.' + cls.split(' ')[0] : ''}`,
                                placeholder: el.placeholder || ''
                            });
                        }
                    });
                });

                return elements;
            }""")

            # Limit to prevent token overflow in LLM context
            limited = elements[:_MAX_ELEMENTS_TO_EXTRACT]
            logger.debug("Extracted %d elements (limited from %d)", len(limited), len(elements))
            return limited

        except Exception as exc:
            logger.warning("Failed to extract elements: %s", exc)
            return []

    async def get_all_matching(self, selector: str) -> List[str]:
        """
        Get text content of all elements matching a CSS selector.

        SECURITY FIX: Sanitizes selector before use in page.evaluate() [C4].

        Args:
            selector: CSS selector

        Returns:
            List of text content from matching elements
        """
        safe_selector = sanitize_selector(selector)
        if not safe_selector:
            logger.warning("Blocked invalid selector for extraction: %.100s", selector)
            return []

        if not self._page:
            return []

        try:
            # Use parameterized evaluation to prevent injection
            items = await self._page.evaluate(
                """(sel) => {
                    return Array.from(document.querySelectorAll(sel))
                        .map(el => el.innerText || el.textContent || el.value || '')
                        .filter(text => text.trim().length > 0);
                }""",
                safe_selector,
            )
            logger.debug("Found %d matches for selector: %s", len(items), safe_selector)
            return items
        except Exception as exc:
            logger.warning("Failed to get matching elements for '%s': %s", safe_selector, exc)
            return []

    async def _human_pause(
        self,
        min_delay: float = 0.2,
        max_delay: float = 1.0,
    ) -> None:
        """
        Simulate human reaction/think time.

        Uses asyncio.sleep (non-blocking) instead of time.sleep.

        Args:
            min_delay: Minimum delay in seconds
            max_delay: Maximum delay in seconds
        """
        delay = random.uniform(min_delay, max_delay)
        await asyncio.sleep(delay)

    async def screenshot(self, filename: Optional[str] = None) -> str:
        """
        Take a screenshot of the current page.

        Args:
            filename: Optional custom filename

        Returns:
            Path to saved screenshot, or empty string on failure
        """
        if not self._page:
            logger.error("Cannot take screenshot — browser not started")
            return ""

        try:
            os.makedirs(self._screenshot_dir, exist_ok=True)
            if not filename:
                filename = f"screenshot_{int(time.time())}.png"

            path = os.path.join(self._screenshot_dir, filename)
            await self._page.screenshot(path=path)
            logger.info("Screenshot saved: %s", path)
            return path
        except Exception as exc:
            logger.error("Failed to take screenshot: %s", exc)
            return ""

    async def execute_javascript(self, script: str) -> Any:
        """
        Execute JavaScript on the current page.

        Args:
            script: JavaScript code to execute

        Returns:
            Result of JavaScript execution, or None on failure
        """
        if not self._page:
            logger.error("Cannot execute JS — browser not started")
            return None

        try:
            return await self._page.evaluate(script)
        except Exception as exc:
            logger.error("JavaScript execution failed: %s", exc)
            return None

    async def wait_for_selector(
        self,
        selector: str,
        timeout: int = 5000,
    ) -> bool:
        """
        Wait for an element to appear on the page.

        Args:
            selector: CSS selector to wait for
            timeout: Timeout in milliseconds

        Returns:
            True if element appeared, False if timeout
        """
        safe_selector = sanitize_selector(selector)
        if not safe_selector or not self._page:
            return False

        try:
            await self._page.wait_for_selector(safe_selector, timeout=timeout)
            return True
        except Exception:
            return False
