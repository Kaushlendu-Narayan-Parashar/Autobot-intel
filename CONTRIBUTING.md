# Contributing

## Setup

```bash
git clone <repo-url> && cd major\ project
python -m venv venv
venv\Scripts\activate        # Windows
# source venv/bin/activate   # Linux/Mac

pip install -r requirements.txt
playwright install chromium

cp .env.example .env
# Add your OPENAI_API_KEY to .env
```

## Development Workflow

1. Run tests before changing anything: `python -m pytest tests/ -v`
2. Make your changes
3. Run tests again: `python -m pytest tests/ -v`
4. Verify all 94 tests pass

## Code Standards

- **Type hints** on all function signatures
- **Docstrings** on all public functions (Google style)
- **Logging** via `from utils.logger import get_logger` — never `print()`
- **Config** via `from config import settings` — never `os.getenv()`
- **Models** defined in `models/` — never raw dicts for structured data

## Testing

```bash
# Run all tests
python -m pytest tests/ -v

# Run with coverage
python -m pytest tests/ -v --cov

# Run specific module tests
python -m pytest tests/test_agent.py::TestAIAgent -v
```

Target: 90%+ code coverage. Every new feature needs tests.

## Pull Request Checklist

- [ ] All 94+ tests pass
- [ ] New code has type hints
- [ ] New public functions have docstrings
- [ ] No `print()` — use logger
- [ ] No `os.getenv()` — use `config.settings`
- [ ] No raw dicts for structured data — use Pydantic models
