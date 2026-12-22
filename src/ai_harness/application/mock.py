"""Explicitly simulated TUI backend; never invokes models or modifies projects."""
import json
from pathlib import Path
from typing import Any
from ai_harness.models.plan import ExecutionPlan
from ai_harness.workers.base import EventCallback, WorkerResult


class MockBackbone:
    def generate(self, system: str, user: str, schema: dict[str, Any]) -> tuple[str, dict[str, Any]]:
        data = json.loads(user)
        targets = [target['name'] for target in data['targets']]
        selected = data['constraints']['target']
        if selected == 'auto':
            selected = 'shared' if 'shared' in targets else targets[0]
        plan = ExecutionPlan.model_validate({'schema_version': '1.0', 'status': 'ready', 'goal': data['user_request'], 'requirements': [{'requirement_id': 'R1', 'description': data['user_request']}], 'clarification_questions': [], 'tasks': [{'task_id': 'T1', 'title': 'Simulated task', 'description': 'Mock demonstration only', 'target': selected, 'prompt': data['user_request'], 'model': 'mock-model', 'effort': 'medium', 'dependencies': [], 'requirement_ids': ['R1'], 'required_context': [], 'required_tools': [], 'acceptance_criteria': ['Simulation finishes'], 'routing_reason': 'Mock model; no inference'}]})
        return plan.model_dump_json(), {'input_tokens': None, 'output_tokens': None}


class MockWorker:
    async def run(self, prompt: str, cwd: Path, model: str, effort: str, emit: EventCallback) -> WorkerResult:
        await emit('TaskOutput', {'delta': '[MOCK] Simulation only; no model call or project changes.'})
        return WorkerResult('completed', '[MOCK] Simulation finished')

    async def cancel(self) -> None:
        pass

    async def respond(self, request_id: str | int, decision: str) -> None:
        raise ValueError('Mock worker has no permission requests')

    async def close(self) -> None:
        pass
