# AI Web Agent

Autonomous web interaction and intelligent data extraction powered by GPT-4.

**Give it a URL and a task → it navigates, interacts, and returns structured data.**

---

## Quick Start (60 seconds)

```bash
# 1. Clone and install
git clone <repo-url> && cd major\ project
pip install -r requirements.txt
playwright install chromium

# 2. Configure
cp .env.example .env
# Edit .env → add your OPENAI_API_KEY

# 3. Run
python run.py --task "Extract product names and prices" --url "https://example.com"
```

That's it. Three commands. You're running.

---

## What It Does

```
You say: "Extract all product names and prices from the search results"
  ↓
Agent navigates to the URL → reads the page → decides what to click/type/scroll
  ↓
Extracts structured data → saves as JSON/CSV/HTML
```

The AI agent operates in an **observe → reason → act** loop:
1. **Observe**: Read the current page (URL, title, visible elements, text)
2. **Reason**: Ask GPT-4 what to do next (click, type, scroll, extract, navigate)
3. **Act**: Execute the action via Playwright browser automation
4. **Repeat** until the task is complete or max steps reached

---

## Usage

### CLI

```bash
# Extract data from a website
python run.py --task "Get all article titles" --url "https://news.example.com"

# Save output as CSV
python run.py -t "Extract product data" -u "https://shop.example.com" -o csv

# Run predefined browser flow (no AI)
python run.py custom-flow --flow examples/example_flow.json --url "https://example.com"

# Test browser connectivity
python run.py test-browser --url "https://example.com"
```

### API Server

```bash
# Start the dashboard and API
python run.py serve --port 8000

# Submit a task via API
curl -X POST http://localhost:8000/api/tasks \
  -H "Content-Type: application/json" \
  -d '{"task": "Extract headlines", "url": "https://news.example.com"}'

# Check task status
curl http://localhost:8000/api/tasks/{task_id}

# Get results
curl http://localhost:8000/api/results/{task_id}
```

### Docker

```bash
docker compose up --build
# Dashboard: http://localhost:8000
# API docs:  http://localhost:8000/docs
```

---

## API Endpoints

| Method | Endpoint | Description |
|--------|----------|-------------|
| `GET` | `/` | Web dashboard |
| `GET` | `/health` | Health check (reports API key status) |
| `POST` | `/api/tasks` | Submit extraction task |
| `GET` | `/api/tasks/{id}` | Get task status |
| `GET` | `/api/results/{id}` | Get task results |
| `POST` | `/api/flow` | Execute custom browser flow |
| `GET` | `/api/tasks` | List all tasks |
| `GET` | `/docs` | Interactive API docs (Swagger) |

---

## Architecture

```mermaid
sequenceDiagram
    participant User
    participant CLI/API
    participant TaskRunner
    participant AIAgent
    participant Browser
    participant Extractor

    User->>CLI/API: Submit task + URL
    CLI/API->>TaskRunner: run(task, url)
    TaskRunner->>Browser: start() + navigate(url)
    
    loop Observe → Reason → Act
        TaskRunner->>Browser: get_page_state()
        Browser-->>TaskRunner: {url, title, elements, text}
        TaskRunner->>AIAgent: decide_action(task, page_state)
        AIAgent-->>TaskRunner: {action: "click", selector: "#btn"}
        TaskRunner->>Browser: click("#btn")
        Browser-->>TaskRunner: success/failure
    end
    
    TaskRunner->>Extractor: save_as_json(data)
    TaskRunner-->>CLI/API: TaskResult
    CLI/API-->>User: Structured data
```

---

## Project Structure

```
├── config/             # Centralized configuration (Settings class)
├── models/             # Pydantic models (actions, API schemas, domain)
├── agent/              # AI decision engine + task orchestration
├── browser/            # Playwright browser automation
├── extractor/          # Data extraction and file output
├── api/                # FastAPI REST server + dashboard
├── utils/              # Logging, helpers, sanitization
├── tests/              # 94 tests across all modules
├── data/outputs/       # Extracted data files
├── logs/               # Application logs
├── run.py              # CLI entry point
├── Dockerfile          # Container setup
└── docker-compose.yml  # One-command deployment
```

---

## Configuration

All configuration is via environment variables (`.env` file):

| Variable | Default | Description |
|----------|---------|-------------|
| `OPENAI_API_KEY` | *(required)* | OpenAI API key |
| `OPENAI_MODEL` | `gpt-4o` | LLM model to use |
| `BROWSER_HEADLESS` | `true` | Run browser without GUI |
| `BROWSER_TIMEOUT` | `30000` | Browser timeout (ms) |
| `MAX_STEPS` | `20` | Max agent actions per task |
| `API_PORT` | `8000` | API server port |
| `LOG_LEVEL` | `INFO` | Logging level |

See [.env.example](.env.example) for the complete list.

---

## Testing

```bash
# Run all tests
python -m pytest tests/ -v

# Run with coverage
python -m pytest tests/ -v --cov

# Run specific test class
python -m pytest tests/test_agent.py::TestAIAgent -v
```

**94 tests** covering: configuration, helpers, models, extractor, agent, browser, API endpoints, integration, and edge cases.

---

## Requirements

- Python 3.8+
- OpenAI API key (for AI-powered extraction)
- Chromium (installed by Playwright)

---

## License

MIT
