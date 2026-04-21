"""
API Models — Request and response schemas for the REST API.

PATTERN: Separate API schemas from domain models
WHY: API contracts should remain stable even when internal data structures
     evolve. By defining explicit request/response models, we:
     - Decouple the public API surface from internal representations
     - Generate accurate OpenAPI/Swagger documentation automatically
     - Validate user input with clear error messages before processing
     The original code defined inline models in api/main.py and accepted
     API keys in the request body (a security anti-pattern).
HOW TO RECOGNIZE: Every API endpoint should have its own Request and Response
     model, even if they look similar to internal models.
"""

from __future__ import annotations

from typing import Any, Dict, List, Optional

from pydantic import BaseModel, Field, field_validator


class TaskSubmitRequest(BaseModel):
    """Request body for submitting a new extraction task."""

    task: str = Field(
        ...,
        min_length=3,
        max_length=2000,
        description="Natural language description of what to extract",
        examples=["Extract product names and prices from the search results page"],
    )
    url: str = Field(
        ...,
        min_length=10,
        max_length=2000,
        description="Starting URL for the browser agent",
        examples=["https://example.com/products"],
    )
    output_format: str = Field(
        default="json",
        description="Output format: json, csv, or html",
    )

    # NOTE: API key is intentionally NOT accepted in the request body.
    # PATTERN: Secrets via environment only
    # WHY: API keys in request bodies get logged in server access logs,
    #      proxy logs, load balancer logs, and browser dev tools. The only
    #      safe place for secrets is environment variables or secure vaults.

    @field_validator("url")
    @classmethod
    def validate_url(cls, v: str) -> str:
        """Ensure URL uses a safe protocol."""
        v = v.strip()
        if not v.startswith(("http://", "https://")):
            raise ValueError("URL must start with http:// or https://")
        return v

    @field_validator("output_format")
    @classmethod
    def validate_output_format(cls, v: str) -> str:
        """Ensure output format is one of the supported types."""
        v = v.strip().lower()
        if v not in ("json", "csv", "html"):
            raise ValueError("output_format must be one of: json, csv, html")
        return v


class TaskSubmitResponse(BaseModel):
    """Response after successfully submitting a task."""

    task_id: str
    status: str
    message: str


class TaskStatusResponse(BaseModel):
    """Response for task status queries."""

    task_id: str
    status: str
    started_at: Optional[str] = None
    completed_at: Optional[str] = None
    message: str = ""


class TaskResultResponse(BaseModel):
    """Response containing full task results."""

    task_id: str
    status: str
    data: Dict[str, Any] = Field(default_factory=dict)
    steps: List[Dict[str, Any]] = Field(default_factory=list)
    total_steps: int = 0
    output_file: str = ""


class FlowSubmitRequest(BaseModel):
    """Request body for executing a custom browser flow (no AI)."""

    url: str = Field(
        ...,
        min_length=10,
        max_length=2000,
        description="Starting URL for the flow",
    )
    steps: List[Dict[str, Any]] = Field(
        ...,
        min_length=1,
        description="Ordered list of browser actions to execute",
    )

    @field_validator("url")
    @classmethod
    def validate_url(cls, v: str) -> str:
        """Ensure URL uses a safe protocol."""
        v = v.strip()
        if not v.startswith(("http://", "https://")):
            raise ValueError("URL must start with http:// or https://")
        return v


class HealthResponse(BaseModel):
    """Response for the health check endpoint."""

    status: str = "healthy"
    timestamp: str
    version: str
    api_key_configured: bool
    message: str = ""


class ErrorResponse(BaseModel):
    """Standardized error response format."""

    error: str
    detail: str = ""
    suggestion: str = ""
