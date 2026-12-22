"""Load harness settings independently of the invocation directory."""
from __future__ import annotations
from dataclasses import dataclass
from pathlib import Path
import tomllib
from ai_harness.config.resources import resource_root, is_checkout


@dataclass(frozen=True)
class Settings:
    workspace_root: Path
    context_budget: int
    context_exclude: tuple[str, ...]
    max_tasks: int
    max_pending_requests: int
    storage_path: Path
    codex_executable: str
    default_target: str
    routing_mode: str
    ollama: dict[str, object]


def load_settings(path: Path | None = None) -> Settings:
    config_path = path or resource_root() / 'config' / 'settings.toml'
    with config_path.open('rb') as f:
        config = tomllib.load(f)
    root = config_path.resolve().parent.parent
    def resolved(value: str) -> Path:
        p = Path(value).expanduser()
        return (p if p.is_absolute() else root / p).resolve()
    workspace = config['workspace']
    context = config['context']
    execution = config['execution']
    workspace_root = resolved(workspace['root'])
    storage_path = resolved(execution['storage_path'])
    if path is None and not is_checkout(root):
        if workspace['root'] == '..':
            workspace_root = Path.cwd().resolve().parent
        if execution['storage_path'] == '.runs':
            storage_path = Path.home() / '.local' / 'share' / 'ai-harness' / 'runs'
    settings = Settings(workspace_root, context['max_bytes'], tuple(context['exclude']), execution['max_tasks'], execution['max_pending_requests'], storage_path, execution['codex_executable'], execution['default_target'], execution['routing_mode'], config['ollama'])
    if settings.context_budget < 0 or settings.max_tasks < 1 or settings.max_pending_requests < 1:
        raise ValueError('Invalid context budget or execution limits')
    return settings
