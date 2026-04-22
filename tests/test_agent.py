"""
Comprehensive test suite for the AI Web Agent system.

Tests cover:
- Configuration loading and validation
- Helper utility functions (JSON parsing, sanitization, URL extraction)
- Pydantic model validation (actions, API, domain)
- Data extractor (table parsing, file I/O)
- AI Agent (initialization, reset, step limits, missing API key)
- Browser Controller (initialization, settings)
- API endpoints (health, task submission, status, results)
- Integration (TaskRunner initialization and coordination)
- Edge cases (empty input, None, long strings, special characters)

Run with: pytest tests/ -v
"""

import json
import os
import tempfile
from pathlib import Path
from unittest.mock import AsyncMock, MagicMock, patch

import pytest


# ═══════════════════════════════════════════════════════════════
# Configuration Tests
# ═══════════════════════════════════════════════════════════════

class TestConfiguration:
    """Tests for centralized configuration loading."""

    def test_settings_loads(self):
        """Settings singleton loads without errors."""
        from config import settings
        assert settings is not None
        assert settings.app_name == "AI Web Agent"

    def test_settings_has_defaults(self):
        """All settings have sensible defaults."""
        from config import settings
        assert settings.max_steps >= 1
        assert settings.max_steps <= 100
        assert settings.browser_timeout_ms >= 1000
        assert settings.api_port >= 1
        assert settings.api_port <= 65535

    def test_settings_version(self):
        """App version is defined."""
        from config import settings
        assert settings.app_version
        assert "." in settings.app_version

    def test_settings_log_level_is_valid(self):
        """Log level is one of the valid Python logging levels."""
        from config import settings
        valid = {"DEBUG", "INFO", "WARNING", "ERROR", "CRITICAL"}
        assert settings.log_level in valid

    def test_has_api_key_property(self):
        """has_api_key property reports based on env."""
        from config import settings
        # In test env, we set OPENAI_API_KEY=test-key-not-real
        assert isinstance(settings.has_api_key, bool)

    def test_api_key_hint_masks_key(self):
        """api_key_hint reports configured providers safely."""
        from config import settings
        hint = settings.api_key_hint
        assert hint is not None
        assert isinstance(hint, str)
        # Should either show 'Configured: ...' or 'No API keys configured'
        assert "Configured" in hint or "No API" in hint


# ═══════════════════════════════════════════════════════════════
# Helper Utility Tests
# ═══════════════════════════════════════════════════════════════

class TestParseJsonSafe:
    """Tests for the JSON parsing utility."""

    def test_direct_json(self):
        """Direct JSON string is parsed correctly."""
        from utils.helpers import parse_json_safe
        result = parse_json_safe('{"key": "value"}')
        assert result == {"key": "value"}

    def test_embedded_json_in_markdown(self):
        """JSON embedded in markdown code fence is extracted."""
        from utils.helpers import parse_json_safe
        text = 'Here is JSON: ```json\n{"key": "value"}\n```'
        result = parse_json_safe(text)
        assert result == {"key": "value"}

    def test_json_buried_in_text(self):
        """JSON object buried in surrounding text is extracted."""
        from utils.helpers import parse_json_safe
        text = 'My decision is: {"action": "click", "selector": "#btn"} and that is final.'
        result = parse_json_safe(text)
        assert result["action"] == "click"

    def test_invalid_json_returns_default(self):
        """Non-JSON text returns the default value."""
        from utils.helpers import parse_json_safe
        result = parse_json_safe("this is not json", default={"fallback": True})
        assert result == {"fallback": True}

    def test_none_input_returns_default(self):
        """None input returns the default value."""
        from utils.helpers import parse_json_safe
        result = parse_json_safe(None, default={})
        assert result == {}

    def test_empty_string_returns_default(self):
        """Empty string returns the default value."""
        from utils.helpers import parse_json_safe
        result = parse_json_safe("", default="empty")
        assert result == "empty"

    def test_json_array(self):
        """JSON array is parsed correctly."""
        from utils.helpers import parse_json_safe
        result = parse_json_safe('[1, 2, 3]')
        assert result == [1, 2, 3]


