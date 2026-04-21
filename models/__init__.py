"""
Models Package — Centralized type definitions for the entire application.

PATTERN: Types-First Development
WHY: Define all data shapes BEFORE writing implementation code. This ensures
     every module agrees on the structure of data flowing through the system.
     The original code had ad-hoc dicts, duplicate model definitions, and a
     name collision (TaskStatus defined as both Enum and BaseModel).

Usage:
    from models import TaskSubmitRequest, AgentAction, TaskStatus
    from models.actions import parse_action
"""

from .actions import (
    ActionType,
    AgentAction,
    ClickAction,
    DoneAction,
    ExtractAction,
    FailAction,
    NavigateAction,
    ScrollAction,
    ScrollDirection,
    TypeAction,
    parse_action,
)
from .api import (
    ErrorResponse,
    FlowSubmitRequest,
    HealthResponse,
    TaskResultResponse,
    TaskStatusResponse,
    TaskSubmitRequest,
    TaskSubmitResponse,
)
from .domain import (
    OutputFormat,
    PageState,
    StepLog,
    TaskRecord,
    TaskResult,
    TaskStatus,
)

__all__ = [
    # Actions
    "ActionType",
    "AgentAction",
    "ClickAction",
    "DoneAction",
    "ExtractAction",
    "FailAction",
    "NavigateAction",
    "ScrollAction",
    "ScrollDirection",
    "TypeAction",
    "parse_action",
    # API
    "ErrorResponse",
    "FlowSubmitRequest",
    "HealthResponse",
    "TaskResultResponse",
    "TaskStatusResponse",
    "TaskSubmitRequest",
    "TaskSubmitResponse",
    # Domain
    "OutputFormat",
    "PageState",
    "StepLog",
    "TaskRecord",
    "TaskResult",
    "TaskStatus",
]
