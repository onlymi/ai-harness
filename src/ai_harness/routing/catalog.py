"""Server-confirmed model capabilities and explicitly labelled local cache."""
from __future__ import annotations
import json
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path
from typing import Any
from ai_harness.routing.registry import ModelConfig
from ai_harness.workers.codex_app_server import CodexAppServer


@dataclass(frozen=True)
class ServerModel:
    id: str
    model: str
    display_name: str
    efforts: tuple[str, ...]


def match_models(configured: list[ModelConfig], catalog: list[ServerModel]) -> dict[str, ServerModel]:
    """Match only exact protocol IDs or model identifiers; never guess from labels."""
    matches: dict[str, ServerModel] = {}
    for entry in configured:
        found = [model for model in catalog if entry.id in (model.id, model.model)]
        if len(found) == 1:
            matches[entry.id] = found[0]
    return matches


def routing_models(configured: list[ModelConfig], catalog: list[ServerModel]) -> dict[str, set[str]]:
    matches = match_models(configured, catalog)
    result: dict[str, set[str]] = {}
    for entry in configured:
        match = matches.get(entry.id)
        if entry.enabled and match:
            efforts = set(entry.allowed_efforts).intersection(match.efforts)
            if efforts:
                result[match.model] = efforts
    return result


def describe(configured: list[ModelConfig], catalog: list[ServerModel] | None) -> list[str]:
    matches = match_models(configured, catalog or [])
    lines = []
    for entry in configured:
        match = matches.get(entry.id)
        status = 'unconfirmed' if catalog is None else 'unsupported' if match is None else 'confirmed'
        detail = f' -> {match.model} ({match.display_name}), supported={list(match.efforts)}' if match else ''
        lines.append(f'{entry.id} ({entry.display_name}): configured={entry.allowed_efforts}, enabled={entry.enabled}, {status}{detail}')
    if catalog is not None:
        lines.append('Server models: ' + (', '.join(f'{m.model} ({m.display_name}): {list(m.efforts)}' for m in catalog) or '(none)'))
    return lines


def save_cache(path: Path, catalog: list[ServerModel]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    rows = [{'id': m.id, 'model': m.model, 'display_name': m.display_name, 'efforts': list(m.efforts)} for m in catalog]
    path.write_text(json.dumps({'checked_at': datetime.now(timezone.utc).isoformat(), 'models': rows}, ensure_ascii=False, indent=2), encoding='utf-8')


def read_cache(path: Path) -> tuple[str, list[ServerModel]] | None:
    try:
        data: Any = json.loads(path.read_text(encoding='utf-8'))
        timestamp = data['checked_at']
        if not isinstance(timestamp, str) or not isinstance(data['models'], list):
            return None
        models = []
        for row in data['models']:
            if not isinstance(row, dict) or not all(isinstance(row.get(k), str) for k in ('id', 'model', 'display_name')) or not isinstance(row.get('efforts'), list) or not all(isinstance(e, str) for e in row['efforts']):
                return None
            models.append(ServerModel(row['id'], row['model'], row['display_name'], tuple(row['efforts'])))
        return timestamp, models
    except (OSError, ValueError, KeyError, TypeError):
        return None


async def refresh_catalog(command: tuple[str, ...], cache_path: Path, *, timeout: float = 15) -> list[ServerModel]:
    import asyncio
    worker = CodexAppServer(command)
    try:
        await asyncio.wait_for(worker.start(), timeout)
        raw = await asyncio.wait_for(worker.model_catalog(), timeout)
        catalog = [ServerModel(row['id'], row['model'], row['displayName'], tuple(row['efforts'])) for row in raw]
        save_cache(cache_path, catalog)
        return catalog
    finally:
        await worker.close()