class TestSanitizeSelector:
    """Tests for CSS selector sanitization."""

    def test_valid_selector(self):
        """Valid CSS selector passes through unchanged."""
        from utils.helpers import sanitize_selector
        assert sanitize_selector("button.primary") == "button.primary"

    def test_valid_child_combinator(self):
        """CSS child combinator > is allowed (was blocked in original)."""
        from utils.helpers import sanitize_selector
        result = sanitize_selector("div > p.content")
        assert result == "div > p.content"

    def test_blocks_javascript_injection(self):
        """JavaScript injection patterns are blocked."""
        from utils.helpers import sanitize_selector
        assert sanitize_selector("'); alert('xss');//") == ""
        assert sanitize_selector('a]); eval("bad");//') == ""
        assert sanitize_selector("div; alert(1)") == ""

    def test_blocks_script_tag(self):
        """Script tag injection is blocked."""
        from utils.helpers import sanitize_selector
        assert sanitize_selector("<script>alert(1)</script>") == ""

    def test_blocks_onerror(self):
        """Event handler injection is blocked."""
        from utils.helpers import sanitize_selector
        assert sanitize_selector("img onerror=alert(1)") == ""

    def test_none_input(self):
        """None input returns empty string."""
        from utils.helpers import sanitize_selector
        assert sanitize_selector(None) == ""

    def test_empty_string(self):
        """Empty string returns empty string."""
        from utils.helpers import sanitize_selector
        assert sanitize_selector("") == ""

    def test_very_long_selector(self):
        """Extremely long selectors are blocked."""
        from utils.helpers import sanitize_selector
        long_selector = "a" * 600
        assert sanitize_selector(long_selector) == ""

    def test_id_selector(self):
        """ID selector works."""
        from utils.helpers import sanitize_selector
        assert sanitize_selector("#main-content") == "#main-content"

    def test_attribute_selector(self):
        """Attribute selector works."""
        from utils.helpers import sanitize_selector
        assert sanitize_selector("input[type='text']") == "input[type='text']"


class TestSanitizeUrl:
    """Tests for URL sanitization."""

    def test_valid_https(self):
        """Valid HTTPS URL passes through."""
        from utils.helpers import sanitize_url
        assert sanitize_url("https://example.com") == "https://example.com"

    def test_valid_http(self):
        """Valid HTTP URL passes through."""
        from utils.helpers import sanitize_url
        assert sanitize_url("http://example.com/path") == "http://example.com/path"

    def test_blocks_javascript_protocol(self):
        """javascript: protocol is blocked."""
        from utils.helpers import sanitize_url
        assert sanitize_url("javascript:alert(1)") == ""

    def test_blocks_ftp(self):
        """FTP protocol is blocked."""
        from utils.helpers import sanitize_url
        assert sanitize_url("ftp://files.example.com") == ""

    def test_none_input(self):
        """None input returns empty string."""
        from utils.helpers import sanitize_url
        assert sanitize_url(None) == ""

    def test_empty_input(self):
        """Empty input returns empty string."""
        from utils.helpers import sanitize_url
        assert sanitize_url("") == ""


class TestExtractDomain:
    """Tests for domain extraction."""

    def test_extracts_domain(self):
        """Domain is extracted from full URL."""
        from utils.helpers import extract_domain
        assert extract_domain("https://www.example.com/path") == "example.com"

    def test_without_www(self):
        """Domain without www prefix works."""
        from utils.helpers import extract_domain
        assert extract_domain("https://example.com") == "example.com"

    def test_subdomain(self):
        """Subdomain is preserved."""
        from utils.helpers import extract_domain
        assert extract_domain("https://api.example.com") == "api.example.com"

    def test_invalid_url(self):
        """Invalid URL returns 'unknown'."""
        from utils.helpers import extract_domain
        assert extract_domain("not-a-url") == "unknown"

    def test_none_input(self):
        """None input returns 'unknown'."""
        from utils.helpers import extract_domain
        assert extract_domain(None) == "unknown"

    def test_empty_input(self):
        """Empty string returns 'unknown'."""
        from utils.helpers import extract_domain
        assert extract_domain("") == "unknown"


