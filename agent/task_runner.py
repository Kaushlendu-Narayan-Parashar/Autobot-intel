"""
Task Runner — Orchestrates the full agent automation loop.

Coordinates: AIAgent (decides) → BrowserController (executes) → DataExtractor (formats)

KEY FIXES from original:
- Uses config.settings instead of os.getenv() [M12/M13]
- Uses typed StepLog and TaskResult models instead of raw dicts
- Proper error handling with structured results
- Removed redundant load_dotenv() call
"""

from __future__ import annotations

import logging
from datetime import datetime
from pathlib import Path
from typing import Any, Dict, List, Optional

from config import settings
from agent.agent_core import AIAgent
from browser.browser_controller import BrowserController
from extractor.data_extractor import DataExtractor
from models.domain import StepLog, TaskResult, TaskStatus

logger = logging.getLogger(__name__)


class TaskRunner:
    """
    Main orchestration class for browser automation tasks.

    PATTERN: Facade Pattern
    WHY: The caller (CLI or API) says "run this task" and doesn't need to
         know about the 5 internal components (agent, browser, extractor,
         file I/O, error handling). This class hides that complexity behind
         a simple run() method.
    HOW TO RECOGNIZE: When a common workflow requires coordinating 3+ objects,
         wrap it in a Facade with a single entry point.
    """

    def __init__(self, api_key: Optional[str] = None) -> None:
        """
        Initialize the task runner with all required components.

        Args:
            api_key: Optional OpenAI API key override
        """
        self._agent = AIAgent(api_key=api_key)
        self._browser = BrowserController()
        self._extractor = DataExtractor()
        self._output_dir = Path(settings.data_output_dir)
        self._output_dir.mkdir(parents=True, exist_ok=True)

    # Expose for testing
    @property
    def agent(self) -> AIAgent:
        """The AI decision-making agent."""
        return self._agent

    @property
    def browser(self) -> BrowserController:
        """The browser automation controller."""
        return self._browser

    @property
    def extractor(self) -> DataExtractor:
        """The data extraction and formatting engine."""
        return self._extractor

    async def run(
        self,
        task: str,
        start_url: str,
        output_schema: Optional[dict] = None,
        output_format: str = "json",
    ) -> dict[str, Any]:
        """
        Run a full task from start to finish.

        Args:
            task: Natural language description of what to extract/do
            start_url: URL to start browsing from
            output_schema: Optional dict describing expected output fields
            output_format: Output format (json, csv, html)

        Returns:
            Dict with status, data, steps taken, and output file path.
            Never raises — errors are captured in the result.
        """
        # Input validation
        if not task or not task.strip():
            return TaskResult(
                status=TaskStatus.FAILED.value,
                task=task or "",
                error_message="Task description cannot be empty",
            ).model_dump()

        if not start_url or not start_url.strip():
            return TaskResult(
                status=TaskStatus.FAILED.value,
                task=task,
                error_message="Start URL cannot be empty",
            ).model_dump()

        run_id = datetime.now().strftime("%Y%m%d_%H%M%S")
        logger.info("[%s] Starting task: %s", run_id, task)
        logger.info("[%s] Starting URL: %s", run_id, start_url)

        self._agent.reset()
        extracted_data: Dict[str, Any] = {}
        steps_log: List[StepLog] = []
        status = TaskStatus.RUNNING.value

        try:
            await self._browser.start()
            nav_success = await self._browser.navigate(start_url)
            if not nav_success:
                logger.error("[%s] Failed to navigate to start URL: %s", run_id, start_url)
                return TaskResult(
                    status=TaskStatus.FAILED.value,
                    task=task,
                    run_id=run_id,
                    error_message=f"Could not navigate to {start_url}",
                ).model_dump()

            status = await self._execute_agent_loop(
                task, run_id, extracted_data, steps_log
            )

        except Exception as exc:
            logger.error("[%s] Task execution error: %s", run_id, exc)
            status = TaskStatus.ERROR.value
            extracted_data = {"error": str(exc)}

        finally:
            await self._browser.stop()

        # Save results to file
        output_file = self._save_results(
            run_id, extracted_data, steps_log, output_format
        )

        result = TaskResult(
            status=status,
            task=task,
            run_id=run_id,
            data=extracted_data,
            steps=steps_log,
            total_steps=self._agent.step_count,
            output_file=output_file,
        )

        logger.info("[%s] Task completed with status: %s", run_id, status)
        return result.model_dump()

    async def _execute_agent_loop(
        self,
        task: str,
        run_id: str,
        extracted_data: Dict[str, Any],
        steps_log: List[StepLog],
    ) -> str:
        """
        Execute the core agent decision loop.

        Extracted from run() to keep the main method focused on setup/teardown
        and this method focused on the decision loop.

        PATTERN: Extract Method (Single Responsibility)
        WHY: The original run() was a single 70+ line method doing setup,
             the loop, error handling, and result saving. Breaking out the
             loop makes each piece independently testable and readable.

        Returns:
            Final task status string
        """
        while True:
            # Observe: Get current page state
            page_state = await self._browser.get_page_state()
            page_state["extracted_data"] = extracted_data

            # Reason: Ask agent what to do
            action_data = self._agent.decide_action(task, page_state)
            action_type = action_data.get("action", "unknown")

            # Log the step
            step_entry = StepLog(
                step=self._agent.step_count,
                action=action_type,
                reason=action_data.get("reason", ""),
                url=page_state.get("url"),
            )
            steps_log.append(step_entry)
            logger.info(
                "[%s] Step %d: %s — %s",
                run_id,
                self._agent.step_count,
                action_type,
                action_data.get("reason", "")[:100],
            )

            # Act: Execute the decided action
            if action_type == "done":
                result_data = action_data.get("result", {})
                if isinstance(result_data, dict):
                    extracted_data.update(result_data)
                return TaskStatus.SUCCESS.value

            if action_type == "fail":
                logger.warning(
                    "[%s] Agent failed: %s",
                    run_id,
                    action_data.get("reason", "Unknown"),
                )
                return TaskStatus.FAILED.value

            # Execute browser action
            success = await self._execute_browser_action(
                action_type, action_data, extracted_data
            )
            self._agent.report_result(action_type, success)

    async def _execute_browser_action(
        self,
        action_type: str,
        action_data: dict[str, Any],
        extracted_data: Dict[str, Any],
    ) -> bool:
        """
        Execute a single browser action based on agent's decision.

        Args:
            action_type: Action type string
            action_data: Full action data from agent
            extracted_data: Accumulated extracted data (mutated in place for extract)

        Returns:
            True if action succeeded, False otherwise
        """
        try:
            if action_type == "navigate":
                url = action_data.get("url", "")
                return await self._browser.navigate(url)

            elif action_type == "click":
                selector = action_data.get("selector", "")
                return await self._browser.click(selector)

            elif action_type == "type":
                selector = action_data.get("selector", "")
                text = action_data.get("text", "")
                return await self._browser.type_text(selector, text)

            elif action_type == "scroll":
                direction = action_data.get("direction", "down")
                amount = action_data.get("amount", 300)
                return await self._browser.scroll(direction, amount)

            elif action_type == "extract":
                fields = action_data.get("fields", {})
                extracted = await self._extractor.extract_fields(
                    self._browser, fields
                )
                extracted_data.update(extracted)
                self._agent.report_result(
                    "extract", True, f"Extracted {len(extracted)} fields"
                )
                return True

            else:
                logger.warning("Unknown action type: %s", action_type)
                return False

        except Exception as exc:
            logger.error("Browser action '%s' failed: %s", action_type, exc)
            return False

    def _save_results(
        self,
        run_id: str,
        data: dict,
        steps: List[StepLog],
        output_format: str,
    ) -> str:
        """
        Save task results to the configured output directory.

        Args:
            run_id: Unique task run ID
            data: Extracted data
            steps: Steps log
            output_format: Output format (json, csv, html)

        Returns:
            Path to the output file
        """
        result_data = {
            "run_id": run_id,
            "timestamp": datetime.now().isoformat(),
            "data": data,
            "steps": [step.model_dump() for step in steps],
        }

        output_file = self._extractor.get_output_path(run_id, output_format)

        if output_format == "csv" and isinstance(data, list):
            self._extractor.save_as_csv(data, output_file)
        elif output_format == "html":
            self._extractor.save_as_html(
                result_data, output_file, f"Task Results — {run_id}"
            )
        else:
            # Default to JSON for any format
            self._extractor.save_as_json(result_data, output_file)

        return output_file

    async def run_with_custom_flow(
        self,
        flow_steps: list[dict[str, Any]],
        start_url: str,
    ) -> dict[str, Any]:
        """
        Run a predefined flow of browser actions without using the AI agent.

        Useful for testing specific sequences or automating known workflows.

        Args:
            flow_steps: List of action dicts to execute in order
            start_url: URL to start from

        Returns:
            Dict with run_id, extracted data, and step logs
        """
        if not flow_steps:
            return {
                "run_id": "",
                "data": {},
                "steps": [],
                "error": "No flow steps provided",
            }

        run_id = datetime.now().strftime("%Y%m%d_%H%M%S")
        logger.info("[%s] Starting custom flow task", run_id)

        extracted_data: Dict[str, Any] = {}
        steps_log: List[dict] = []

        try:
            await self._browser.start()
            await self._browser.navigate(start_url)

            for step_idx, action in enumerate(flow_steps, 1):
                action_type = action.get("action", "unknown")
                logger.info("[%s] Step %d: Executing %s", run_id, step_idx, action_type)

                success = await self._execute_browser_action(
                    action_type, action, extracted_data
                )

                steps_log.append({
                    "step": step_idx,
                    "action": action_type,
                    "success": success,
                })

        except Exception as exc:
            logger.error("[%s] Custom flow error: %s", run_id, exc)

        finally:
            await self._browser.stop()

        return {
            "run_id": run_id,
            "data": extracted_data,
            "steps": steps_log,
        }
