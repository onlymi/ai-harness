"""Interface for a single sequential task worker."""
from __future__ import annotations
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Awaitable, Callable, Protocol

EventCallback = Callable[[str, dict[str, Any]], Awaitable[None]]


@dataclass(frozen=True)
class WorkerResult:
    status: str
    output: str
    error: str | None = None
    usage: dict[str, Any] | None = None
    effective_model: str | None = None
    effective_effort: str | None = None


class Worker(Protocol):
    async def run(self, prompt: str, cwd: Path, model: str, effort: str, emit: EventCallback) -> WorkerResult: ...
    async def cancel(self) -> None: ...
    async def respond(self, request_id: str | int, decision: str) -> None: ...
