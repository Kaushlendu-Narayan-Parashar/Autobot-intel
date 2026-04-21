# Development Guide

## Architecture Quick Reference

```
config/settings.py     → All configuration (import settings)
models/                → All data types (actions, API schemas, domain)
agent/agent_core.py    → LLM decision engine
agent/task_runner.py   → Task orchestration (Facade)
browser/               → Playwright automation
extractor/             → Data extraction + file I/O
api/main.py            → FastAPI server + dashboard
utils/logger.py        → Centralized logging
utils/helpers.py       → Pure utility functions
```

See [ARCHITECTURE.md](ARCHITECTURE.md) for diagrams and detailed component docs.

## Key Conventions

### Configuration

```python
# ✅ Correct — use centralized settings
from config import settings
timeout = settings.browser_timeout_ms

# ❌ Wrong — scattered env vars with duplicate defaults
import os
timeout = int(os.getenv("BROWSER_TIMEOUT", "30000"))
```

### Logging

```python
# ✅ Correct — structured logging
from utils.logger import get_logger
logger = get_logger(__name__)
logger.info("Task %s started", task_id)

# ❌ Wrong — print statements
print(f"Task {task_id} started")
```

### Models

```python
# ✅ Correct — typed models
from models.domain import StepLog
step = StepLog(step=1, action="click", reason="test")

# ❌ Wrong — raw dicts
step = {"step": 1, "action": "click", "reason": "test"}
```

### Async

```python
# ✅ Correct — non-blocking sleep
await asyncio.sleep(delay)

# ❌ Wrong — blocks the entire event loop
time.sleep(delay)
```

## Adding a New Feature

1. **Define models first** in `models/` (types before implementation)
2. **Write tests** in `tests/` (TDD)
3. **Implement** in the correct layer
4. **Use centralized config** for any new settings
5. **Use structured logging** — never print()
6. **Run the full test suite** before committing

## Running

```bash
# CLI mode
python run.py --task "Extract data" --url "https://example.com"

# API mode
python run.py serve --port 8000 --reload

# Test browser
python run.py test-browser --url "https://example.com"

# Run tests
python -m pytest tests/ -v
```

## Debugging

```bash
# Enable debug logging
set LOG_LEVEL=DEBUG    # Windows
export LOG_LEVEL=DEBUG # Linux/Mac

# Run with verbose
python run.py --task "..." --url "..." -v
```

Log files are in `logs/` with automatic rotation (10MB max, 5 backups).

## Common Issues

| Problem | Solution |
|---------|----------|
| `ImportError: cannot import` | Run from project root directory |
| `playwright._impl._errors` | Run `playwright install chromium` |
| `openai.AuthenticationError` | Check `OPENAI_API_KEY` in `.env` |
| Tests fail on import | Run `python -m pytest` not `pytest` |
