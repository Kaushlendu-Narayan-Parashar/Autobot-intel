"""
AI Agent Core — The decision-making engine of the system.

Runs the observe → reason → act loop using any LLM provider via the
FallbackProvider (OpenAI, Gemini, Claude, Groq, Ollama with cascading failover).
Each step: receive page state → ask LLM for action → return typed action.
"""

from __future__ import annotations

import asyncio
import json
import logging
import random
from typing import Any, Optional

from config import settings
from models.actions import AgentAction, parse_action
from utils.helpers import parse_json_safe

logger = logging.getLogger(__name__)

# ─── System Prompt ──────────────────────────────────────────────────
# Extracted as a module-level constant instead of being buried in a method.
# PATTERN: Named Constants
# WHY: Magic strings hidden inside methods are invisible at a glance.
#      A module-level constant is self-documenting and easy to find/modify.

SYSTEM_PROMPT = """You are an autonomous web agent. You control a browser to complete tasks.

At each step you receive:
- The current task/goal
- The current page URL and title
- A list of visible elements on the page (buttons, links, inputs, etc.)
- Any previously extracted data
- Your step number and maximum allowed steps

You must respond with a JSON object describing your next action.

Available actions:
- {"action": "click", "selector": "CSS_SELECTOR", "reason": "why"}
- {"action": "type", "selector": "CSS_SELECTOR", "text": "text to type", "reason": "why"}
- {"action": "scroll", "direction": "down" | "up", "amount": 300, "reason": "why"}
- {"action": "navigate", "url": "https://...", "reason": "why"}
- {"action": "extract", "fields": {"field_name": "CSS_SELECTOR"}, "reason": "why"}
- {"action": "done", "result": {...extracted data...}, "reason": "task complete"}
- {"action": "fail", "reason": "why the task cannot be completed"}

Rules:
1. Respond with valid JSON ONLY. No markdown, no extra text.
2. Be efficient — extract all needed data in one extract action when possible.
3. If a page has pagination, navigate through pages before finishing.
4. Use specific CSS selectors when available (prefer #id over .class).
5. If something fails, try an alternative approach before giving up.
6. When the task is complete, use "done" with all extracted data in "result".
"""

# LLM parameters — extracted as named constants
_LLM_TEMPERATURE = 0.3  # Lower = more deterministic decisions
_LLM_MAX_TOKENS = 800
_LLM_TIMEOUT_SECONDS = 30


