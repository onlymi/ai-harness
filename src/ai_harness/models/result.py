from typing import Literal
from pydantic import BaseModel, Field


class TaskResult(BaseModel):
    task_id: str
    status: Literal['pending', 'running', 'completed', 'failed', 'cancelled', 'skipped']
    target: str | None = None
    duration_seconds: float | None = None
    output: str = ''
    error: str | None = None
    requested_model: str
    requested_effort: str
    effective_model: str | None = None
    effective_effort: str | None = None


class RunResult(BaseModel):
    project_id: str
    run_id: str
    plan_id: str
    status: Literal['completed', 'failed', 'cancelled']
    tasks: list[TaskResult] = Field(default_factory=list)