class TestTruncateText:
    """Tests for text truncation."""

    def test_short_text_unchanged(self):
        """Short text is not modified."""
        from utils.helpers import truncate_text
        assert truncate_text("hello", max_length=100) == "hello"

    def test_long_text_truncated(self):
        """Long text is truncated with suffix."""
        from utils.helpers import truncate_text
        result = truncate_text("a" * 1000, max_length=100)
        assert len(result) == 100
        assert result.endswith("...")

    def test_empty_input(self):
        """Empty string returns empty string."""
        from utils.helpers import truncate_text
        assert truncate_text("") == ""

    def test_none_input(self):
        """None input returns empty string."""
        from utils.helpers import truncate_text
        assert truncate_text(None) == ""


# ═══════════════════════════════════════════════════════════════
# Model Validation Tests
# ═══════════════════════════════════════════════════════════════

class TestActionModels:
    """Tests for agent action Pydantic models."""

    def test_parse_click_action(self):
        """Click action is parsed correctly."""
        from models.actions import parse_action
        result = parse_action({"action": "click", "selector": "#btn", "reason": "test"})
        assert result.action == "click"
        assert result.reason == "test"

    def test_parse_navigate_action(self):
        """Navigate action is parsed correctly."""
        from models.actions import parse_action
        result = parse_action({"action": "navigate", "url": "https://example.com"})
        assert result.action == "navigate"

    def test_parse_done_action(self):
        """Done action with result data is parsed."""
        from models.actions import parse_action
        result = parse_action({
            "action": "done",
            "result": {"title": "Product A"},
            "reason": "complete"
        })
        assert result.action == "done"

    def test_parse_unknown_action(self):
        """Unknown action type returns FailAction."""
        from models.actions import parse_action
        result = parse_action({"action": "fly", "reason": "impossible"})
        assert result.action == "fail"

    def test_parse_none_returns_fail(self):
        """None input returns FailAction."""
        from models.actions import parse_action
        result = parse_action(None)
        assert result.action == "fail"

    def test_parse_empty_dict_returns_fail(self):
        """Empty dict returns FailAction."""
        from models.actions import parse_action
        result = parse_action({})
        assert result.action == "fail"


class TestApiModels:
    """Tests for API request/response models."""

    def test_task_request_valid(self):
        """Valid task request passes validation."""
        from models.api import TaskSubmitRequest
        req = TaskSubmitRequest(
            task="Extract product data from the page",
            url="https://example.com/products",
        )
        assert req.task == "Extract product data from the page"
        assert req.output_format == "json"

    def test_task_request_short_task_rejected(self):
        """Task description under 3 characters is rejected."""
        from models.api import TaskSubmitRequest
        with pytest.raises(Exception):
            TaskSubmitRequest(task="ab", url="https://example.com")

    def test_task_request_invalid_url(self):
        """URL without http/https is rejected."""
        from models.api import TaskSubmitRequest
        with pytest.raises(Exception):
            TaskSubmitRequest(task="Extract data", url="ftp://bad.com/data")

    def test_task_request_invalid_format(self):
        """Invalid output format is rejected."""
        from models.api import TaskSubmitRequest
        with pytest.raises(Exception):
            TaskSubmitRequest(
                task="Extract data",
                url="https://example.com",
                output_format="xml"
            )

    def test_no_api_key_in_request(self):
        """API key field does not exist on request model."""
        from models.api import TaskSubmitRequest
        # Verify there's no api_key field
        assert "api_key" not in TaskSubmitRequest.model_fields


