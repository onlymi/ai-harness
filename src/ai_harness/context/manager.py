"""Collect only scoped instruction files, without traversing project source."""
from __future__ import annotations
from dataclasses import dataclass
from pathlib import Path
import subprocess
from ai_harness.workspace.project_config import Project


@dataclass(frozen=True)
class Context:
    project: str
    target: str
    project_instructions: str
    target_instructions: tuple[tuple[str, str], ...]


def _read(root: Path, path: Path, remaining: int) -> str:
    if not path.is_file() or not path.resolve().is_relative_to(root):
        return ""
    # Respect Git ignore decisions when the project is a Git repository.
    result = subprocess.run(["git", "-C", str(root), "check-ignore", "-q", "--", str(path)], capture_output=True, check=False)
    if result.returncode == 0:
        return ""
    with path.open("rb") as stream:
        return stream.read(remaining).decode("utf-8", errors="replace")


def collect_context(project: Project, target: str, max_bytes: int = 32768) -> Context:
    if max_bytes < 0:
        raise ValueError("max_bytes must be nonnegative")
    if target != "auto" and target not in project.targets:
        raise ValueError(f"Unknown target: {target}")
    root = project.root.resolve(strict=True)
    project_text = _read(root, root / "AGENTS.md", max_bytes)
    remaining = max(0, max_bytes - len(project_text.encode("utf-8")))
    instructions: list[tuple[str, str]] = []
    if target != "auto":
        path = project.targets[target].path.resolve(strict=True)
        if not path.is_relative_to(root):
            raise ValueError("Target escaped project")
        for parent in reversed(path.relative_to(root).parents):
            if parent != Path("."):
                file = root / parent / "AGENTS.md"
                text = _read(root, file, remaining)
                remaining = max(0, remaining - len(text.encode("utf-8")))
                if text:
                    instructions.append((str(file.relative_to(root)), text))
        if path != root:
            file = path / "AGENTS.md"
            text = _read(root, file, remaining)
            if text:
                instructions.append((str(file.relative_to(root)), text))
    return Context(project.name, target, project_text, tuple(instructions))
