"""One structured-output request to Ollama; never retry or route on failure."""
from __future__ import annotations
import json
import time
from urllib.request import Request, build_opener, ProxyHandler, HTTPRedirectHandler
from urllib.error import HTTPError, URLError
import socket
from typing import Any


class PlannerError(RuntimeError):
    pass


class NoRedirect(HTTPRedirectHandler):
    def redirect_request(self, req: Any, fp: Any, code: int, msg: str, headers: Any, newurl: str) -> None:
        return None


def generate(base_url: str, model: str, system: str, user: str, schema: dict[str, Any], *, timeout: float = 120, temperature: float = 0, num_ctx: int = 8192, num_predict: int = 4096, think: bool = False, keep_alive: str = '5m') -> tuple[str, dict[str, Any]]:
    payload = {'model': model, 'stream': False, 'think': think, 'keep_alive': keep_alive, 'format': schema, 'messages': [{'role': 'system', 'content': system}, {'role': 'user', 'content': user}], 'options': {'temperature': temperature, 'num_ctx': num_ctx, 'num_predict': num_predict}}
    request = Request(base_url.rstrip('/') + '/api/chat', data=json.dumps(payload).encode(), headers={'Content-Type': 'application/json'}, method='POST')
    started = time.monotonic()
    try:
        with build_opener(ProxyHandler({}), NoRedirect()).open(request, timeout=timeout) as response:
            raw = response.read(2_000_001)
        if len(raw) > 2_000_000:
            raise PlannerError('Ollama response exceeds limit')
        data = json.loads(raw)
        if not isinstance(data, dict):
            raise PlannerError('Invalid Ollama response object')
        if data.get('done') is not True or data.get('done_reason') == 'length':
            raise PlannerError('Incomplete Ollama response')
        content = data['message']['content']
        if not isinstance(content, str):
            raise PlannerError('Invalid Ollama content')
        return content, {'duration_seconds': time.monotonic() - started, 'input_tokens': data.get('prompt_eval_count'), 'output_tokens': data.get('eval_count')}
    except HTTPError as exc:
        raise PlannerError(f'Ollama HTTP error {exc.code}') from exc
    except URLError as exc:
        if isinstance(exc.reason, (TimeoutError, socket.timeout)):
            raise PlannerError('Ollama request timed out') from exc
        raise PlannerError('Ollama connection failed') from exc
    except (TimeoutError, socket.timeout) as exc:
        raise PlannerError('Ollama request timed out') from exc
    except json.JSONDecodeError as exc:
        raise PlannerError('Invalid Ollama response JSON') from exc
    except (OSError, ValueError, KeyError, TypeError) as exc:
        raise PlannerError(f'Invalid or unavailable Ollama response: {type(exc).__name__}') from exc


class OllamaProvider:
    def __init__(self, base_url: str, model: str, **options: Any) -> None:
        self.base_url = base_url
        self.model = model
        self.options = options

    def generate(self, system: str, user: str, schema: dict[str, Any]) -> tuple[str, dict[str, Any]]:
        return generate(self.base_url, self.model, system, user, schema, **self.options)