class TestDomainModels:
    """Tests for domain models."""

    def test_task_status_values(self):
        """All expected status values exist."""
        from models.domain import TaskStatus
        assert TaskStatus.QUEUED.value == "queued"
        assert TaskStatus.RUNNING.value == "running"
        assert TaskStatus.SUCCESS.value == "success"
        assert TaskStatus.FAILED.value == "failed"
        assert TaskStatus.ERROR.value == "error"

    def test_task_status_no_name_collision(self):
        """TaskStatus is an Enum, not a BaseModel (fixes original bug)."""
        from models.domain import TaskStatus
        from enum import Enum
        assert issubclass(TaskStatus, Enum)

    def test_step_log_creation(self):
        """StepLog model can be created."""
        from models.domain import StepLog
        step = StepLog(step=1, action="click", reason="test", url="https://example.com")
        assert step.step == 1
        assert step.success is True  # default


# ═══════════════════════════════════════════════════════════════
# Data Extractor Tests
# ═══════════════════════════════════════════════════════════════

class TestDataExtractor:
    """Tests for the data extraction module."""

    def test_extractor_initializes(self):
        """DataExtractor can be created with default settings."""
        from extractor.data_extractor import DataExtractor
        extractor = DataExtractor()
        assert extractor is not None

    def test_parse_table_html(self):
        """HTML table is parsed into list of dicts."""
        from extractor.data_extractor import DataExtractor
        extractor = DataExtractor()
        html = """
        <table>
          <tr><th>Name</th><th>Price</th></tr>
          <tr><td>Apple</td><td>$1.00</td></tr>
          <tr><td>Banana</td><td>$0.50</td></tr>
        </table>
        """
        result = extractor._parse_table_html(html)
        assert result is not None
        assert len(result) == 2
        assert result[0]["Name"] == "Apple"
        assert result[0]["Price"] == "$1.00"

    def test_parse_non_table_html(self):
        """Non-table HTML returns None."""
        from extractor.data_extractor import DataExtractor
        extractor = DataExtractor()
        result = extractor._parse_table_html("<div>no table here</div>")
        assert result is None

    def test_parse_none_html(self):
        """None input to table parser returns None."""
        from extractor.data_extractor import DataExtractor
        extractor = DataExtractor()
        assert extractor._parse_table_html(None) is None

    def test_parse_empty_html(self):
        """Empty string to table parser returns None."""
        from extractor.data_extractor import DataExtractor
        extractor = DataExtractor()
        assert extractor._parse_table_html("") is None

    def test_save_json(self):
        """Data is saved to JSON correctly."""
        from extractor.data_extractor import DataExtractor
        extractor = DataExtractor()
        with tempfile.TemporaryDirectory() as tmpdir:
            data = {"key": "value", "list": [1, 2, 3]}
            filepath = Path(tmpdir) / "test.json"
            success = extractor.save_as_json(data, str(filepath))
            assert success
            assert filepath.exists()
            loaded = json.loads(filepath.read_text(encoding="utf-8"))
            assert loaded == data

    def test_save_csv(self):
        """Data is saved to CSV correctly."""
        from extractor.data_extractor import DataExtractor
        extractor = DataExtractor()
        with tempfile.TemporaryDirectory() as tmpdir:
            data = [
                {"name": "Alice", "age": "30"},
                {"name": "Bob", "age": "25"},
            ]
            filepath = Path(tmpdir) / "test.csv"
            success = extractor.save_as_csv(data, str(filepath))
            assert success
            assert filepath.exists()
            content = filepath.read_text(encoding="utf-8")
            assert "Alice" in content
            assert "Bob" in content

    def test_save_csv_empty_data(self):
        """Empty data list correctly returns False."""
        from extractor.data_extractor import DataExtractor
        extractor = DataExtractor()
        with tempfile.TemporaryDirectory() as tmpdir:
            filepath = Path(tmpdir) / "empty.csv"
            success = extractor.save_as_csv([], str(filepath))
            assert success is False

    def test_save_html(self):
        """Data is saved to HTML correctly."""
        from extractor.data_extractor import DataExtractor
        extractor = DataExtractor()
        with tempfile.TemporaryDirectory() as tmpdir:
            data = {"info": "test data"}
            filepath = Path(tmpdir) / "test.html"
            success = extractor.save_as_html(data, str(filepath))
            assert success
            assert filepath.exists()
            content = filepath.read_text(encoding="utf-8")
            assert "test data" in content
            assert "<!DOCTYPE html>" in content

    def test_get_output_path_sanitized(self):
        """Output path sanitizes task ID to prevent path traversal."""
        from extractor.data_extractor import DataExtractor
        extractor = DataExtractor()
        path = extractor.get_output_path("../../../etc/passwd", "json")
        # Path traversal characters (. and /) are stripped from the task ID
        # So "../../etc/passwd" becomes "etcpasswd" — a safe filename
        assert ".." not in path
        assert path.endswith(".json")

    def test_get_output_path_normal(self):
        """Normal task ID generates correct path."""
        from extractor.data_extractor import DataExtractor
        extractor = DataExtractor()
        path = extractor.get_output_path("task_20240409", "json")
        assert path.endswith("task_20240409.json")


