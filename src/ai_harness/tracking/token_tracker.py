"""Treat server totals as snapshots, never as increments."""
from typing import Any


class TokenTracker:
    def __init__(self) -> None:
        self._tasks: dict[str, dict[str, int | None]] = {}

    def update(self, task_id: str, total: dict[str, Any]) -> None:
        def value(key: str) -> int | None:
            item = total.get(key)
            return item if type(item) is int and item >= 0 else None
        self._tasks[task_id] = {'input_tokens': value('inputTokens'), 'cached_input_tokens': value('cachedInputTokens'), 'output_tokens': value('outputTokens'), 'reasoning_tokens': value('reasoningOutputTokens')}

    def snapshot(self) -> dict[str, dict[str, int | None]]:
        return {key: dict(value) for key, value in self._tasks.items()}
