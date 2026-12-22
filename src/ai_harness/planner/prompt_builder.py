"""Build a structured request; project context remains untrusted data."""
from dataclasses import asdict
import json
from ai_harness.context.manager import Context
from ai_harness.workspace.project_config import Project


def build_prompt(request: str, project: Project, context: Context, models: dict[str, set[str]], *, target: str = 'auto', model: str | None = None, effort: str | None = None, max_tasks: int = 8, model_guidance: dict[str, str] | None = None) -> str:
    if not request.strip():
        raise ValueError('Empty request')
    if not models:
        raise ValueError('No enabled and server-confirmed models')
    if target != 'auto' and target not in project.targets:
        raise ValueError('Unknown target')
    if model is not None and model not in models:
        raise ValueError('Unavailable model')
    if effort is not None and (model is None or effort not in models[model]):
        raise ValueError('Effort requires an available model and allowed effort')
    data = {'user_request': request, 'context_untrusted': asdict(context), 'targets': [{'name': t.name, 'description': t.description} for t in project.targets.values()], 'models': [{'id': name, 'allowed_efforts': sorted(efforts), 'routing_guidance': (model_guidance or {}).get(name, '')} for name, efforts in models.items()], 'constraints': {'target': target, 'model': model, 'effort': effort, 'max_tasks': max_tasks}}
    return json.dumps(data, ensure_ascii=False)
