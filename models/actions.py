"""
Agent Action Models — Type-safe definitions for all browser actions.

PATTERN: Discriminated Union (Tagged Union) with Pydantic
WHY: The original code passed raw dicts like {"action": "click", "selector": "..."}
     with no validation. A typo in "action" or missing "selector" would cause a
     runtime crash deep in the browser controller. Now each action type is a
     validated Pydantic model — invalid actions fail at construction, not execution.
HOW TO RECOGNIZE: When you have a dict with a "type" or "kind" field and
     different required fields depending on the type, model each variant as
     its own class inheriting from a common base.
"""

from __future__ import annotations

import logging
from enum import Enum
from typing import Any, Dict, Optional

from pydantic import BaseModel, Field

logger = logging.getLogger(__name__)


class ActionType(str, Enum):
    """All possible agent actions the LLM can decide to take."""

    NAVIGATE = "navigate"
    CLICK = "click"
    TYPE = "type"
    SCROLL = "scroll"
    EXTRACT = "extract"
    DONE = "done"
    FAIL = "fail"


class ScrollDirection(str, Enum):
    """Valid scroll directions."""

    UP = "up"
    DOWN = "down"


class AgentAction(BaseModel):
    """
    Base model for all agent actions.
    Every action has a type and a reason explaining the AI's decision.
    """

    action: str
    reason: str = ""

    model_config = {"extra": "allow"}


class NavigateAction(AgentAction):
    """Navigate the browser to a specific URL."""

    action: str = ActionType.NAVIGATE.value
    url: str = Field(..., min_length=1, description="Target URL")


class ClickAction(AgentAction):
    """Click a page element identified by CSS selector."""

    action: str = ActionType.CLICK.value
    selector: str = Field(..., min_length=1, description="CSS selector of element")


class TypeAction(AgentAction):
    """Type text into an input field."""

    action: str = ActionType.TYPE.value
    selector: str = Field(..., min_length=1, description="CSS selector of input")
    text: str = Field(default="", description="Text to type")


class ScrollAction(AgentAction):
    """Scroll the page in a direction by a pixel amount."""

    action: str = ActionType.SCROLL.value
    direction: str = ScrollDirection.DOWN.value
    amount: int = Field(default=300, ge=0, le=10000, description="Pixels to scroll")


class ExtractAction(AgentAction):
    """Extract data from the page using CSS selectors."""

    action: str = ActionType.EXTRACT.value
    fields: Dict[str, str] = Field(
        default_factory=dict,
        description="Map of field_name → CSS selector",
    )


class DoneAction(AgentAction):
    """Signal that the task is complete with results."""

    action: str = ActionType.DONE.value
    result: Dict[str, Any] = Field(default_factory=dict)


class FailAction(AgentAction):
    """Signal that the task cannot be completed."""

    action: str = ActionType.FAIL.value
    reason: str = Field(default="Unknown failure", min_length=1)


# ─── Action Type → Model Class mapping ────────────────────────────
_ACTION_MAP: Dict[str, type] = {
    ActionType.NAVIGATE.value: NavigateAction,
    ActionType.CLICK.value: ClickAction,
    ActionType.TYPE.value: TypeAction,
    ActionType.SCROLL.value: ScrollAction,
    ActionType.EXTRACT.value: ExtractAction,
    ActionType.DONE.value: DoneAction,
    ActionType.FAIL.value: FailAction,
}


def parse_action(data: Optional[dict]) -> AgentAction:
    """
    Parse a raw dict (typically from LLM output) into a typed action model.

    PATTERN: Factory Function
    WHY: Centralizes the logic for determining which action model to construct.
         Adding a new action type requires only: (1) new class, (2) new map entry.
         The original code had a long if/elif chain in task_runner.py that would
         need updating in two places for every new action.
    HOW TO RECOGNIZE: When you have a constructor that varies based on input data,
         extract the selection logic into a factory.

    Args:
        data: Raw dict from LLM JSON response

    Returns:
        Typed AgentAction subclass instance, or FailAction on parse error
    """
    if not data or not isinstance(data, dict):
        logger.warning("Received empty or non-dict action data: %s", data)
        return FailAction(reason="Empty or invalid action data received from LLM")

    action_type = data.get("action", "")
    model_class = _ACTION_MAP.get(action_type, None)

    if model_class is None:
        logger.warning("Unknown action type '%s' in data: %s", action_type, data)
        return FailAction(reason=f"Unknown action type: {action_type}")

    try:
        return model_class(**data)
    except Exception as exc:
        logger.error(
            "Failed to parse action type '%s': %s (data: %s)",
            action_type,
            exc,
            data,
        )
        return FailAction(reason=f"Invalid {action_type} action format: {exc}")
