"""
FastAPI Backend — REST API and web dashboard for the AI Web Agent.

KEY FIXES from original:
- CORS restricted to configured origins instead of wildcard ["*"] [C2]
- API key removed from request body — env-only [C3]
- Dashboard HTML extracted to separate template method [M8]
- Proper input validation via Pydantic models with field constraints
- Single logging configuration (removed duplicate setup) [M7]
- In-memory task store has size limit to prevent unbounded growth [M9]
- Uses centralized settings instead of scattered os.getenv() [M12/M13]
- Health endpoint reports API key status for debugging [C5]
"""

from __future__ import annotations

import logging
from collections import OrderedDict
from datetime import datetime
from typing import Any, Dict, List, Optional

from fastapi import BackgroundTasks, FastAPI, HTTPException, Query
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import HTMLResponse

from config import settings
from models.api import (
    FlowSubmitRequest,
    HealthResponse,
    TaskResultResponse,
    TaskSubmitRequest,
    TaskSubmitResponse,
    TaskStatusResponse,
)
from models.domain import TaskRecord, TaskStatus

logger = logging.getLogger(__name__)

# ─── FastAPI Application ─────────────────────────────────────────────

app = FastAPI(
    title=settings.app_name + " API",
    description="Autonomous web interaction and intelligent data extraction system",
    version=settings.app_version,
)

# CORS middleware — restricted to configured origins
# PATTERN: Principle of Least Privilege
# WHY: The original used allow_origins=["*"] which lets ANY website make
#      authenticated requests to this API. This enables CSRF and data
#      exfiltration. Only allow origins you explicitly trust.
app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origins,
    allow_credentials=True,
    allow_methods=["GET", "POST"],
    allow_headers=["*"],
)


# ─── Task Storage ────────────────────────────────────────────────────
# PATTERN: Bounded Cache with LRU Eviction
# WHY: The original TASKS = {} dict grew without limit — every task ever
#      submitted stayed in memory forever. This bounded OrderedDict evicts
#      the oldest tasks when the limit is reached. In production, replace
#      with Redis or a database.
_MAX_STORED_TASKS = 100


class _TaskStore:
    """Bounded in-memory task store with LRU eviction."""

    def __init__(self, max_size: int = _MAX_STORED_TASKS) -> None:
        self._store: OrderedDict[str, TaskRecord] = OrderedDict()
        self._max_size = max_size

    def add(self, task: TaskRecord) -> None:
        """Add a task, evicting the oldest if at capacity."""
        if len(self._store) >= self._max_size:
            evicted_id, _ = self._store.popitem(last=False)
            logger.debug("Evicted oldest task from store: %s", evicted_id)
        self._store[task.task_id] = task

    def get(self, task_id: str) -> Optional[TaskRecord]:
        """Get a task by ID, or None if not found."""
        return self._store.get(task_id)

    def update(self, task_id: str, **kwargs: Any) -> None:
        """Update fields on an existing task."""
        task = self._store.get(task_id)
        if task:
            for key, value in kwargs.items():
                if hasattr(task, key):
                    setattr(task, key, value)

    def list_all(self, status_filter: Optional[str] = None) -> List[dict]:
        """List all tasks, optionally filtered by status."""
        results = []
        for task_id, record in self._store.items():
            if status_filter is None or record.status.value == status_filter:
                results.append({
                    "task_id": task_id,
                    "status": record.status.value,
                    "started_at": record.started_at,
                })
        return results


task_store = _TaskStore()


# ─── Routes ──────────────────────────────────────────────────────────

@app.get("/", response_class=HTMLResponse)
async def root() -> str:
    """Serve the web dashboard."""
    return _render_dashboard()


@app.get("/health", response_model=HealthResponse)
async def health_check() -> HealthResponse:
    """
    Health check endpoint.

    Reports whether the API is running and whether an API key is configured.
    This helps users diagnose "why isn't it working?" without exposing secrets.
    """
    has_key = settings.has_api_key
    message = ""
    if not has_key:
        message = (
            "OpenAI API key not configured. "
            "Set OPENAI_API_KEY in your .env file to enable AI features. "
            "Get a key at https://platform.openai.com/api-keys"
        )

    return HealthResponse(
        status="healthy",
        timestamp=datetime.now().isoformat(),
        version=settings.app_version,
        api_key_configured=has_key,
        message=message,
    )



