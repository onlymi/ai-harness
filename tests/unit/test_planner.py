import json
import pytest
from ai_harness.planner.planner import Planner, PlanError
from ai_harness.planner.prompt_builder import build_prompt
from ai_harness.context.manager import collect_context
from ai_harness.workspace.project_config import load_project


class MockProvider:
    def __init__(self, text):
        self.text = text
        self.calls = []
    def generate(self, system, user, schema):
        self.calls.append((system, user, schema))
        return self.text, {'input_tokens': 2}


def test_one_call_and_schema(tmp_path):
    system = tmp_path / 'system.md'
    system.write_text('system')
    data = dict(schema_version='1.0', status='clarification_required', goal='goal', requirements=[], clarification_questions=['Which?'], tasks=[])
    mock = MockProvider(json.dumps(data))
    plan, usage = Planner(mock, system).plan('request')
    assert plan.status == 'clarification_required' and usage['input_tokens'] == 2
    assert len(mock.calls) == 1 and '$defs' in mock.calls[0][2]
    mock.text = '{broken'
    with pytest.raises(PlanError):
        Planner(mock, system).plan('request')
    assert len(mock.calls) == 2


def test_prompt_preserves_request_and_constraints(tmp_path):
    (tmp_path / '.harness.toml').write_text('[project]\nname="X"\n[targets.shared]\npath="."\n')
    project = load_project(tmp_path)
    data = json.loads(build_prompt('요청', project, collect_context(project, 'auto'), {'m': {'medium'}}, model='m', effort='medium'))
    assert data['user_request'] == '요청'
    assert data['constraints']['effort'] == 'medium'
    with pytest.raises(ValueError):
        build_prompt('요청', project, collect_context(project, 'auto'), {}, model='m')


def test_prompt_includes_configured_model_guidance(tmp_path):
    (tmp_path / '.harness.toml').write_text('[project]\nname="X"\n[targets.shared]\npath="."\n')
    project = load_project(tmp_path)
    data = json.loads(build_prompt('request', project, collect_context(project, 'auto'), {'m': {'medium'}}, model_guidance={'m': 'Known guidance'}))
    assert data['models'][0]['routing_guidance'] == 'Known guidance'