class AIAgent:
    """
    AI Agent that makes decisions about browser interactions.

    Uses an LLM to analyze page state and decide the next action
    in an observe → reason → act loop.

    PATTERN: Strategy Pattern (implicit)
    WHY: The agent abstracts the decision-making strategy behind a simple
         interface (decide_action). You could swap the LLM provider
         (OpenAI → Anthropic → local model) by changing this class without
         touching TaskRunner or BrowserController.
    """

    def __init__(
        self,
        api_key: Optional[str] = None,
        model: Optional[str] = None,
        provider_name: Optional[str] = None,
    ) -> None:
        """
        Initialize the AI Agent with multi-LLM fallback.

        Args:
            api_key: Override API key for primary provider
            model: Override model identifier
            provider_name: Force a specific provider (skips fallback)
        """
        from llm import create_provider, create_fallback_chain

        # Build the LLM provider
        if provider_name:
            # Single provider mode
            kwargs = {}
            if api_key:
                kwargs["api_key"] = api_key
            if model:
                kwargs["model"] = model
            self._llm = create_provider(provider_name, **kwargs)
        else:
            # Fallback chain mode
            self._llm = create_fallback_chain()

        # If api_key provided, also try creating an OpenAI provider as override
        if api_key and not provider_name:
            override = create_provider("openai", api_key=api_key, model=model or settings.openai_model)
            if override and override.is_available():
                # Prepend to fallback chain
                if hasattr(self._llm, '_providers'):
                    self._llm._providers.insert(0, override)

        self._has_valid_provider = self._llm is not None and self._llm.is_available()
        self._conversation_history: list[dict[str, str]] = []
        self._step_count: int = 0
        self._max_steps: int = settings.max_steps
        self._max_history: int = settings.max_conversation_history
        self._delay_min: float = settings.step_delay_min
        self._delay_max: float = settings.step_delay_max
        self._last_provider: Optional[str] = None

        logger.info(
            "AIAgent initialized (providers=%s, max_steps=%d)",
            self._llm.display_name if self._llm else "none",
            self._max_steps,
        )

    @property
    def step_count(self) -> int:
        """Current step number in the task."""
        return self._step_count

    @step_count.setter
    def step_count(self, value: int) -> None:
        """Allow setting step count for testing."""
        self._step_count = value

    @property
    def max_steps(self) -> int:
        """Maximum allowed steps per task."""
        return self._max_steps

    @property
    def conversation_history(self) -> list[dict[str, str]]:
        """Current conversation history."""
        return self._conversation_history

    @conversation_history.setter
    def conversation_history(self, value: list[dict[str, str]]) -> None:
        """Allow setting history for testing."""
        self._conversation_history = value

    @property
    def last_provider(self) -> Optional[str]:
        """Name of the last LLM provider that responded."""
        return self._last_provider

    @property
    def llm(self):
        """The underlying LLM provider."""
        return self._llm

    def reset(self) -> None:
        """Reset the agent state between tasks."""
        self._conversation_history.clear()
        self._step_count = 0
        logger.debug("Agent state reset")

    async def _human_delay(self) -> None:
        """
        Simulate human think time between actions.

        PATTERN: async sleep instead of blocking sleep
        WHY: The original used time.sleep() which BLOCKS the entire
             asyncio event loop. In a server handling multiple tasks,
             this freezes ALL concurrent operations. asyncio.sleep()
             yields control back to the event loop.
        HOW TO RECOGNIZE: Any sleep/delay in async code must use
             asyncio.sleep(), never time.sleep().
        """
        delay = random.uniform(self._delay_min, self._delay_max)
        await asyncio.sleep(delay)

    def _trim_history(self) -> None:
        """
        Trim conversation history to prevent token overflow.

        PATTERN: Sliding Window
        WHY: The original appended to history indefinitely. After 20+ steps,
             the context exceeds the LLM token limit and the API call fails.
             Keeping only the most recent N exchanges maintains context
             while staying within limits.
        """
        max_entries = self._max_history * 2  # Each exchange = 2 entries (user + assistant)
        if len(self._conversation_history) > max_entries:
            # Keep the most recent exchanges
            self._conversation_history = self._conversation_history[-max_entries:]
            logger.debug(
                "Trimmed conversation history to %d entries",
                len(self._conversation_history),
            )

    def decide_action(self, task: str, page_state: dict[str, Any]) -> dict[str, Any]:
        """
        Given the current page state, ask the LLM what to do next.

        Args:
            task: Natural language task description
            page_state: Current page state (URL, title, elements, text)

        Returns:
            Action dict with 'action' key and action-specific parameters.
            Always returns a valid action — never raises to the caller.
        """
        # Input validation
        if not task or not isinstance(task, str):
            logger.error("decide_action called with empty/invalid task")
            return {"action": "fail", "reason": "No task description provided"}

        # Check LLM availability
        if not self._llm or not self._llm.is_available():
            logger.error("No LLM provider available")
            return {
                "action": "fail",
                "reason": (
                    "No LLM provider configured. Set at least one API key in .env: "
                    "OPENAI_API_KEY, GEMINI_API_KEY, GROQ_API_KEY, or ANTHROPIC_API_KEY. "
                    "Or run Ollama locally (https://ollama.ai)."
                ),
            }

        self._step_count += 1

        # Step limit check
        if self._step_count > self._max_steps:
            logger.warning("Exceeded maximum steps (%d)", self._max_steps)
            return {
                "action": "fail",
                "reason": f"Exceeded maximum steps ({self._max_steps})",
            }

        # Build the user message with current page context
        user_message = self._build_context_message(task, page_state)
        self._conversation_history.append({"role": "user", "content": user_message})

        # Trim history before sending to LLM
        self._trim_history()

        try:
            import asyncio
            loop = None
            try:
                loop = asyncio.get_running_loop()
            except RuntimeError:
                pass

            messages = [
                {"role": "system", "content": SYSTEM_PROMPT},
                *self._conversation_history,
            ]

            # Use the FallbackProvider (handles retries across providers)
            if loop and loop.is_running():
                # We're in an async context — run synchronously in thread
                import concurrent.futures
                with concurrent.futures.ThreadPoolExecutor() as pool:
                    llm_response = pool.submit(
                        lambda: asyncio.run(self._llm.chat(
                            messages=messages,
                            temperature=_LLM_TEMPERATURE,
                            max_tokens=_LLM_MAX_TOKENS,
                        ))
                    ).result(timeout=60)
            else:
                llm_response = asyncio.run(self._llm.chat(
                    messages=messages,
                    temperature=_LLM_TEMPERATURE,
                    max_tokens=_LLM_MAX_TOKENS,
                ))

            response_text = llm_response.content
            self._last_provider = llm_response.provider
            self._conversation_history.append(
                {"role": "assistant", "content": response_text}
            )

            # Parse the LLM response into a typed action
            action_data = parse_json_safe(response_text, {})
            if not action_data:
                logger.error(
                    "Failed to parse action from LLM response: %.200s",
                    response_text,
                )
                return {"action": "fail", "reason": "Could not parse LLM response as JSON"}

            if "action" not in action_data:
                logger.warning("LLM returned JSON without 'action' key: %s", action_data)
                return {"action": "fail", "reason": "LLM response missing 'action' field"}

            logger.info(
                "Step %d: [%s] decided '%s' — %s",
                self._step_count,
                llm_response.provider,
                action_data.get("action"),
                action_data.get("reason", "")[:100],
            )

            return action_data

        except Exception as exc:
            logger.error("LLM API call failed at step %d: %s", self._step_count, exc)
            return {
                "action": "fail",
                "reason": f"LLM API error: {exc}",
            }

    def _build_context_message(
        self,
        task: str,
        page_state: dict[str, Any],
    ) -> str:
        """
        Build the context message sent to the LLM at each step.

        Args:
            task: Task description
            page_state: Current page state

        Returns:
            Formatted context string
        """
        elements_json = json.dumps(
            page_state.get("elements", [])[:50],  # Limit elements to prevent token overflow
            indent=2,
            default=str,
        )
        extracted_json = json.dumps(
            page_state.get("extracted_data", {}),
            indent=2,
            default=str,
        )
        text_summary = (page_state.get("text_summary", "") or "")[:2000]

        return f"""TASK: {task}

CURRENT STATE:
- URL: {page_state.get('url', 'unknown')}
- Page Title: {page_state.get('title', 'unknown')}
- Step: {self._step_count}/{self._max_steps}

VISIBLE ELEMENTS:
{elements_json}

PAGE TEXT SUMMARY:
{text_summary}

PREVIOUSLY EXTRACTED:
{extracted_json}

What is your next action? Respond with JSON only."""

    def report_result(
        self,
        action_type: str,
        success: bool,
        details: Optional[str] = None,
    ) -> None:
        """
        Report the result of an executed action back to the agent.

        This feedback is added to the conversation history so the LLM
        can learn from successes and failures within the same task.

        Args:
            action_type: Type of action that was executed
            success: Whether the action succeeded
            details: Optional details about the outcome
        """
        status = "succeeded" if success else "failed"
        message = f"Action '{action_type}' {status}."
        if details:
            message += f" Details: {details}"

        self._conversation_history.append({"role": "user", "content": message})
        logger.debug("Reported result: %s", message)
