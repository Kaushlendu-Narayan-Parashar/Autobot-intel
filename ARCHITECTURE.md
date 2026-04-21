# Architecture

## System Overview

The AI Web Agent is a 5-layer system that transforms natural language tasks into structured web data.

```mermaid
flowchart TD
    subgraph UI["User Interface Layer"]
        CLI["CLI (run.py)"]
        API["FastAPI Server"]
        Dashboard["Web Dashboard"]
    end

    subgraph ORCH["Orchestration Layer"]
        TR["TaskRunner"]
    end

    subgraph DECISION["Decision Layer"]
        Agent["AIAgent"]
        LLM["OpenAI GPT-4"]
    end

    subgraph EXEC["Execution Layer"]
        Browser["BrowserController"]
        PW["Playwright/Chromium"]
    end

    subgraph DATA["Data Layer"]
        Extractor["DataExtractor"]
        JSON["JSON Output"]
        CSV_OUT["CSV Output"]
        HTML_OUT["HTML Report"]
    end

    CLI --> TR
    API --> TR
    Dashboard --> API

    TR --> Agent
    TR --> Browser
    TR --> Extractor

    Agent --> LLM
    Browser --> PW
    Extractor --> JSON
    Extractor --> CSV_OUT
    Extractor --> HTML_OUT
```

## Core Loop

Every task executes as an **observe → reason → act** loop:

```mermaid
stateDiagram-v2
    [*] --> StartBrowser: Task + URL received
    StartBrowser --> Navigate: Launch Chromium
    Navigate --> Observe: Go to URL

    state "Observe → Reason → Act" as Loop {
        Observe --> Reason: Page state extracted
        Reason --> Act: LLM decides action
        Act --> Observe: Action executed
    }

    Observe --> Done: action = "done"
    Observe --> Failed: action = "fail" or max steps
    Done --> SaveResults
    Failed --> SaveResults
    SaveResults --> [*]
```

## Component Responsibilities

### Config Layer (`config/`)
- **settings.py**: Single source of truth for all configuration. Loads `.env` once, validates all values with Pydantic, and exports a `settings` singleton. No other module calls `os.getenv()` or `load_dotenv()`.

### Models Layer (`models/`)
- **actions.py**: Typed action models for every browser action (click, type, navigate, scroll, extract, done, fail). Includes a `parse_action()` factory that converts raw LLM output into validated models.
- **api.py**: Request/response schemas for all API endpoints. Validates URL format, task description length, and output format.
- **domain.py**: Core domain types — `PageState`, `StepLog`, `TaskResult`, `TaskRecord`, `TaskStatus`.

### Agent Layer (`agent/`)
- **agent_core.py**: The AI decision engine. Sends page state to GPT-4 and receives the next action. Manages conversation history with sliding-window trimming to prevent token overflow. Uses async delays (not blocking `time.sleep`).
- **task_runner.py**: Orchestrates the full task lifecycle — starts browser, runs the agent loop, saves results. Acts as a Facade over Agent + Browser + Extractor.

### Browser Layer (`browser/`)
- **browser_controller.py**: Playwright wrapper with human-like behavior (random delays, realistic user agents). All CSS selectors are sanitized before interpolation into JavaScript to prevent injection attacks.

### Extractor Layer (`extractor/`)
- **data_extractor.py**: Extracts fields from pages via CSS selectors, parses HTML tables, and saves output in JSON/CSV/HTML formats. Sanitizes output filenames to prevent path traversal.

### API Layer (`api/`)
- **main.py**: FastAPI application with restrictive CORS, bounded in-memory task store (LRU eviction), and a premium dark-themed web dashboard. API keys are environment-only — never accepted in request bodies.

### Utils Layer (`utils/`)
- **logger.py**: Centralized logging factory with rotating file handlers. Configured once, not per-module.
- **helpers.py**: Pure utility functions — JSON parsing, CSS selector sanitization, URL validation, async retry decorator.

## Design Patterns Used

| Pattern | Where | Why |
|---------|-------|-----|
| **Singleton** | `config.settings` | Configuration parsed once, used everywhere |
| **Factory** | `parse_action()` | Maps LLM output to typed action models |
| **Facade** | `TaskRunner` | Hides 5-component coordination behind `run()` |
| **Strategy** | `AIAgent` | Decision-making is swappable (OpenAI → Anthropic → local) |
| **Sliding Window** | `_trim_history()` | Prevents unbounded conversation growth |
| **Retry + Backoff** | `@retry_async` | Handles transient network failures |
| **Bounded Cache** | `_TaskStore` | In-memory task store with LRU eviction |

## Security Model

1. **API keys**: Environment variables only — never in request bodies, logs, or git
2. **CSS injection**: All selectors sanitized before `page.evaluate()` calls
3. **CORS**: Restricted to configured origins (not wildcard)
4. **Path traversal**: Output filenames sanitized (only alphanumeric + hyphens)
5. **URL validation**: Only `http://` and `https://` protocols allowed
6. **Input limits**: Task descriptions capped at 2000 chars, selectors at 500 chars

## Data Flow

```mermaid
flowchart LR
    subgraph Input
        Task["Task Description"]
        URL["Start URL"]
    end

    subgraph Processing
        Agent["AIAgent (GPT-4)"]
        Browser["Browser (Playwright)"]
    end

    subgraph Output
        JSON_F["results.json"]
        CSV_F["results.csv"]
        HTML_F["report.html"]
    end

    Task --> Agent
    URL --> Browser
    Agent -->|actions| Browser
    Browser -->|page state| Agent
    Browser -->|HTML/text| Extractor
    Extractor --> JSON_F
    Extractor --> CSV_F
    Extractor --> HTML_F
```
