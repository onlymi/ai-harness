"""CLI entry point; planning and execution share ApplicationService."""
from __future__ import annotations
import asyncio
import json
import sys
from pathlib import Path
import typer
from ai_harness.application.service import ApplicationService
from ai_harness.config.loader import load_settings
from ai_harness.config.resources import resource_root, is_checkout
from ai_harness.execution.request_queue import Request
from ai_harness.models.event import Event
from ai_harness.planner.planner import Planner
from ai_harness.providers.ollama import OllamaProvider
from ai_harness.routing.registry import load_registry
from ai_harness.routing.catalog import ServerModel, describe, match_models, read_cache, refresh_catalog, routing_models, save_cache
from ai_harness.workers.codex_app_server import CodexAppServer
from ai_harness.workers.approval_manager import approval_choices
from ai_harness.tracking.run_tracker import RunTracker
from ai_harness.workspace.resolver import resolve_project

app = typer.Typer(no_args_is_help=False)
ROOT = resource_root()
MODEL_CACHE = (ROOT / '.cache' if is_checkout(ROOT) else Path.home() / '.cache' / 'ai-harness') / 'model-catalog.json'


def make_planner() -> Planner:
    settings = load_settings()
    options = dict(settings.ollama)
    base_url, model = str(options.pop('base_url')), str(options.pop('model'))
    return Planner(OllamaProvider(base_url, model, **options), ROOT / 'prompts' / 'planner.md')


async def setup(sink):
    settings = load_settings()
    worker = CodexAppServer((settings.codex_executable, 'app-server'))
    await asyncio.wait_for(worker.start(), 15)
    try:
        raw = await asyncio.wait_for(worker.model_catalog(), 15)
        catalog = [ServerModel(row['id'], row['model'], row['displayName'], tuple(row['efforts'])) for row in raw]
        save_cache(MODEL_CACHE, catalog)
        registry = load_registry(ROOT / 'config' / 'models.json')
        models = routing_models(registry, catalog)
        matches = match_models(registry, catalog)
        guidance = {matches[entry.id].model: entry.routing_guidance for entry in registry if entry.id in matches and matches[entry.id].model in models}
        async def refresh_models() -> dict[str, set[str]]:
            current = await asyncio.wait_for(worker.model_catalog(), 15)
            live = [ServerModel(row['id'], row['model'], row['displayName'], tuple(row['efforts'])) for row in current]
            return routing_models(load_registry(ROOT / 'config' / 'models.json'), live)
        return ApplicationService(make_planner(), worker, models, sink, max_tasks=settings.max_tasks, context_budget=settings.context_budget, context_exclude=settings.context_exclude, tracker=RunTracker(settings.storage_path), refresh_models=refresh_models, model_guidance=guidance), worker
    except BaseException:
        await worker.close()
        raise


def render(plan) -> None:
    typer.echo(json.dumps(plan.model_dump(), ensure_ascii=False, indent=2))


async def execute_request(text: str, project: Path, target: str | None, model: str | None, effort: str | None, run: bool) -> None:
    _, inferred_target = resolve_project(project)
    selected_target = target if target is not None else inferred_target
    worker: CodexAppServer | None = None
    async def sink(event: Event) -> None:
        if event.type == 'TaskOutput':
            typer.echo(json.dumps(event.payload, ensure_ascii=False))
        elif event.type == 'ApprovalRequested':
            typer.echo(json.dumps(event.payload, ensure_ascii=False, indent=2))
            if not sys.stdin.isatty():
                decision = 'decline'
            else:
                choices = approval_choices(event.payload['method'], event.payload['params'])
                answer = await asyncio.to_thread(typer.prompt, 'Permission: ' + ' / '.join(choices), default='decline')
                decision = str(answer)
            assert worker is not None
            await worker.respond(event.payload['request_id'], decision)
    service, worker = await setup(sink)
    try:
        prepared = await service.prepare(Request(project, text, selected_target, model, effort))
        plan = prepared.plan()
        render(plan)
        if not run or plan.status != 'ready':
            return
        if not sys.stdin.isatty():
            raise RuntimeError('Interactive approval is required for execution')
        answer = await asyncio.to_thread(typer.prompt, 'Type run to approve the plan', default='cancel')
        if answer != 'run':
            await service.reject(prepared)
            typer.echo('Cancelled')
            return
        await service.approve(prepared)
        result = await service.execute(prepared)
        typer.echo(result.model_dump_json(indent=2))
    finally:
        await worker.close()


def launch(text: str, project: Path, target: str | None, model: str | None, effort: str | None, run: bool) -> None:
    try:
        asyncio.run(execute_request(text, project, target, model, effort, run))
    except (OSError, RuntimeError, ValueError) as exc:
        typer.echo(f'Error: {exc}', err=True)
        raise typer.Exit(1) from exc


@app.command()
def plan(prompt: str, project: Path = typer.Option(Path('.')), target: str | None = typer.Option(None), model: str | None = typer.Option(None), effort: str | None = typer.Option(None)) -> None:
    """Create and validate a plan without executing it."""
    launch(prompt, project, target, model, effort, False)


@app.command()
def run(prompt: str, project: Path = typer.Option(Path('.')), target: str | None = typer.Option(None), model: str | None = typer.Option(None), effort: str | None = typer.Option(None)) -> None:
    """Create a plan and ask for explicit approval before execution."""
    launch(prompt, project, target, model, effort, True)


@app.command()
def models(refresh: bool = typer.Option(False, '--refresh', help='Query the local Codex app server.')) -> None:
    """Show configured models and last confirmed server capabilities."""
    registry = load_registry(ROOT / 'config' / 'models.json')
    if refresh:
        try:
            settings = load_settings()
            catalog = asyncio.run(refresh_catalog((settings.codex_executable, 'app-server'), MODEL_CACHE))
            typer.echo('Live app-server confirmation:')
        except (OSError, RuntimeError, ValueError, TimeoutError) as exc:
            typer.echo(f'Model refresh failed: {exc}', err=True)
            raise typer.Exit(1) from exc
    else:
        cached = read_cache(MODEL_CACHE)
        catalog = cached[1] if cached else None
        typer.echo(f'Last confirmation: {cached[0]} (cached; execution rechecks)' if cached else 'Server confirmation unavailable; use cx models --refresh')
    for line in describe(registry, catalog):
        typer.echo(line)


@app.command('config')
def show_config() -> None:
    typer.echo(str(load_settings()))


@app.command()
def stats(group_by: str | None = typer.Option(None, '--group-by', help='Group by project_id, run_id, or model.')) -> None:
    """Display recorded task usage or grouped confirmed token totals."""
    tracker = RunTracker(load_settings().storage_path)
    try:
        rows = tracker.summary(group_by) if group_by else {'tasks': tracker.statistics(), 'planning': tracker.planning_statistics()}
    except ValueError as exc:
        raise typer.BadParameter(str(exc)) from exc
    typer.echo(json.dumps(rows, ensure_ascii=False, indent=2))


@app.callback(invoke_without_command=True)
def main(ctx: typer.Context, mock: bool = typer.Option(False, '--mock', help='Run the TUI with a simulated backend.')) -> None:
    if mock and ctx.invoked_subcommand is not None:
        raise typer.BadParameter('--mock applies only to the TUI')
    if ctx.invoked_subcommand is None:
        from ai_harness.chat.tui import run_tui
        run_tui(mock=mock)
