from collections import deque
from dataclasses import dataclass, replace
from pathlib import Path


@dataclass(frozen=True)
class Request:
    project: Path
    prompt: str
    target: str = 'auto'
    model: str | None = None
    effort: str | None = None


class RequestQueue:
    def __init__(self, limit: int = 20) -> None:
        self.limit = limit
        self._queue: deque[Request] = deque()

    def add(self, request: Request) -> None:
        if not request.prompt.strip() or len(self._queue) >= self.limit:
            raise ValueError('Empty request or queue full')
        self._queue.append(request)

    def items(self) -> tuple[Request, ...]:
        return tuple(self._queue)

    def pop(self) -> Request | None:
        return self._queue.popleft() if self._queue else None

    def remove(self, index: int) -> None:
        del self._queue[index]

    def edit(self, index: int, prompt: str) -> None:
        if not prompt.strip():
            raise ValueError('Empty request')
        self._queue[index] = replace(self._queue[index], prompt=prompt)
