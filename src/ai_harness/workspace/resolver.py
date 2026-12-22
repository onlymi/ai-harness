"""Resolve the nearest explicitly configured project and target."""
from __future__ import annotations
from pathlib import Path
from .project_config import Project, load_project


def resolve_project(start: Path) -> tuple[Project, str]:
    current = start.resolve(strict=True)
    if not current.is_dir():
        current = current.parent
    for candidate in (current, *current.parents):
        if (candidate / ".harness.toml").is_file():
            project = load_project(candidate)
            matches = [t for t in project.targets.values() if t.path != project.root and current.is_relative_to(t.path)]
            target = max(matches, key=lambda t: len(t.path.parts)).name if matches else "auto"
            return project, target
    raise ValueError("No project found; specify a path containing .harness.toml")
