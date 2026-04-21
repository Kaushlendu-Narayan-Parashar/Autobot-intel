"""
CLI — Run the AI Web Agent from the command line.

Usage:
    python run.py --task "Extract product data" --url "https://example.com"
    python run.py serve --port 8000
    python run.py test-browser --url "https://example.com"

KEY FIXES from original:
- Removed duplicate `import sys` [M6]
- Removed load_dotenv() (handled by config.settings) [M12]
- Added API key check with helpful guidance [C5]
- Uses config.settings for all configuration [M13]
"""

from __future__ import annotations

import asyncio
import json
import logging
import sys
from pathlib import Path
from typing import Optional

import typer
from rich import print as rprint
from rich.console import Console
from rich.panel import Panel
from rich.progress import Progress, SpinnerColumn, TextColumn
from rich.table import Table

# Ensure project root is on path for imports
sys.path.insert(0, str(Path(__file__).parent))

from config import settings
from utils.logger import setup_logging

# Setup module logger
logger = setup_logging("run")

app = typer.Typer(
    help="AI Web Agent — Autonomous web interaction & data extraction",
    no_args_is_help=True,
)
console = Console()


def _check_default_command() -> None:
    """Auto-insert 'run' command when -t and -u are provided without a command."""
    args = sys.argv[1:]
    commands = {"run", "custom-flow", "test-browser", "serve", "--help", "-h"}
    if (
        args
        and args[0] not in commands
        and ("-t" in args or "--task" in args)
        and ("-u" in args or "--url" in args)
    ):
        sys.argv = [sys.argv[0], "run"] + args


_check_default_command()


@app.command()
def run(
    task: str = typer.Option(..., "--task", "-t", help="Task description"),
    url: str = typer.Option(..., "--url", "-u", help="Start URL"),
    output: str = typer.Option("json", "--output", "-o", help="Output format: json, csv, html"),
    verbose: bool = typer.Option(False, "--verbose", "-v", help="Show detailed logs"),
    save_path: Optional[str] = typer.Option(None, "--save", "-s", help="Path to save output"),
) -> None:
    """Run an AI web agent task to extract data from a website."""
    if verbose:
        logging.getLogger().setLevel(logging.DEBUG)

    # Check for API key before starting
    if not settings.has_api_key:
        console.print(Panel(
            "[bold red]OpenAI API key not configured[/bold red]\n\n"
            "Set OPENAI_API_KEY in your .env file:\n"
            "  1. Copy .env.example to .env\n"
            "  2. Add your key: OPENAI_API_KEY=sk-your-key-here\n"
            "  3. Get a key at https://platform.openai.com/api-keys",
            title="[bold]Configuration Required[/bold]",
            border_style="red",
        ))
        raise typer.Exit(code=1)

    console.print(Panel(
        f"[bold cyan]Task:[/bold cyan] {task}\n[bold cyan]URL:[/bold cyan] {url}",
        title="[bold]AI Web Agent[/bold]",
        border_style="blue",
    ))

    async def _run() -> dict:
        from agent.task_runner import TaskRunner

        runner = TaskRunner()

        with Progress(
            SpinnerColumn(),
            TextColumn("[progress.description]{task.description}"),
            console=console,
        ) as progress:
            progress_task = progress.add_task("Executing task...", total=None)

            result = await runner.run(
                task=task,
                start_url=url,
                output_format=output,
            )

            progress.update(progress_task, completed=True, description="Task completed!")

        _display_results(result, save_path)
        return result

    asyncio.run(_run())


@app.command()
def custom_flow(
    flow_file: str = typer.Option("flow.json", "--flow", "-f", help="JSON file with flow steps"),
    url: str = typer.Option(..., "--url", "-u", help="Start URL"),
    verbose: bool = typer.Option(False, "--verbose", "-v", help="Show detailed logs"),
) -> None:
    """Run a predefined sequence of browser actions from a JSON file."""
    if verbose:
        logging.getLogger().setLevel(logging.DEBUG)

    try:
        flow_path = Path(flow_file)
        if not flow_path.exists():
            console.print(f"[red]Flow file not found: {flow_file}[/red]")
            raise typer.Exit(code=1)

        with open(flow_path, "r", encoding="utf-8") as f:
            flow_steps = json.load(f)

        if not isinstance(flow_steps, list) or not flow_steps:
            console.print("[red]Flow file must contain a non-empty JSON array[/red]")
            raise typer.Exit(code=1)

    except json.JSONDecodeError as exc:
        console.print(f"[red]Invalid JSON in flow file: {exc}[/red]")
        raise typer.Exit(code=1)

    console.print(Panel(
        f"[bold cyan]Flow File:[/bold cyan] {flow_file}\n[bold cyan]URL:[/bold cyan] {url}",
        title="[bold]Custom Flow[/bold]",
        border_style="blue",
    ))

    async def _run() -> dict:
        from agent.task_runner import TaskRunner

        runner = TaskRunner()

        with Progress(
            SpinnerColumn(),
            TextColumn("[progress.description]{task.description}"),
            console=console,
        ) as progress:
            progress_task = progress.add_task("Executing flow...", total=None)

            result = await runner.run_with_custom_flow(
                flow_steps=flow_steps,
                start_url=url,
            )

            progress.update(progress_task, completed=True, description="Flow completed!")

        console.print("\n[bold green]Results:[/bold green]")
        if result.get("data"):
            console.print_json(data=result["data"])
        else:
            console.print("[yellow]No data extracted[/yellow]")

        return result

    asyncio.run(_run())


