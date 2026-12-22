"""Persist structured run records with restrictive permissions and limited event payloads."""
from __future__ import annotations
import json
import os
from pathlib import Path
import re
from typing import Any
from ai_harness.models.event import Event


class RunTracker:
    def __init__(self, root: Path) -> None:
        self.root = root

    def directory(self, project_id: str, run_id: str) -> Path:
        if not re.fullmatch(r'[0-9a-f]{16}', project_id) or not re.fullmatch(r'[0-9a-f]{32}', run_id):
            raise ValueError('Invalid run identifier')
        self.root.mkdir(parents=True, exist_ok=True, mode=0o700)
        root = self.root.resolve(strict=True)
        project = root / project_id
        if project.is_symlink():
            raise ValueError('Symlinked project storage')
        project.mkdir(exist_ok=True, mode=0o700)
        path = project / run_id
        if path.is_symlink():
            raise ValueError('Symlinked run storage')
        path.mkdir(exist_ok=True, mode=0o700)
        return path

    def write(self, project_id: str, run_id: str, name: str, payload: Any) -> None:
        if name not in ('plan.json', 'result.json', 'usage.json'):
            raise ValueError('Unknown record type')
        path = self.directory(project_id, run_id) / name
        # Plan prompts, agent output and commands can contain secrets. Store metadata only.
        data = json.dumps(payload, ensure_ascii=False, indent=2)
        fd = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_TRUNC | getattr(os, 'O_NOFOLLOW', 0), 0o600)
        with os.fdopen(fd, 'w', encoding='utf-8') as stream:
            stream.write(data + '\n')

    def event(self, event: Event) -> None:
        path = self.directory(event.project_id, event.run_id) / 'events.jsonl'
        # Raw payloads may contain credentials, command lines, or user text.
        data = event.model_dump(mode='json', exclude={'payload'})
        fd = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_APPEND | getattr(os, 'O_NOFOLLOW', 0), 0o600)
        with os.fdopen(fd, 'a', encoding='utf-8') as stream:
            stream.write(json.dumps(data, ensure_ascii=False) + '\n')

    def statistics(self) -> list[dict[str, Any]]:
        """Return per-task records; leave unknown token values as null."""
        rows: list[dict[str, Any]] = []
        if not self.root.is_dir():
            return rows
        for project in self.root.iterdir():
            if project.is_symlink() or not project.is_dir() or not re.fullmatch(r'[0-9a-f]{16}', project.name):
                continue
            for run in project.iterdir():
                if run.is_symlink() or not run.is_dir() or not re.fullmatch(r'[0-9a-f]{32}', run.name):
                    continue
                try:
                    if (run / 'usage.json').is_symlink() or (run / 'result.json').is_symlink():
                        continue
                    usage = json.loads((run / 'usage.json').read_text())
                    result = json.loads((run / 'result.json').read_text())
                    for task in result['tasks']:
                        rows.append({'project_id': project.name, 'run_id': run.name, 'task_id': task['task_id'], 'model': task['requested_model'], 'status': task['status'], 'usage': usage['tasks'].get(task['task_id'])})
                except (OSError, ValueError, KeyError, TypeError):
                    continue
        return rows

    def summary(self, group_by: str) -> list[dict[str, Any]]:
        """Sum reported snapshots per group without combining token categories."""
        if group_by not in ('project_id', 'run_id', 'model'):
            raise ValueError('Unsupported grouping')
        groups: dict[str, dict[str, Any]] = {}
        fields = ('input_tokens', 'cached_input_tokens', 'output_tokens', 'reasoning_tokens')
        for row in self.statistics():
            key = row[group_by]
            group = groups.setdefault(key, {group_by: key, 'tasks': 0, 'totals': {f: None for f in fields}, 'unknown': {f: 0 for f in fields}})
            group['tasks'] += 1
            usage = row.get('usage') or {}
            for field in fields:
                value = usage.get(field)
                if type(value) is int and value >= 0:
                    previous = group['totals'][field]
                    group['totals'][field] = value if previous is None else previous + value
                else:
                    group['unknown'][field] += 1
        return list(groups.values())

    def planning_statistics(self) -> list[dict[str, Any]]:
        """List planning snapshots, including failed and not-yet-executed plans."""
        rows: list[dict[str, Any]] = []
        if not self.root.is_dir():
            return rows
        for project in self.root.iterdir():
            if project.is_symlink() or not project.is_dir() or not re.fullmatch(r'[0-9a-f]{16}', project.name):
                continue
            for run in project.iterdir():
                if run.is_symlink() or not run.is_dir() or not re.fullmatch(r'[0-9a-f]{32}', run.name):
                    continue
                usage_path = run / 'usage.json'
                result_path = run / 'result.json'
                if usage_path.is_symlink() or result_path.is_symlink():
                    continue
                try:
                    usage = json.loads(usage_path.read_text())
                    result = json.loads(result_path.read_text()) if result_path.is_file() else {}
                    rows.append({'project_id': project.name, 'run_id': run.name, 'status': result.get('status', 'planned'), 'planning': usage.get('planning')})
                except (OSError, ValueError, TypeError):
                    continue
        return rows