@app.get("/api/providers")
async def get_providers() -> dict:
    """Get status of all LLM providers in the fallback chain."""
    from llm import create_fallback_chain
    chain = create_fallback_chain()
    return {
        "providers": chain.get_provider_status(),
        "fallback_chain": settings.llm_fallback_chain,
        "configured": settings.configured_providers,
    }


@app.post("/api/tasks", response_model=TaskSubmitResponse)
async def submit_task(
    request: TaskSubmitRequest,
    background_tasks: BackgroundTasks,
) -> TaskSubmitResponse:
    """Submit a new web extraction task for background execution."""
    task_id = f"task_{datetime.now().strftime('%Y%m%d_%H%M%S')}"

    record = TaskRecord(
        task_id=task_id,
        status=TaskStatus.QUEUED,
        task_description=request.task,
        url=request.url,
        output_format=request.output_format,
    )
    task_store.add(record)

    # Run task in background
    background_tasks.add_task(
        _run_task_background,
        task_id,
        request.task,
        request.url,
        request.output_format,
    )

    logger.info("Task %s submitted: %s", task_id, request.task[:100])

    return TaskSubmitResponse(
        task_id=task_id,
        status="queued",
        message="Task queued for execution",
    )


@app.get("/api/tasks/{task_id}", response_model=TaskStatusResponse)
async def get_task_status(task_id: str) -> TaskStatusResponse:
    """Get the current status of a task."""
    record = task_store.get(task_id)
    if not record:
        raise HTTPException(status_code=404, detail=f"Task '{task_id}' not found")

    return TaskStatusResponse(
        task_id=task_id,
        status=record.status.value,
        started_at=record.started_at,
        completed_at=record.completed_at,
        message=record.message,
    )


@app.get("/api/results/{task_id}", response_model=TaskResultResponse)
async def get_task_results(task_id: str) -> TaskResultResponse:
    """Get the results of a completed task."""
    record = task_store.get(task_id)
    if not record:
        raise HTTPException(status_code=404, detail=f"Task '{task_id}' not found")

    if record.status in (TaskStatus.RUNNING, TaskStatus.QUEUED):
        return TaskResultResponse(
            task_id=task_id,
            status=record.status.value,
            data={},
            steps=[],
            total_steps=0,
            output_file="",
        )

    result = record.result
    if result:
        return TaskResultResponse(
            task_id=task_id,
            status=record.status.value,
            data=result.data,
            steps=[step.model_dump() for step in result.steps],
            total_steps=result.total_steps,
            output_file=result.output_file,
        )

    return TaskResultResponse(
        task_id=task_id,
        status=record.status.value,
    )


@app.post("/api/flow")
async def execute_flow(
    request: FlowSubmitRequest,
    background_tasks: BackgroundTasks,
) -> dict:
    """Execute a predefined flow of browser actions (no AI)."""
    task_id = f"flow_{datetime.now().strftime('%Y%m%d_%H%M%S')}"

    record = TaskRecord(
        task_id=task_id,
        status=TaskStatus.QUEUED,
        task_description="Custom flow",
        url=request.url,
    )
    task_store.add(record)

    background_tasks.add_task(
        _run_flow_background, task_id, request.url, request.steps
    )

    return {"task_id": task_id, "status": "queued"}


@app.get("/api/tasks")
async def list_tasks(
    status: Optional[str] = Query(None, description="Filter by status"),
) -> dict:
    """List all tasks, optionally filtered by status."""
    return {"tasks": task_store.list_all(status_filter=status)}


# ─── Background Task Execution ──────────────────────────────────────

async def _run_task_background(
    task_id: str,
    task: str,
    url: str,
    output_format: str,
) -> None:
    """Run a task in the background and update the task store."""
    from agent.task_runner import TaskRunner
    from models.domain import TaskResult as TaskResultModel

    try:
        task_store.update(task_id, status=TaskStatus.RUNNING)
        logger.info("Starting background task %s", task_id)

        runner = TaskRunner()
        raw_result = await runner.run(
            task=task,
            start_url=url,
            output_format=output_format,
        )

        result = TaskResultModel(**raw_result)
        task_store.update(
            task_id,
            status=TaskStatus(result.status),
            result=result,
            completed_at=datetime.now().isoformat(),
        )

        logger.info("Task %s completed: %s", task_id, result.status)

    except Exception as exc:
        logger.error("Task %s failed: %s", task_id, exc)
        task_store.update(
            task_id,
            status=TaskStatus.ERROR,
            message=str(exc),
            completed_at=datetime.now().isoformat(),
        )


