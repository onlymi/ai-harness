"""Collect bounded, scoped project metadata and instruction files."""
from __future__ import annotations
from dataclasses import dataclass
from pathlib import Path
import fnmatch
import re
import subprocess
from ai_harness.workspace.project_config import Project

# Only names of recognized manifests are included; their contents may contain secrets.
MANIFESTS = ('pyproject.toml', 'package.json', 'Cargo.toml', 'go.mod', 'Package.swift', 'pubspec.yaml', 'build.gradle', 'build.gradle.kts')
EXCLUDED = frozenset({'.git', '.venv', 'venv', 'node_modules', '__pycache__', '.cache', 'dist', 'build', '.env', '.aws', '.ssh'})


@dataclass(frozen=True)
class Context:
    project: str
    target: str
    project_instructions: str
    target_instructions: tuple[tuple[str, str], ...]
    project_structure: tuple[str, ...] = ()
    project_manifests: tuple[str, ...] = ()
    target_manifests: tuple[str, ...] = ()
    available_tools: tuple[str, ...] = ()


def _allowed(root: Path, path: Path, exclude: tuple[str, ...]) -> bool:
    try:
        rel = path.relative_to(root)
        resolved = path.resolve(strict=True)
    except (ValueError, OSError):
        return False
    if not resolved.is_relative_to(root):
        return False
    resolved_rel = resolved.relative_to(root)
    if any(p in EXCLUDED or p.startswith('.env.') for p in (*rel.parts, *resolved_rel.parts)):
        return False
    if any(fnmatch.fnmatch(rel.as_posix(), pattern) or fnmatch.fnmatch(resolved_rel.as_posix(), pattern) for pattern in exclude):
        return False
    try:
        result = subprocess.run(['git', '-C', str(root), 'check-ignore', '--no-index', '-q', '--', str(rel)], capture_output=True, check=False)
    except OSError:
        # Fail closed if ignore rules cannot be consulted.
        return False
    if result.returncode == 128:
        # Without a repository Git cannot evaluate ignore rules. If any ignore
        # file applies, refuse the file rather than silently bypassing it.
        for directory in (root, *(root / part for part in rel.parents if part != Path('.'))):
            if (directory / '.gitignore').is_file():
                return False
        return True
    return result.returncode == 1


def _read(root: Path, path: Path, remaining: int, exclude: tuple[str, ...]) -> str:
    if remaining <= 0 or not path.is_file() or not _allowed(root, path, exclude):
        return ''
    with path.open('rb') as stream:
        # Drop partial UTF-8 codepoints so the encoded result stays within budget.
        return stream.read(remaining).decode('utf-8', errors='ignore')


def _manifests(root: Path, directory: Path, exclude: tuple[str, ...]) -> tuple[str, ...]:
    return tuple(str((directory / name).relative_to(root)) for name in MANIFESTS if (directory / name).is_file() and _allowed(root, directory / name, exclude))


def collect_context(project: Project, target: str, max_bytes: int = 32768, *, exclude: tuple[str, ...] = (), available_tools: tuple[str, ...] = ()) -> Context:
    if max_bytes < 0:
        raise ValueError('max_bytes must be nonnegative')
    if target != 'auto' and target not in project.targets:
        raise ValueError(f'Unknown target: {target}')
    root = project.root.resolve(strict=True)
    project_text = _read(root, root / 'AGENTS.md', max_bytes, exclude)
    remaining = max_bytes - len(project_text.encode('utf-8'))
    instructions: list[tuple[str, str]] = []
    target_manifests: tuple[str, ...] = ()
    if target != 'auto':
        path = project.targets[target].path.resolve(strict=True)
        if not path.is_relative_to(root) or not path.is_dir():
            raise ValueError('Target escaped project or is not a directory')
        for parent in reversed(path.relative_to(root).parents):
            if parent != Path('.'):
                file = root / parent / 'AGENTS.md'
                text = _read(root, file, remaining, exclude)
                remaining -= len(text.encode('utf-8'))
                if text:
                    instructions.append((str(file.relative_to(root)), text))
        if path != root:
            file = path / 'AGENTS.md'
            text = _read(root, file, remaining, exclude)
            if text:
                instructions.append((str(file.relative_to(root)), text))
            target_manifests = _manifests(root, path, exclude)
    structure = tuple(sorted(p.name + ('/' if p.is_dir() else '') for p in root.iterdir() if _allowed(root, p, exclude) and not p.name.startswith('.')))[:100]
    return Context(project.name, target, project_text, tuple(instructions), structure, _manifests(root, root, exclude), target_manifests, available_tools)


def load_request_file(project: Project, name: str, *, exclude: tuple[str, ...] = (), max_bytes: int = 65536) -> str:
    """Read a bounded project file as input, excluding likely credentials."""
    root = project.root.resolve(strict=True)
    candidate = root / name
    if Path(name).is_absolute() or not candidate.is_file() or not _allowed(root, candidate, exclude):
        raise ValueError('File is outside the project, excluded, or unavailable')
    resolved = candidate.resolve(strict=True)
    parts = [part.lower() for part in resolved.relative_to(root).parts]
    forbidden = ('secret', 'token', 'password', 'credential', 'private', 'id_rsa', 'id_ed25519')
    if any(any(word in part for word in forbidden) for part in parts) or resolved.suffix.lower() in ('.pem', '.key', '.p12', '.pfx', '.sqlite', '.db'):
        raise ValueError('Sensitive file cannot be loaded')
    with resolved.open('rb') as stream:
        data = stream.read(max_bytes + 1)
    if len(data) > max_bytes or b'\0' in data:
        raise ValueError('File is too large or binary')
    try:
        text = data.decode('utf-8')
    except UnicodeDecodeError as exc:
        raise ValueError('File must be UTF-8 text') from exc
    if re.search(r"-----BEGIN [A-Z ]*PRIVATE KEY-----|^[\s\"']*(?:api[_-]?key|secret|token|password|authorization)[\w-]*[\s\"']*[:=][\s\"']*\S+", text, re.IGNORECASE | re.MULTILINE):
        raise ValueError('File may contain credentials')
    return text
