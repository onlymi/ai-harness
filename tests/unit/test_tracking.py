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


def test_model_summary_keeps_unknowns_and_categories_separate(tmp_path):
    tracker = RunTracker(tmp_path)
    project, run = 'a' * 16, 'b' * 32
    tracker.write(project, run, 'result.json', {'tasks': [{'task_id': 'T1', 'requested_model': 'mock', 'status': 'completed'}, {'task_id': 'T2', 'requested_model': 'mock', 'status': 'failed'}]})
    tracker.write(project, run, 'usage.json', {'tasks': {'T1': {'input_tokens': 10, 'cached_input_tokens': 4, 'output_tokens': 5, 'reasoning_tokens': 2}, 'T2': None}})
    summary = tracker.summary('model')[0]
    assert summary['totals']['input_tokens'] == 10 and summary['totals']['cached_input_tokens'] == 4
    assert summary['totals']['output_tokens'] == 5 and summary['totals']['reasoning_tokens'] == 2
    assert summary['unknown']['input_tokens'] == 1


def test_planning_usage_includes_failed_and_unexecuted_runs(tmp_path):
    tracker = RunTracker(tmp_path)
    project, first, second = 'a' * 16, 'b' * 32, 'c' * 32
    tracker.write(project, first, 'result.json', {'status': 'planning_failed', 'tasks': []})
    tracker.write(project, first, 'usage.json', {'planning': {'input_tokens': None}, 'tasks': {}})
    tracker.write(project, second, 'usage.json', {'planning': {'input_tokens': 9}, 'tasks': {}})
    rows = {row['run_id']: row for row in tracker.planning_statistics()}
    assert rows[first]['status'] == 'planning_failed' and rows[first]['planning']['input_tokens'] is None
    assert rows[second]['status'] == 'planned' and rows[second]['planning']['input_tokens'] == 9
