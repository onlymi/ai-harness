"""Load project configuration without permitting targets outside the project."""
from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
import tomllib


@dataclass(frozen=True)
class Target:
    name: str
    path: Path
    description: str


@dataclass(frozen=True)
class Project:
    name: str
    root: Path
    targets: dict[str, Target]


def load_project(root: Path) -> Project:
    root = root.resolve(strict=True)
    config = root / ".harness.toml"
    if not config.resolve(strict=True).is_relative_to(root):
        raise ValueError("Project configuration must be inside the project")
    with config.open("rb") as stream:
        data = tomllib.load(stream)
    name = data.get("project", {}).get("name")
    if not isinstance(name, str) or not name.strip():
        raise ValueError("project.name must be a nonempty string")
    raw_targets = data.get("targets")
    if not isinstance(raw_targets, dict) or not raw_targets:
        raise ValueError("At least one target is required")
    targets: dict[str, Target] = {}
    for key, value in raw_targets.items():
        if not isinstance(value, dict) or not isinstance(value.get("path"), str):
            raise ValueError(f"Invalid target: {key}")
        raw_path = Path(value["path"])
        if raw_path.is_absolute():
            raise ValueError(f"Absolute target path: {key}")
        path = (root / raw_path).resolve(strict=True)
        if not path.is_relative_to(root) or not path.is_dir():
            raise ValueError(f"Target outside project or not a directory: {key}")
        description = value.get("description", "")
        if not isinstance(description, str):
            raise ValueError(f"Invalid description: {key}")
        targets[key] = Target(key, path, description)
    return Project(name.strip(), root, targets)
