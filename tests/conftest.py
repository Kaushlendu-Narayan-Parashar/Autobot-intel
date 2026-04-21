"""
Test Configuration — Shared fixtures and utilities for all tests.

PATTERN: Test Fixtures with Conftest
WHY: Instead of each test file importing and setting up its own mocks,
     shared fixtures are defined once here and automatically available
     to all test functions. This eliminates duplication and ensures
     consistent test setup.
"""

import os
import sys
from pathlib import Path
from unittest.mock import AsyncMock, MagicMock, patch

import pytest

# Ensure project root is importable
sys.path.insert(0, str(Path(__file__).parent.parent))

# Set test environment BEFORE importing any project modules
os.environ.setdefault("OPENAI_API_KEY", "test-key-not-real")
os.environ.setdefault("OPENAI_MODEL", "gpt-4o")
os.environ.setdefault("LOG_LEVEL", "WARNING")
os.environ.setdefault("BROWSER_HEADLESS", "true")


@pytest.fixture
def mock_openai_client():
    """Mock OpenAI client that returns predictable action responses."""
    mock_response = MagicMock()
    mock_response.choices = [
        MagicMock(
            message=MagicMock(
                content='{"action": "done", "result": {"title": "Test"}, "reason": "test complete"}'
            )
        )
    ]

    mock_client = MagicMock()
    mock_client.chat.completions.create.return_value = mock_response
    return mock_client


@pytest.fixture
def mock_browser():
    """Mock BrowserController for testing without a real browser."""
    browser = AsyncMock()
    browser.start = AsyncMock()
    browser.stop = AsyncMock()
    browser.navigate = AsyncMock(return_value=True)
    browser.click = AsyncMock(return_value=True)
    browser.type_text = AsyncMock(return_value=True)
    browser.scroll = AsyncMock(return_value=True)
    browser.get_page_state = AsyncMock(return_value={
        "url": "https://example.com",
        "title": "Test Page",
        "elements": [
            {"tag": "button", "text": "Click me", "id": "btn1", "class": "primary"},
        ],
        "text_summary": "This is a test page with some content.",
        "html": "<html><body>Test</body></html>",
    })
    browser.get_all_matching = AsyncMock(return_value=["Item 1", "Item 2"])
    browser.execute_javascript = AsyncMock(return_value=None)
    browser.screenshot = AsyncMock(return_value="screenshot.png")
    return browser


@pytest.fixture
def sample_page_state():
    """Sample page state for testing agent decisions."""
    return {
        "url": "https://example.com/products",
        "title": "Products Page",
        "elements": [
            {"tag": "a", "text": "Product A", "id": "prod1", "class": "product-link"},
            {"tag": "button", "text": "Next Page", "id": "next", "class": "pagination"},
            {"tag": "input", "text": "", "id": "search", "class": "search-box"},
        ],
        "text_summary": "Product A - $10.00\nProduct B - $20.00\nShowing 1-10 of 50",
        "html": "<div class='products'>...</div>",
        "extracted_data": {},
    }


@pytest.fixture
def sample_task_result():
    """Sample task result for testing display and storage."""
    return {
        "status": "success",
        "task": "Extract product data",
        "run_id": "20240409_120000",
        "data": {"products": [{"name": "A", "price": "$10"}]},
        "steps": [
            {"step": 1, "action": "navigate", "reason": "Go to products page"},
            {"step": 2, "action": "extract", "reason": "Get product data"},
            {"step": 3, "action": "done", "reason": "Task complete"},
        ],
        "total_steps": 3,
        "output_file": "data/outputs/20240409_120000.json",
    }


@pytest.fixture
def temp_output_dir(tmp_path):
    """Temporary directory for output files."""
    output_dir = tmp_path / "outputs"
    output_dir.mkdir()
    return output_dir
