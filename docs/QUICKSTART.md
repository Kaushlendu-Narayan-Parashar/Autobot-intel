# Quick Start

Get running in 60 seconds.

## 1. Install

```bash
pip install -r requirements.txt
playwright install chromium
```

## 2. Configure

```bash
cp .env.example .env
```

Edit `.env` and add your OpenAI API key:
```
OPENAI_API_KEY=sk-your-key-here
```

Get a key at [platform.openai.com/api-keys](https://platform.openai.com/api-keys).

## 3. Verify

```bash
python -m pytest tests/ -v
```

All 94 tests should pass.

## 4. Run

**CLI mode:**
```bash
python run.py --task "Extract article titles" --url "https://example.com"
```

**API mode:**
```bash
python run.py serve
# Open http://localhost:8000
```

**Docker:**
```bash
docker compose up --build
```

## What's Next?

- See [README.md](../README.md) for full usage examples
- See [API.md](../API.md) for API reference
- See [ARCHITECTURE.md](../ARCHITECTURE.md) for system design