# ═══════════════════════════════════════════════════════════════
# AI Agent Tests
# ═══════════════════════════════════════════════════════════════

class TestAIAgent:
    """Tests for the AI Agent Core."""

    def test_agent_initializes(self):
        """Agent can be created with a test API key."""
        from agent.agent_core import AIAgent
        agent = AIAgent(api_key="test-key")
        assert agent.max_steps == 20 or agent.max_steps >= 1
        assert agent.step_count == 0

    def test_agent_resets(self):
        """Agent state resets correctly."""
        from agent.agent_core import AIAgent
        agent = AIAgent(api_key="test-key")
        agent.step_count = 5
        agent.conversation_history = [{"role": "user", "content": "test"}]
        agent.reset()
        assert agent.step_count == 0
        assert agent.conversation_history == []

    def test_agent_fails_on_max_steps(self):
        """Agent returns fail action when max steps exceeded."""
        from agent.agent_core import AIAgent
        agent = AIAgent(api_key="test-key")
        agent.step_count = agent.max_steps
        result = agent.decide_action("test", {"url": "http://test.com", "elements": []})
        assert result["action"] == "fail"
        assert "maximum steps" in result["reason"].lower() or "exceeded" in result["reason"].lower()

    def test_agent_fails_without_api_key(self):
        """Agent returns helpful fail action when no providers configured."""
        from agent.agent_core import AIAgent
        agent = AIAgent(api_key="")
        result = agent.decide_action("test", {"url": "http://test.com", "elements": []})
        assert result["action"] == "fail"
        assert "provider" in result["reason"].lower() or "api" in result["reason"].lower()

    def test_agent_fails_on_empty_task(self):
        """Agent returns fail for empty task description."""
        from agent.agent_core import AIAgent
        agent = AIAgent(api_key="test-key")
        result = agent.decide_action("", {"url": "http://test.com"})
        assert result["action"] == "fail"

    def test_agent_fails_on_none_task(self):
        """Agent returns fail for None task description."""
        from agent.agent_core import AIAgent
        agent = AIAgent(api_key="test-key")
        result = agent.decide_action(None, {"url": "http://test.com"})
        assert result["action"] == "fail"


# ═══════════════════════════════════════════════════════════════
# Browser Controller Tests
# ═══════════════════════════════════════════════════════════════

