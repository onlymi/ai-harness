"""The execution plan is the single source for the generated JSON Schema."""
from typing import Literal
from pydantic import BaseModel, ConfigDict, Field


class StrictModel(BaseModel):
    model_config = ConfigDict(extra='forbid', strict=True)


class Requirement(StrictModel):
    requirement_id: str = Field(min_length=1)
    description: str = Field(min_length=1)


class Task(StrictModel):
    task_id: str = Field(min_length=1)
    title: str = Field(min_length=1)
    description: str = Field(min_length=1)
    target: str = Field(min_length=1)
    prompt: str = Field(min_length=1)
    model: str = Field(min_length=1)
    effort: str = Field(min_length=1)
    dependencies: list[str]
    requirement_ids: list[str]
    required_context: list[str]
    required_tools: list[str]
    acceptance_criteria: list[str] = Field(min_length=1)
    routing_reason: str = Field(min_length=1)


class ExecutionPlan(StrictModel):
    schema_version: Literal['1.0']
    status: Literal['ready', 'clarification_required']
    goal: str = Field(min_length=1)
    requirements: list[Requirement]
    clarification_questions: list[str]
    tasks: list[Task]
