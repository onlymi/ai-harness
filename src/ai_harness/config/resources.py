"""Locate checkout or wheel-installed shared resources."""
from pathlib import Path
import sys


def resource_root() -> Path:
    checkout = Path(__file__).resolve().parents[3]
    if (checkout / 'config' / 'settings.toml').is_file() and (checkout / 'prompts' / 'planner.md').is_file():
        return checkout
    installed = Path(sys.prefix) / 'share' / 'ai-harness'
    if (installed / 'config' / 'settings.toml').is_file() and (installed / 'prompts' / 'planner.md').is_file():
        return installed
    raise FileNotFoundError('AI Harness resources not found; reinstall the package')


def is_checkout(root: Path) -> bool:
    return (root / 'pyproject.toml').is_file() and (root / 'src' / 'ai_harness').is_dir()