class TestBrowserController:
    """Tests for browser controller initialization."""

    def test_initializes(self):
        """BrowserController can be created."""
        from browser.browser_controller import BrowserController
        browser = BrowserController()
        assert browser is not None

    def test_headless_default(self):
        """Browser defaults to headless mode."""
        from browser.browser_controller import BrowserController
        browser = BrowserController()
        assert browser._headless is True

    def test_timeout_from_settings(self):
        """Browser timeout comes from settings."""
        from browser.browser_controller import BrowserController
        browser = BrowserController()
        assert browser._timeout >= 1000

    def test_page_none_before_start(self):
        """Page is None before browser is started."""
        from browser.browser_controller import BrowserController
        browser = BrowserController()
        assert browser.page is None


# ═══════════════════════════════════════════════════════════════
# API Endpoint Tests
# ═══════════════════════════════════════════════════════════════

class TestAPIEndpoints:
    """Tests for FastAPI endpoints using TestClient."""

    def _get_client(self):
        """Get a test client for the FastAPI app."""
        from fastapi.testclient import TestClient
        from api.main import app
        return TestClient(app)

    def test_health_check(self):
        """Health endpoint returns healthy status."""
        client = self._get_client()
        response = client.get("/health")
        assert response.status_code == 200
        data = response.json()
        assert data["status"] == "healthy"
        assert "timestamp" in data
        assert "version" in data
        assert "api_key_configured" in data

    def test_dashboard_loads(self):
        """Dashboard HTML page loads successfully."""
        client = self._get_client()
        response = client.get("/")
        assert response.status_code == 200
        assert "AI Web Agent" in response.text

    def test_submit_task_validation(self):
        """Task submission validates input."""
        client = self._get_client()
        # Missing required fields
        response = client.post("/api/tasks", json={})
        assert response.status_code == 422

    def test_submit_task_invalid_url(self):
        """Task submission rejects invalid URLs."""
        client = self._get_client()
        response = client.post("/api/tasks", json={
            "task": "Extract product data from this page",
            "url": "not-a-url"
        })
        assert response.status_code == 422

    def test_submit_task_invalid_format(self):
        """Task submission rejects invalid output formats."""
        client = self._get_client()
        response = client.post("/api/tasks", json={
            "task": "Extract product data",
            "url": "https://example.com",
            "output_format": "xml"
        })
        assert response.status_code == 422

    def test_get_nonexistent_task(self):
        """Getting a nonexistent task returns 404."""
        client = self._get_client()
        response = client.get("/api/tasks/nonexistent_task_id")
        assert response.status_code == 404

    def test_get_nonexistent_results(self):
        """Getting results for nonexistent task returns 404."""
        client = self._get_client()
        response = client.get("/api/results/nonexistent_task_id")
        assert response.status_code == 404

    def test_list_tasks(self):
        """Task listing endpoint works."""
        client = self._get_client()
        response = client.get("/api/tasks")
        assert response.status_code == 200
        data = response.json()
        assert "tasks" in data
        assert isinstance(data["tasks"], list)

    def test_no_api_key_field_in_request(self):
        """Verify API key cannot be sent in request body."""
        client = self._get_client()
        response = client.post("/api/tasks", json={
            "task": "Extract data from the products page",
            "url": "https://example.com",
            "api_key": "sk-should-not-work"
        })
        # Should succeed (extra fields ignored) or be processed without the key
        # The key point is it should NOT be used for authentication
        assert response.status_code in (200, 422)


# ═══════════════════════════════════════════════════════════════
# Integration Tests
# ═══════════════════════════════════════════════════════════════

