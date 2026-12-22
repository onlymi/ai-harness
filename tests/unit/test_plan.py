import tempfile
import unittest
from pathlib import Path
from ai_harness.models.plan import ExecutionPlan
from ai_harness.validation.plan_validator import validate_plan
from ai_harness.workspace.project_config import load_project


def task(identifier, dependencies):
    return dict(task_id=identifier, title='title', description='scope', target='shared', prompt='work', model='model', effort='medium', dependencies=dependencies, requirement_ids=['R1'], required_context=[], required_tools=[], acceptance_criteria=['done'], routing_reason='reason')


class PlanTests(unittest.TestCase):
    def test_order_and_cycle(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            (root / '.harness.toml').write_text('[project]\nname="X"\n[targets.shared]\npath="."\n')
            project = load_project(root)
            plan = ExecutionPlan.model_validate(dict(schema_version='1.0', status='ready', goal='goal', requirements=[dict(requirement_id='R1', description='req')], clarification_questions=[], tasks=[task('T2', ['T1']), task('T1', [])]))
            self.assertEqual(validate_plan(plan, project, {'model': {'medium'}}, max_tasks=5), ['T1', 'T2'])
            plan.tasks[1].dependencies.append('T2')
            with self.assertRaisesRegex(ValueError, 'Cyclic'):
                validate_plan(plan, project, {'model': {'medium'}}, max_tasks=5)
            plan.tasks[1].dependencies.clear()
            with self.assertRaisesRegex(ValueError, 'model or effort'):
                validate_plan(plan, project, {'model': {'high'}}, max_tasks=5)

    def test_invalid_plan_and_constraints(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            (root / '.harness.toml').write_text('[project]\nname="X"\n[targets.shared]\npath="."\n')
            project = load_project(root)
            raw = dict(schema_version='1.0', status='ready', goal='goal', requirements=[dict(requirement_id='R1', description='req')], clarification_questions=[], tasks=[task('T1', [])])
            plan = ExecutionPlan.model_validate(raw)
            with self.assertRaisesRegex(ValueError, 'constraint'):
                validate_plan(plan, project, {'model': {'medium'}}, max_tasks=5, effort='high')
            plan.tasks[0].dependencies.append('missing')
            with self.assertRaisesRegex(ValueError, 'dependency'):
                validate_plan(plan, project, {'model': {'medium'}}, max_tasks=5)
            plan.tasks[0].dependencies.clear()
            plan.tasks[0].requirement_ids.clear()
            with self.assertRaisesRegex(ValueError, 'requirement'):
                validate_plan(plan, project, {'model': {'medium'}}, max_tasks=5)

    def test_checked_in_schema_matches_model(self):
        import json
        from ai_harness.config.resources import resource_root
        schema = json.loads((resource_root() / 'schemas' / 'execution_plan.schema.json').read_text())
        self.assertEqual(schema, ExecutionPlan.model_json_schema())
