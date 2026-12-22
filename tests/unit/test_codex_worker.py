import asyncio
from pathlib import Path
import sys
from ai_harness.workers.codex_app_server import CodexAppServer


def test_mock_server_lifecycle_and_approval(tmp_path):
    async def run():
        script = Path(__file__).parents[1] / 'fixtures' / 'mock_app_server.py'
        worker = CodexAppServer((sys.executable, str(script)))
        await worker.start()
        try:
            assert await worker.models() == {'mock-model': {'medium'}}
            events = []
            async def emit(kind, payload):
                events.append((kind, payload))
                if kind == 'ApprovalRequested':
                    await worker.respond(payload['request_id'], 'decline')
            result = await asyncio.wait_for(worker.run('request', tmp_path, 'mock-model', 'medium', emit), 3)
            assert result.status == 'completed' and result.output == 'hello'
            assert result.usage == {'inputTokens': 5, 'outputTokens': 2}
            assert result.effective_model is None and result.effective_effort is None
            assert [kind for kind, _ in events] == ['TaskOutput', 'ApprovalRequested', 'TokenUsageUpdated']
        finally:
            await worker.close()
    asyncio.run(run())


def test_model_refresh_with_mock_server(tmp_path):
    from ai_harness.routing.catalog import refresh_catalog, read_cache
    async def run():
        script = Path(__file__).parents[1] / 'fixtures' / 'mock_app_server.py'
        path = tmp_path / 'catalog.json'
        catalog = await refresh_catalog((sys.executable, str(script)), path)
        assert catalog[0].model == 'mock-model' and catalog[0].efforts == ('medium',)
        cached = read_cache(path)
        assert cached is not None and cached[1] == catalog
    asyncio.run(run())


def test_cancellation_during_thread_start_is_forwarded(tmp_path):
    async def run():
        script = Path(__file__).parents[1] / 'fixtures' / 'mock_cancel_server.py'
        worker = CodexAppServer((sys.executable, str(script)))
        await worker.start()
        try:
            async def emit(kind, payload):
                pass
            running = asyncio.create_task(worker.run('request', tmp_path, 'mock', 'medium', emit))
            await asyncio.sleep(.03)
            await worker.cancel()
            result = await asyncio.wait_for(running, 2)
            assert result.status == 'cancelled'
        finally:
            await worker.close()
    asyncio.run(run())


def test_app_server_exit_before_initialize_is_reported():
    import pytest
    from ai_harness.workers.jsonrpc import JsonRpcError
    async def run():
        worker = CodexAppServer((sys.executable, '-c', 'raise SystemExit(3)'))
        with pytest.raises((JsonRpcError, BrokenPipeError, ConnectionResetError)):
            await asyncio.wait_for(worker.start(), 3)
        assert worker.process is None
    asyncio.run(run())