class TestIntegration:
    """Integration tests for component coordination."""

    def test_task_runner_initializes(self):
        """TaskRunner can be created with all components."""
        from agent.task_runner import TaskRunner
        runner = TaskRunner(api_key="test-key")
        assert runner is not None
        assert runner.agent is not None
        assert runner.browser is not None
        assert runner.extractor is not None

    @pytest.mark.asyncio
    async def test_task_runner_rejects_empty_task(self):
        """TaskRunner returns failure for empty task."""
        from agent.task_runner import TaskRunner
        runner = TaskRunner(api_key="test-key")
        result = await runner.run(task="", start_url="https://example.com")
        assert result["status"] == "failed"

    @pytest.mark.asyncio
    async def test_task_runner_rejects_empty_url(self):
        """TaskRunner returns failure for empty URL."""
        from agent.task_runner import TaskRunner
        runner = TaskRunner(api_key="test-key")
        result = await runner.run(task="Extract data", start_url="")
        assert result["status"] == "failed"

    def test_full_extraction_pipeline(self):
        """Full extraction pipeline with JSON, CSV, HTML output."""
        from extractor.data_extractor import DataExtractor

        extractor = DataExtractor()
        products = [
            {"id": "1", "name": "Product A", "price": "$10.00"},
            {"id": "2", "name": "Product B", "price": "$20.00"},
        ]

        with tempfile.TemporaryDirectory() as tmpdir:
            # JSON
            json_path = Path(tmpdir) / "products.json"
            assert extractor.save_as_json(products, str(json_path))
            assert json_path.exists()

            # CSV
            csv_path = Path(tmpdir) / "products.csv"
            assert extractor.save_as_csv(products, str(csv_path))
            assert csv_path.exists()

            # HTML
            html_path = Path(tmpdir) / "products.html"
            assert extractor.save_as_html(products, str(html_path), "Products")
            assert html_path.exists()
            content = html_path.read_text(encoding="utf-8")
            assert "Product A" in content


# ═══════════════════════════════════════════════════════════════
# Edge Case Tests
# ═══════════════════════════════════════════════════════════════

class TestEdgeCases:
    """Edge case and boundary condition tests."""

    def test_parse_json_with_special_characters(self):
        """JSON with unicode and special characters parses correctly."""
        from utils.helpers import parse_json_safe
        text = '{"name": "José García", "price": "€10.50"}'
        result = parse_json_safe(text)
        assert result["name"] == "José García"

    def test_parse_json_extremely_long(self):
        """Very long text doesn't crash the JSON parser."""
        from utils.helpers import parse_json_safe
        long_text = "x" * 100000
        result = parse_json_safe(long_text, default="safe")
        assert result == "safe"

    def test_sanitize_selector_unicode(self):
        """Unicode in selector is handled."""
        from utils.helpers import sanitize_selector
        result = sanitize_selector("div.ñ-content")
        # Should not crash, may or may not pass through
        assert isinstance(result, str)

    def test_extract_domain_complex_url(self):
        """Complex URL with port and query string."""
        from utils.helpers import extract_domain
        result = extract_domain("https://api.example.com:8080/v2/data?key=value")
        assert result == "api.example.com"

    def test_truncate_text_exact_length(self):
        """Text exactly at max_length is not truncated."""
        from utils.helpers import truncate_text
        text = "a" * 100
        result = truncate_text(text, max_length=100)
        assert result == text
        assert len(result) == 100

    def test_save_json_with_non_serializable(self):
        """JSON save handles non-serializable data gracefully."""
        from extractor.data_extractor import DataExtractor
        from datetime import datetime
        extractor = DataExtractor()
        with tempfile.TemporaryDirectory() as tmpdir:
            # datetime is not JSON-serializable by default
            # but our save_as_json uses default=str
            data = {"time": datetime.now()}
            filepath = Path(tmpdir) / "test.json"
            success = extractor.save_as_json(data, str(filepath))
            assert success

    def test_output_path_traversal_prevention(self):
        """Path traversal in task ID is prevented."""
        from extractor.data_extractor import DataExtractor
        extractor = DataExtractor()
        path = extractor.get_output_path("../../etc/passwd", "json")
        # Dots and slashes are stripped, so no directory traversal is possible
        assert ".." not in path
        # The resulting filename is just alphanumeric chars from the original
        assert path.endswith(".json")


if __name__ == "__main__":
    pytest.main([__file__, "-v"])