async def _run_flow_background(
    task_id: str,
    url: str,
    steps: List[Dict],
) -> None:
    """Run a custom flow in the background."""
    from agent.task_runner import TaskRunner

    try:
        task_store.update(task_id, status=TaskStatus.RUNNING)
        logger.info("Starting background flow %s", task_id)

        runner = TaskRunner()
        result = await runner.run_with_custom_flow(
            flow_steps=steps,
            start_url=url,
        )

        task_store.update(
            task_id,
            status=TaskStatus.SUCCESS,
            completed_at=datetime.now().isoformat(),
        )

        logger.info("Flow %s completed", task_id)

    except Exception as exc:
        logger.error("Flow %s failed: %s", task_id, exc)
        task_store.update(
            task_id,
            status=TaskStatus.ERROR,
            message=str(exc),
            completed_at=datetime.now().isoformat(),
        )


# ─── Dashboard HTML ─────────────────────────────────────────────────
# PATTERN: Extract Method / Template Separation
# WHY: The original embedded 130 lines of HTML inside the root() handler.
#      Extracting it into a separate function makes both the route handler
#      and the HTML independently readable and modifiable.

def _render_dashboard() -> str:
    """Render the web dashboard HTML."""
    api_key_warning = ""
    if not settings.has_api_key:
        api_key_warning = """
        <div class="alert">
            <strong>⚠️ API Key Not Configured</strong>
            <p>Set <code>OPENAI_API_KEY</code> in your <code>.env</code> file to enable AI-powered extraction.</p>
            <p>Get a key at <a href="https://platform.openai.com/api-keys" target="_blank">platform.openai.com</a></p>
        </div>"""

    return f"""<!DOCTYPE html>
<html lang="en">
<head>
    <meta charset="utf-8">
    <meta name="viewport" content="width=device-width, initial-scale=1">
    <title>{settings.app_name} Dashboard</title>
    <link rel="preconnect" href="https://fonts.googleapis.com">
    <link href="https://fonts.googleapis.com/css2?family=Inter:wght@400;500;600;700&display=swap" rel="stylesheet">
    <style>
        :root {{
            --bg-primary: #0f0f1a;
            --bg-secondary: #1a1a2e;
            --bg-card: #16213e;
            --accent: #e94560;
            --accent-hover: #ff6b81;
            --text-primary: #eaeaea;
            --text-secondary: #a0a0b0;
            --border: #2a2a4a;
            --success: #4caf50;
            --error: #f44336;
        }}
        * {{ margin: 0; padding: 0; box-sizing: border-box; }}
        body {{
            font-family: 'Inter', -apple-system, BlinkMacSystemFont, sans-serif;
            background: var(--bg-primary);
            color: var(--text-primary);
            min-height: 100vh;
        }}
        .container {{ max-width: 900px; margin: 0 auto; padding: 40px 20px; }}
        header {{
            text-align: center; margin-bottom: 40px;
            animation: fadeIn 0.6s ease;
        }}
        header h1 {{
            font-size: 2.4em; font-weight: 700;
            background: linear-gradient(135deg, var(--accent), #ff6b81);
            -webkit-background-clip: text; -webkit-text-fill-color: transparent;
            margin-bottom: 8px;
        }}
        header p {{ color: var(--text-secondary); font-size: 1.1em; }}
        .card {{
            background: var(--bg-card);
            border-radius: 12px;
            padding: 28px;
            margin-bottom: 24px;
            border: 1px solid var(--border);
            animation: slideUp 0.5s ease;
        }}
        .card h2 {{
            font-size: 1.2em; font-weight: 600;
            margin-bottom: 20px; color: var(--accent);
        }}
        .alert {{
            background: rgba(233, 69, 96, 0.1);
            border: 1px solid var(--accent);
            border-radius: 8px;
            padding: 16px 20px;
            margin-bottom: 24px;
            animation: fadeIn 0.6s ease;
        }}
        .alert strong {{ color: var(--accent); }}
        .alert p {{ color: var(--text-secondary); margin-top: 6px; font-size: 0.9em; }}
        .alert a {{ color: var(--accent-hover); }}
        .alert code {{ background: rgba(255,255,255,0.1); padding: 2px 6px; border-radius: 4px; font-size: 0.85em; }}
        .form-group {{ margin-bottom: 18px; }}
        label {{ display: block; margin-bottom: 6px; font-weight: 500; font-size: 0.9em; color: var(--text-secondary); }}
        input, textarea, select {{
            width: 100%; padding: 12px 14px;
            background: var(--bg-secondary);
            border: 1px solid var(--border);
            border-radius: 8px;
            color: var(--text-primary);
            font-family: inherit; font-size: 0.95em;
            transition: border-color 0.2s;
        }}
        input:focus, textarea:focus, select:focus {{
            outline: none;
            border-color: var(--accent);
            box-shadow: 0 0 0 3px rgba(233, 69, 96, 0.15);
        }}
        textarea {{ resize: vertical; min-height: 80px; }}
        select {{ cursor: pointer; }}
        button {{
            background: linear-gradient(135deg, var(--accent), #c0392b);
            color: white;
            padding: 12px 28px;
            border: none;
            border-radius: 8px;
            cursor: pointer;
            font-family: inherit;
            font-size: 1em;
            font-weight: 600;
            transition: transform 0.15s, box-shadow 0.15s;
        }}
        button:hover {{
            transform: translateY(-1px);
            box-shadow: 0 4px 15px rgba(233, 69, 96, 0.3);
        }}
        button:active {{ transform: translateY(0); }}
        button:disabled {{
            opacity: 0.5; cursor: not-allowed;
            transform: none; box-shadow: none;
        }}
        #result {{
            margin-top: 20px;
            border-radius: 8px;
            overflow: hidden;
            transition: all 0.3s ease;
        }}
        .result-box {{
            padding: 16px 20px;
            border-radius: 8px;
            animation: fadeIn 0.3s ease;
        }}
        .result-box.success {{ background: rgba(76, 175, 80, 0.1); border-left: 4px solid var(--success); }}
        .result-box.error {{ background: rgba(244, 67, 54, 0.1); border-left: 4px solid var(--error); }}
        .result-box.loading {{ background: rgba(233, 69, 96, 0.1); border-left: 4px solid var(--accent); }}
        .result-box pre {{
            background: var(--bg-secondary);
            padding: 14px;
            border-radius: 6px;
            overflow-x: auto;
            margin-top: 10px;
            font-size: 0.85em;
            color: #a8dadc;
        }}
        .api-grid {{
            display: grid;
            grid-template-columns: repeat(auto-fit, minmax(180px, 1fr));
            gap: 12px;
        }}
        .api-link {{
            display: block;
            padding: 14px;
            background: var(--bg-secondary);
            border-radius: 8px;
            text-decoration: none;
            color: var(--accent);
            font-weight: 500;
            text-align: center;
            border: 1px solid var(--border);
            transition: all 0.2s;
        }}
        .api-link:hover {{
            background: var(--accent);
            color: white;
            border-color: var(--accent);
            transform: translateY(-2px);
        }}
        .endpoints li {{
            padding: 8px 0;
            color: var(--text-secondary);
            font-size: 0.9em;
        }}
        .endpoints strong {{ color: var(--text-primary); }}
        @keyframes fadeIn {{ from {{ opacity: 0; }} to {{ opacity: 1; }} }}
        @keyframes slideUp {{ from {{ opacity: 0; transform: translateY(20px); }} to {{ opacity: 1; transform: translateY(0); }} }}
    </style>
</head>
<body>
    <div class="container">
        <header>
            <h1>🤖 {settings.app_name}</h1>
            <p>Autonomous web interaction and intelligent data extraction</p>
        </header>

        {api_key_warning}

        <div class="card">
            <h2>🚀 Submit Task</h2>
            <form onsubmit="submitTask(event)" id="taskForm">
                <div class="form-group">
                    <label for="task">Task Description</label>
                    <textarea id="task" placeholder="e.g., Extract product names and prices from the search results page" required></textarea>
                </div>
                <div class="form-group">
                    <label for="url">Starting URL</label>
                    <input type="url" id="url" placeholder="https://example.com/products" required>
                </div>
                <div class="form-group">
                    <label for="format">Output Format</label>
                    <select id="format">
                        <option value="json">JSON</option>
                        <option value="csv">CSV</option>
                        <option value="html">HTML Report</option>
                    </select>
                </div>
                <button type="submit" id="submitBtn">Submit Task</button>
            </form>
            <div id="result"></div>
        </div>

        <div class="card">
            <h2>📚 API Documentation</h2>
            <div class="api-grid">
                <a href="/docs" class="api-link">Swagger UI</a>
                <a href="/redoc" class="api-link">ReDoc</a>
                <a href="/health" class="api-link">Health Check</a>
            </div>
        </div>

        <div class="card">
            <h2>📖 Endpoints</h2>
            <ul class="endpoints" style="list-style: none;">
                <li>📝 <strong>POST /api/tasks</strong> — Submit extraction task</li>
                <li>🔍 <strong>GET /api/tasks/{{task_id}}</strong> — Check task status</li>
                <li>📊 <strong>GET /api/results/{{task_id}}</strong> — Get task results</li>
                <li>🔄 <strong>POST /api/flow</strong> — Execute custom flow</li>
                <li>📋 <strong>GET /api/tasks</strong> — List all tasks</li>
                <li>✅ <strong>GET /health</strong> — Health check</li>
            </ul>
        </div>
    </div>

    <script>
        const submitBtn = document.getElementById('submitBtn');

        async function submitTask(event) {{
            event.preventDefault();
            const task = document.getElementById('task').value.trim();
            const url = document.getElementById('url').value.trim();
            const format = document.getElementById('format').value;
            const resultDiv = document.getElementById('result');

            submitBtn.disabled = true;
            submitBtn.textContent = 'Submitting...';
            resultDiv.innerHTML = '<div class="result-box loading"><strong>⏳ Submitting task...</strong></div>';

            try {{
                const response = await fetch('/api/tasks', {{
                    method: 'POST',
                    headers: {{ 'Content-Type': 'application/json' }},
                    body: JSON.stringify({{ task, url, output_format: format }})
                }});
                const data = await response.json();

                if (response.ok) {{
                    resultDiv.innerHTML = `<div class="result-box success"><strong>✅ Task Submitted</strong><br>Task ID: ${{data.task_id}}<br>Status: ${{data.status}}</div>`;
                    pollTaskStatus(data.task_id);
                }} else {{
                    const detail = data.detail || JSON.stringify(data);
                    resultDiv.innerHTML = `<div class="result-box error"><strong>❌ Error</strong><br>${{detail}}</div>`;
                }}
            }} catch (error) {{
                resultDiv.innerHTML = `<div class="result-box error"><strong>❌ Network Error</strong><br>${{error.message}}</div>`;
            }} finally {{
                submitBtn.disabled = false;
                submitBtn.textContent = 'Submit Task';
            }}
        }}

        async function pollTaskStatus(taskId) {{
            const resultDiv = document.getElementById('result');
            try {{
                const response = await fetch(`/api/results/${{taskId}}`);
                const data = await response.json();

                if (data.status === 'success') {{
                    resultDiv.innerHTML = `<div class="result-box success"><strong>✅ Task Complete</strong><pre>${{JSON.stringify(data.data, null, 2)}}</pre></div>`;
                }} else if (data.status === 'failed' || data.status === 'error') {{
                    resultDiv.innerHTML = `<div class="result-box error"><strong>❌ Task ${{data.status}}</strong><br>Check server logs for details.</div>`;
                }} else {{
                    resultDiv.innerHTML = `<div class="result-box loading"><strong>⏳ Status: ${{data.status}}</strong><br>Polling for results...</div>`;
                    setTimeout(() => pollTaskStatus(taskId), 3000);
                }}
            }} catch (error) {{
                setTimeout(() => pollTaskStatus(taskId), 3000);
            }}
        }}
    </script>
</body>
</html>"""


if __name__ == "__main__":
    import uvicorn
    uvicorn.run(
        app,
        host=settings.api_host,
        port=settings.api_port,
    )
