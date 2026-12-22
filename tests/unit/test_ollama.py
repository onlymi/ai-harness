import json
from urllib.error import URLError
from unittest.mock import Mock
import pytest
from ai_harness.providers import ollama


class Response:
    def __init__(self, value):
        self.value = value
    def __enter__(self):
        return self
    def __exit__(self, *args):
        pass
    def read(self, size):
        return self.value


def test_ollama_structured_response_one_request(monkeypatch):
    opener = Mock()
    opener.open.return_value = Response(json.dumps({'done': True, 'message': {'content': '{"ok":true}'}, 'prompt_eval_count': 3, 'eval_count': 1}).encode())
    monkeypatch.setattr(ollama, 'build_opener', lambda *args: opener)
    content, usage = ollama.generate('http://localhost:11434', 'mock', 'system', 'user', {'type': 'object'})
    assert content == '{"ok":true}' and usage['input_tokens'] == 3
    assert opener.open.call_count == 1
    request = opener.open.call_args.args[0]
    assert json.loads(request.data)['format'] == {'type': 'object'}


@pytest.mark.parametrize(('error', 'message'), [(URLError(TimeoutError()), 'timed out'), (URLError('offline'), 'connection failed')])
def test_ollama_connection_errors_do_not_retry(monkeypatch, error, message):
    opener = Mock()
    opener.open.side_effect = error
    monkeypatch.setattr(ollama, 'build_opener', lambda *args: opener)
    with pytest.raises(ollama.PlannerError, match=message):
        ollama.generate('http://localhost:11434', 'mock', 'system', 'user', {})
    assert opener.open.call_count == 1


@pytest.mark.parametrize(('payload', 'message'), [(b'{broken', 'response JSON'), (b'{"done":false}', 'Incomplete')])
def test_ollama_rejects_incomplete_or_bad_json(monkeypatch, payload, message):
    opener = Mock()
    opener.open.return_value = Response(payload)
    monkeypatch.setattr(ollama, 'build_opener', lambda *args: opener)
    with pytest.raises(ollama.PlannerError, match=message):
        ollama.generate('http://localhost:11434', 'mock', 'system', 'user', {})
    assert opener.open.call_count == 1
