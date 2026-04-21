# API Reference

## Base URL

```
http://localhost:8000
```

---

## Authentication

The API uses server-side configuration for the OpenAI API key. Set `OPENAI_API_KEY` in your `.env` file — it is **never** sent in request bodies.

---

## Endpoints

### Health Check

```http
GET /health
```

**Response:**
```json
{
    "status": "healthy",
    "timestamp": "2024-04-09T12:00:00.000000",
    "version": "1.0.0",
    "api_key_configured": true,
    "message": ""
}
```

If `api_key_configured` is `false`, the `message` field contains setup instructions.

---

### Submit Task

```http
POST /api/tasks
Content-Type: application/json
```

**Request Body:**
```json
{
    "task": "Extract all product names and prices from the search results page",
    "url": "https://example.com/products",
    "output_format": "json"
}
```

| Field | Type | Required | Description |
|-------|------|----------|-------------|
| `task` | string | ✅ | Task description (3–2000 chars) |
| `url` | string | ✅ | Starting URL (must start with `http://` or `https://`) |
| `output_format` | string | ❌ | Output format: `json` (default), `csv`, `html` |

**Response (202):**
```json
{
    "task_id": "task_20240409_120000",
    "status": "queued",
    "message": "Task queued for execution"
}
```

**Validation Errors (422):**
```json
{
    "detail": [
        {
            "loc": ["body", "url"],
            "msg": "URL must start with http:// or https://",
            "type": "value_error"
        }
    ]
}
```

---

### Get Task Status

```http
GET /api/tasks/{task_id}
```

**Response:**
```json
{
    "task_id": "task_20240409_120000",
    "status": "running",
    "started_at": "2024-04-09T12:00:00.000000",
    "completed_at": null,
    "message": ""
}
```

**Status Values:** `queued`, `running`, `success`, `failed`, `error`

---

### Get Task Results

```http
GET /api/results/{task_id}
```

**Response (completed):**
```json
{
    "task_id": "task_20240409_120000",
    "status": "success",
    "data": {
        "products": [
            {"name": "Product A", "price": "$10.00"},
            {"name": "Product B", "price": "$20.00"}
        ]
    },
    "steps": [
        {"step": 1, "action": "navigate", "reason": "Go to products page", "success": true},
        {"step": 2, "action": "extract", "reason": "Get product data", "success": true},
        {"step": 3, "action": "done", "reason": "All products extracted", "success": true}
    ],
    "total_steps": 3,
    "output_file": "data/outputs/20240409_120000.json"
}
```

---

### Execute Custom Flow

```http
POST /api/flow
Content-Type: application/json
```

**Request Body:**
```json
{
    "url": "https://example.com",
    "steps": [
        {"action": "click", "selector": "#login-button"},
        {"action": "type", "selector": "#username", "text": "user@example.com"},
        {"action": "click", "selector": "#submit"}
    ]
}
```

---

### List Tasks

```http
GET /api/tasks?status=running
```

**Response:**
```json
{
    "tasks": [
        {"task_id": "task_20240409_120000", "status": "running", "started_at": "..."},
        {"task_id": "task_20240409_115500", "status": "success", "started_at": "..."}
    ]
}
```

---

## Interactive Docs

- **Swagger UI**: [http://localhost:8000/docs](http://localhost:8000/docs)
- **ReDoc**: [http://localhost:8000/redoc](http://localhost:8000/redoc)
