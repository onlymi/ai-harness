"""Exactly one provider call; parsing never triggers a retry."""
from pathlib import Path
from typing import Any
from pydantic import ValidationError
from ai_harness.models.plan import ExecutionPlan
from ai_harness.providers.base import BackboneProvider


class PlanError(RuntimeError):
    pass


class Planner:
    def __init__(self, provider: BackboneProvider, prompt_file: Path) -> None:
        self.provider = provider
        self.system_prompt = prompt_file.read_text(encoding='utf-8')
        if not self.system_prompt.strip():
            raise ValueError('Empty planner prompt')

    def plan(self, prompt: str) -> tuple[ExecutionPlan, dict[str, Any]]:
        raw, usage = self.provider.generate(self.system_prompt, prompt, ExecutionPlan.model_json_schema())
        try:
            return ExecutionPlan.model_validate_json(raw), usage
        except ValidationError as exc:
            raise PlanError('Planner returned invalid execution plan JSON') from exc
