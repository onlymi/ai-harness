import json
import pytest
from ai_harness.models.event import Event
from ai_harness.tracking.run_tracker import RunTracker
from ai_harness.tracking.token_tracker import TokenTracker


def test_cumulative_tokens_are_not_added():
    tracker = TokenTracker()
    tracker.update('T1', {'inputTokens': 10, 'cachedInputTokens': 4, 'outputTokens': 3})
    tracker.update('T1', {'inputTokens': 12, 'cachedInputTokens': 5, 'outputTokens': 4})
    assert tracker.snapshot()['T1']['input_tokens'] == 12
    assert tracker.snapshot()['T1']['reasoning_tokens'] is None


def test_run_separation_and_sensitive_event_payload(tmp_path):
    tracker = RunTracker(tmp_path)
    project, run = 'a' * 16, 'b' * 32
    tracker.event(Event(type='TaskOutput', project_id=project, run_id=run, payload={'text': 'secret'}))
    tracker.write(project, run, 'usage.json', {'input_tokens': None})
    text = (tmp_path / project / run / 'events.jsonl').read_text()
    assert 'secret' not in text and json.loads(text)['type'] == 'TaskOutput'
    with pytest.raises(ValueError):
        tracker.directory('../bad', run)


def test_statistics_by_project_run_and_model(tmp_path):
    tracker = RunTracker(tmp_path)
    project, run = 'a' * 16, 'b' * 32
    tracker.write(project, run, 'result.json', {'tasks': [{'task_id': 'T1', 'requested_model': 'mock', 'status': 'failed'}]})
    tracker.write(project, run, 'usage.json', {'tasks': {'T1': {'input_tokens': 12, 'output_tokens': None}}})
    assert tracker.statistics() == [{'project_id': project, 'run_id': run, 'task_id': 'T1', 'model': 'mock', 'status': 'failed', 'usage': {'input_tokens': 12, 'output_tokens': None}}]
