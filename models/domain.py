"""
Domain Models — Core data structures used across the application.

PATTERN: Pydantic Models replacing raw dicts
WHY: The original code returned bare dicts like {"url": url, "title": title}
     from functions. These dicts had no schema — a missing key caused a runtime
     KeyError deep in a call stack. Pydantic models catch missing/invalid fields
     at construction time and serve as living documentation of data shapes.
HOW TO RECOGNIZE: Any function returning or accepting a dict with known keys
     should use a model instead. If you find yourself writing .get("key", default)
     more than once for the same dict shape, it needs a model.
"""

from __future__ import annotations

from datetime import datetime
from enum import Enum
from typing import Any, Dict, List, Optional

from pydantic import BaseModel, Field


class OutputFormat(str, Enum):
    """Supported output file formats for extracted data."""

    JSON = "json"
    CSV = "csv"
    HTML = "html"


class TaskStatus(str, Enum):
    """
    Lifecycle states of a task.

    NOTE: The original utils/models.py defined TaskStatus as BOTH a str Enum
    AND a BaseModel (line 36 and line 115), causing a silent name collision.
    This version is the corrected, single definition.
    """

    QUEUED = "queued"
    RUNNING = "running"
    SUCCESS = "success"
    FAILED = "failed"
    ERROR = "error"


class PageState(BaseModel):
    """
    Snapshot of a web page's current state.
    Sent to the LLM agent for decision-making.
    """

    url: str = "unknown"
    title: str = "unknown"
    elements: List[Dict[str, Any]] = Field(default_factory=list)
    text_summary: str = ""
    html: str = ""
    extracted_data: Dict[str, Any] = Field(default_factory=dict)


class StepLog(BaseModel):
    """Record of a single agent action step for audit trail."""

    step: int
    action: str
    reason: str = ""
    url: Optional[str] = None
    success: bool = True


class TaskResult(BaseModel):
    """Complete results from executing a task."""

    status: str = TaskStatus.RUNNING.value
    task: str = ""
    run_id: str = ""
    data: Dict[str, Any] = Field(default_factory=dict)
    steps: List[StepLog] = Field(default_factory=list)
    total_steps: int = 0
    output_file: str = ""
    started_at: Optional[str] = None
    completed_at: Optional[str] = None
    error_message: Optional[str] = None


class TaskRecord(BaseModel):
    """
    In-memory record of a submitted task (used by the API layer).

    PATTERN: Separate API-layer record from execution result
    WHY: The API needs to track metadata (submission time, current status)
         independently of the execution engine's result format. This lets
         us add persistence later without changing the TaskRunner.
    """

    task_id: str
    status: TaskStatus = TaskStatus.QUEUED
    task_description: str = ""
    url: str = ""
    output_format: str = "json"
    started_at: str = Field(default_factory=lambda: datetime.now().isoformat())
    completed_at: Optional[str] = None
    result: Optional[TaskResult] = None
    message: str = ""
