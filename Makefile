# ─── AI Web Agent Makefile ───────────────────────────────────
# Run common tasks with simple commands:
#   make install    → Install dependencies
#   make test       → Run test suite
#   make serve      → Start API server
#   make docker     → Build & run via Docker

.PHONY: install test serve lint clean docker help

help: ## Show this help
	@grep -E '^[a-zA-Z_-]+:.*?## .*$$' $(MAKEFILE_LIST) | sort | awk 'BEGIN {FS = ":.*?## "}; {printf "\033[36m%-15s\033[0m %s\n", $$1, $$2}'

install: ## Install all dependencies and Playwright
	pip install -r requirements.txt
	playwright install chromium
	@echo "✓ Dependencies installed. Copy .env.example to .env and add your API key."

test: ## Run all tests with verbose output
	python -m pytest tests/ -v --tb=short

test-cov: ## Run tests with coverage report
	python -m pytest tests/ -v --cov --cov-report=term-missing

serve: ## Start the API server (default: port 8000)
	python run.py serve --reload

lint: ## Run code quality checks
	python -m py_compile config/settings.py
	python -m py_compile agent/agent_core.py
	python -m py_compile agent/task_runner.py
	python -m py_compile browser/browser_controller.py
	python -m py_compile extractor/data_extractor.py
	python -m py_compile api/main.py
	@echo "✓ All modules compile successfully"

clean: ## Remove cache files and build artifacts
	find . -type d -name __pycache__ -exec rm -rf {} + 2>/dev/null || true
	find . -type f -name "*.pyc" -delete 2>/dev/null || true
	rm -rf .pytest_cache .coverage htmlcov
	@echo "✓ Cleaned"

docker: ## Build and run with Docker Compose
	docker compose up --build -d
	@echo "✓ Running at http://localhost:8000"

docker-stop: ## Stop Docker containers
	docker compose down
