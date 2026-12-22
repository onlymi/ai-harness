"""CLI entry point; planning and execution share ApplicationService."""
from __future__ import annotations
import asyncio
import json
import sys
from pathlib import Path
import typer
from ai_harness.application.service import ApplicationService
from ai_harness.config.loader import load_settings
from ai_harness.execution.request_queue import Request
from ai_harness.models.event import Event
from ai_harness.planner.planner import Planner
from ai_harness.providers.ollama import OllamaProvider
from ai_harness.routing.registry import available_models, load_registry
from ai_harness.workers.codex_app_server import CodexAppServer
from ai_harness.tracking.run_tracker import RunTracker

app = typer.Typer(no_args_is_help=False)
ROOT = Path(__file__).resolve().parents[3]


def make_planner() -> Planner:
    settings = load_settings()
    options = dict(settings.ollama)
    base_url, model = str(options.pop('base_url')), str(options.pop('model'))
    return Planner(OllamaProvider(base_url, model, **options), ROOT / 'prompts' / 'planner.md')


async def setup(sink):
    settings = load_settings()
    worker = CodexAppServer((settings.codex_executable, 'app-server'))
    await worker.start()
    try:
        confirmed = await worker.models()
        models = available_models(load_registry(ROOT / 'config' / 'models.json'), confirmed)
        return ApplicationService(make_planner(), worker, models, sink, max_tasks=settings.max_tasks, context_budget=settings.context_budget, tracker=RunTracker(settings.storage_path)), worker
    except BaseException:
        await worker.close()
        raise


def render(plan) -> None:
    typer.echo(json.dumps(plan.model_dump(), ensure_ascii=False, indent=2))


async def execute_request(text: str, project: Path, target: str, model: str | None, effort: str | None, run: bool) -> None:
    worker: CodexAppServer | None = None
    async def sink(event: Event) -> None:
        if event.type == 'TaskOutput':
            typer.echo(json.dumps(event.payload, ensure_ascii=False))
        elif event.type == 'ApprovalRequested':
            typer.echo(json.dumps(event.payload, ensure_ascii=False, indent=2))
            if not sys.stdin.isatty():
                decision = 'decline'
            else:
                answer = await asyncio.to_thread(typer.prompt, 'Permission: accept / acceptForSession / decline / cancel', default='decline')
                decision = str(answer)
            assert worker is not None
            await worker.respond(event.payload['request_id'], decision)
    service, worker = await setup(sink)
    try:
        prepared = await service.prepare(Request(project, text, target, model, effort))
        plan = prepared.plan()
        render(plan)
        if not run or plan.status != 'ready':
            return
        if not sys.stdin.isatty():
            raise RuntimeError('Interactive approval is required for execution')
        answer = await asyncio.to_thread(typer.prompt, 'Type run to approve the plan', default='cancel')
        if answer != 'run':
            typer.echo('Cancelled')
            return
        await service.approve(prepared)
        result = await service.execute(prepared)
        typer.echo(result.model_dump_json(indent=2))
    finally:
        await worker.close()


def launch(text: str, project: Path, target: str, model: str | None, effort: str | None, run: bool) -> None:
    try:
        asyncio.run(execute_request(text, project, target, model, effort, run))
    except (OSError, RuntimeError, ValueError) as exc:
        typer.echo(f'Error: {exc}', err=True)
        raise typer.Exit(1) from exc


@app.command()
def plan(prompt: str, project: Path = typer.Option(Path('.')), target: str = typer.Option('auto'), model: str | None = typer.Option(None), effort: str | None = typer.Option(None)) -> None:
    """Create and validate a plan without executing it."""
    launch(prompt, project, target, model, effort, False)


@app.command()
def run(prompt: str, project: Path = typer.Option(Path('.')), target: str = typer.Option('auto'), model: str | None = typer.Option(None), effort: str | None = typer.Option(None)) -> None:
    """Create a plan and ask for explicit approval before execution."""
    launch(prompt, project, target, model, effort, True)


@app.command()
def models() -> None:
    """Show configured model candidates and their enabled state."""
    for model in load_registry(ROOT / 'config' / 'models.json'):
        typer.echo(f'{model.id}: {model.allowed_efforts}, enabled={model.enabled} (server confirmation required)')


@app.command('config')
def show_config() -> None:
    typer.echo(str(load_settings()))


@app.command()
def stats() -> None:
    """Display recorded per-project, per-run and per-model task usage."""
    typer.echo(json.dumps(RunTracker(load_settings().storage_path).statistics(), ensure_ascii=False, indent=2))


@app.callback(invoke_without_command=True)
def main(ctx: typer.Context) -> None:
    if ctx.invoked_subcommand is None:
        from ai_harness.chat.tui import run_tui
        run_tui()
