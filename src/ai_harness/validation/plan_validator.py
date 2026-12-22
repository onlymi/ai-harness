"""Validate plan references and configured capabilities, without modifying the plan."""
from ai_harness.models.plan import ExecutionPlan
from ai_harness.context.manager import load_request_file
from ai_harness.workspace.project_config import Project


def validate_plan(plan: ExecutionPlan, project: Project, models: dict[str, set[str]], *, max_tasks: int, target: str = 'auto', tools: frozenset[str] = frozenset(), model: str | None = None, effort: str | None = None, context_exclude: tuple[str, ...] = (), context_budget: int = 32768) -> list[str]:
    if plan.status == 'clarification_required':
        if not plan.clarification_questions or plan.tasks or any(not q.strip() for q in plan.clarification_questions):
            raise ValueError('Clarification requires questions and no tasks')
        return []
    if not plan.goal.strip() or not plan.requirements:
        raise ValueError('Ready plan requires a goal and requirements')
    if not plan.tasks or plan.clarification_questions or len(plan.tasks) > max_tasks:
        raise ValueError('Invalid ready plan task count or questions')
    ids = [task.task_id for task in plan.tasks]
    requirements = [req.requirement_id for req in plan.requirements]
    if len(ids) != len(set(ids)) or len(requirements) != len(set(requirements)):
        raise ValueError('Duplicate task or requirement ID')
    for req in plan.requirements:
        if not req.requirement_id.strip() or not req.description.strip():
            raise ValueError('Empty requirement')
    for task in plan.tasks:
        if any(not s.strip() for s in [task.task_id, task.title, task.description, task.prompt, task.routing_reason, *task.acceptance_criteria]):
            raise ValueError('Empty task field')
        if task.target not in project.targets or (target != 'auto' and task.target != target):
            raise ValueError(f'Invalid target: {task.target}')
        path = project.targets[task.target].path.resolve(strict=True)
        if not path.is_dir() or not path.is_relative_to(project.root.resolve(strict=True)):
            raise ValueError('Target escaped project')
        if (model is not None and task.model != model) or (effort is not None and task.effort != effort):
            raise ValueError('Task violates model or effort constraint')
        if task.model not in models or task.effort not in models[task.model]:
            raise ValueError('Invalid model or effort')
        if not task.requirement_ids or not set(task.requirement_ids).issubset(requirements):
            raise ValueError('Unknown requirement')
        if len(task.required_context) != len(set(task.required_context)):
            raise ValueError('Duplicate required context')
        remaining = context_budget
        for context_file in task.required_context:
            try:
                content = load_request_file(project, context_file, exclude=context_exclude, max_bytes=remaining)
                remaining -= len(content.encode("utf-8"))
            except (OSError, ValueError) as exc:
                raise ValueError(f'Invalid required context: {context_file}') from exc
        if not set(task.required_tools).issubset(tools):
            raise ValueError('Unavailable tool')
        if len(task.dependencies) != len(set(task.dependencies)) or not set(task.dependencies).issubset(ids) or task.task_id in task.dependencies:
            raise ValueError('Invalid dependency')
    ordered: list[str] = []
    while len(ordered) < len(ids):
        available = next((t for t in plan.tasks if t.task_id not in ordered and set(t.dependencies).issubset(ordered)), None)
        if available is None:
            raise ValueError('Cyclic dependencies')
        ordered.append(available.task_id)
    return ordered