@app.command()
def test_browser(
    url: str = typer.Option(
        "https://example.com", "--url", "-u", help="URL to test"
    ),
) -> None:
    """Test browser connection and page loading."""
    console.print(f"[cyan]Testing browser with URL: {url}[/cyan]")

    async def _test() -> None:
        from browser.browser_controller import BrowserController

        browser = BrowserController()
        try:
            await browser.start()
            console.print("[green]✓ Browser started successfully[/green]")

            success = await browser.navigate(url)
            if success:
                console.print(f"[green]✓ Successfully navigated to {url}[/green]")

                page_state = await browser.get_page_state()
                console.print(f"[cyan]Page Title:[/cyan] {page_state.get('title')}")
                console.print(
                    f"[cyan]Found Elements:[/cyan] {len(page_state.get('elements', []))}"
                )
                text_preview = page_state.get("text_summary", "")[:500]
                if text_preview:
                    console.print("[cyan]Text Preview:[/cyan]")
                    console.print(text_preview)
            else:
                console.print(f"[red]✗ Failed to navigate to {url}[/red]")

        except Exception as exc:
            console.print(f"[red]✗ Error: {exc}[/red]")
            logger.error("Browser test failed: %s", exc)
        finally:
            await browser.stop()
            console.print("[green]✓ Browser closed[/green]")

    asyncio.run(_test())


@app.command()
def serve(
    host: str = typer.Option(None, "--host", help="Host to bind to"),
    port: int = typer.Option(None, "--port", "-p", help="Port to bind to"),
    reload: bool = typer.Option(False, "--reload", help="Auto-reload on changes"),
) -> None:
    """Start the web dashboard and API server."""
    import uvicorn

    effective_host = host or settings.api_host
    effective_port = port or settings.api_port

    console.print(Panel(
        f"[bold]Dashboard:[/bold] http://localhost:{effective_port}\n"
        f"[bold]API Docs:[/bold]  http://localhost:{effective_port}/docs\n"
        f"[bold]Health:[/bold]    http://localhost:{effective_port}/health\n"
        f"[bold]API Key:[/bold]   {settings.api_key_hint}",
        title="[cyan]AI Web Agent Server[/cyan]",
        border_style="green",
    ))

    uvicorn.run(
        "api.main:app",
        host=effective_host,
        port=effective_port,
        reload=reload,
        log_level="warning",
    )


def _display_results(result: dict, save_path: Optional[str] = None) -> None:
    """Display task results in the terminal with rich formatting."""
    status = result.get("status", "unknown")
    status_color = {
        "success": "green",
        "failed": "red",
        "error": "red",
    }.get(status, "yellow")

    console.print()
    console.print(Panel(
        f"Status: [bold {status_color}]{status.upper()}[/bold {status_color}]",
        title="Results",
    ))

    # Show error message if present
    error_msg = result.get("error_message")
    if error_msg:
        console.print(f"\n[red]Error: {error_msg}[/red]")

    # Display extracted data
    data = result.get("data")
    if data and data != {"error": str}:
        console.print("\n[bold]Extracted Data:[/bold]")
        console.print_json(data=data)

    # Display steps summary
    steps = result.get("steps", [])
    if steps:
        console.print(f"\n[bold]Steps Executed: {len(steps)}[/bold]")

        table = Table(title="Execution Steps")
        table.add_column("Step", style="cyan", width=6)
        table.add_column("Action", style="magenta", width=12)
        table.add_column("Reason", style="green")

        for step in steps[:20]:
            table.add_row(
                str(step.get("step", "?")),
                step.get("action", "?"),
                str(step.get("reason", ""))[:60],
            )

        console.print(table)

    # Display output file path
    output_file = result.get("output_file")
    if output_file:
        console.print(f"\n[bold cyan]Results saved to:[/bold cyan] {output_file}")

    # Save to custom path if specified
    if save_path and data:
        try:
            output_path = Path(save_path)
            output_path.parent.mkdir(parents=True, exist_ok=True)

            with open(output_path, "w", encoding="utf-8") as f:
                json.dump(data, f, indent=2, ensure_ascii=False)

            console.print(f"[bold green]✓ Data also saved to: {save_path}[/bold green]")
        except Exception as exc:
            console.print(f"[red]✗ Failed to save to {save_path}: {exc}[/red]")


@app.callback()
def main(ctx: typer.Context) -> None:
    """AI Web Agent — Autonomous web interaction & data extraction system."""
    pass


if __name__ == "__main__":
    app()
