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
            assert result.effective_model == 'mock-model' and result.effective_effort is None
            assert [kind for kind, _ in events] == ['TaskOutput', 'ApprovalRequested', 'TokenUsageUpdated']
        finally:
            await worker.close()
    asyncio.run(run())
