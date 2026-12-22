import asyncio
import json
from pathlib import Path
import pytest
from ai_harness.application.service import ApplicationService
from ai_harness.execution.request_queue import Request, RequestQueue
from ai_harness.planner.planner import Planner
from ai_harness.workers.base import WorkerResult


def task(id, deps):
    return dict(task_id=id, title=id, description='scope', target='shared', prompt='implement', model='mock', effort='medium', dependencies=deps, requirement_ids=['R1'], required_context=[], required_tools=[], acceptance_criteria=['done'], routing_reason='reason')


class Provider:
    calls = 0
    def generate(self, system, user, schema):
        self.calls += 1
        return json.dumps(dict(schema_version='1.0', status='ready', goal='goal', requirements=[dict(requirement_id='R1', description='req')], clarification_questions=[], tasks=[task('T2', ['T1']), task('T1', [])])), {'input_tokens': 10}


class Worker:
    def __init__(self, fail=False):
        self.calls = []
        self.fail = fail
    async def run(self, prompt, cwd, model, effort, emit):
        self.calls.append((prompt, cwd, model, effort))
        return WorkerResult('failed' if self.fail else 'completed', 'previous output')
    async def cancel(self):
        pass
    async def respond(self, request_id, decision):
        pass


def test_approval_and_sequential_execution(tmp_path):
    async def run():
        (tmp_path / '.harness.toml').write_text('[project]\nname="X"\n[targets.shared]\npath="."\n')
        system = tmp_path / 'prompt'
        system.write_text('system')
        provider, worker = Provider(), Worker()
        events = []
        async def sink(event):
            events.append(event.type)
        service = ApplicationService(Planner(provider, system), worker, {'mock': {'medium'}}, sink)
        plan = await service.prepare(Request(tmp_path, 'original'))
        with pytest.raises(PermissionError):
            await service.execute(plan)
        assert not worker.calls
        await service.approve(plan)
        result = await service.execute(plan)
        assert result.status == 'completed' and provider.calls == 1
        assert [t.task_id for t in result.tasks] == ['T1', 'T2']
        assert 'previous output' in worker.calls[1][0]
        assert all(call[1:] == (tmp_path.resolve(), 'mock', 'medium') for call in worker.calls)
        with pytest.raises(PermissionError):
            await service.execute(plan)
        assert events.count('PlanApproved') == 1
    asyncio.run(run())


def test_queue_preserves_request_settings(tmp_path):
    q = RequestQueue(2)
    req = Request(tmp_path, 'old', target='frontend', model='m', effort='high')
    q.add(req)
    q.edit(0, 'new')
    assert q.pop() == Request(tmp_path, 'new', target='frontend', model='m', effort='high')


def test_failed_run_records_and_stops(tmp_path):
    from ai_harness.tracking.run_tracker import RunTracker
    async def run():
        (tmp_path / '.harness.toml').write_text('[project]\nname="X"\n[targets.shared]\npath="."\n')
        system = tmp_path / 'prompt'
        system.write_text('system')
        provider, worker = Provider(), Worker(fail=True)
        async def sink(event):
            pass
        store = RunTracker(tmp_path / 'runs')
        service = ApplicationService(Planner(provider, system), worker, {'mock': {'medium'}}, sink, tracker=store)
        prepared = await service.prepare(Request(tmp_path, 'secret request'))
        await service.approve(prepared)
        result = await service.execute(prepared)
        assert result.status == 'failed' and len(worker.calls) == 1
        assert [t.status for t in result.tasks] == ['failed', 'skipped']
        path = tmp_path / 'runs' / prepared.project_id / prepared.run_id
        assert {'plan.json', 'result.json', 'usage.json', 'events.jsonl'} == {p.name for p in path.iterdir()}
        assert 'secret request' not in ''.join(p.read_text() for p in path.iterdir())
        assert store.statistics()[0]['status'] == 'failed'
    asyncio.run(run())


def test_full_mock_provider_and_mock_server_flow(tmp_path):
    import sys
    from ai_harness.tracking.run_tracker import RunTracker
    from ai_harness.workers.codex_app_server import CodexAppServer
    async def run():
        (tmp_path / '.harness.toml').write_text('[project]\nname="X"\n[targets.shared]\npath="."\n')
        system = tmp_path / 'prompt'
        system.write_text('system')
        class MockBackbone:
            calls = 0
            def generate(self, system, user, schema):
                self.calls += 1
                row = task('T1', [])
                row['model'] = 'mock-model'
                return json.dumps(dict(schema_version='1.0', status='ready', goal='goal', requirements=[dict(requirement_id='R1', description='req')], clarification_questions=[], tasks=[row])), {'input_tokens': 11}
        backbone = MockBackbone()
        script = Path(__file__).parents[1] / 'fixtures' / 'mock_app_server.py'
        worker = CodexAppServer((sys.executable, str(script)))
        await worker.start()
        try:
            models = await worker.models()
            events = []
            async def sink(event):
                events.append(event.type)
                if event.type == 'ApprovalRequested':
                    await worker.respond(event.payload['request_id'], 'decline')
            store = RunTracker(tmp_path / 'runs')
            service = ApplicationService(Planner(backbone, system), worker, models, sink, tracker=store)
            prepared = await service.prepare(Request(tmp_path, 'Implement requested work'))
            await service.approve(prepared)
            result = await asyncio.wait_for(service.execute(prepared), 3)
            assert backbone.calls == 1 and result.status == 'completed'
            assert result.tasks[0].output == 'hello'
            assert 'ApprovalRequested' in events and 'TokenUsageUpdated' in events
            usage = json.loads((tmp_path / 'runs' / prepared.project_id / prepared.run_id / 'usage.json').read_text())
            assert usage['planning']['input_tokens'] == 11
            assert usage['tasks']['T1']['input_tokens'] == 5
        finally:
            await worker.close()
    asyncio.run(run())


def test_no_active_model_or_invalid_model_never_calls_planner_or_worker(tmp_path):
    async def run():
        (tmp_path / '.harness.toml').write_text('[project]\nname="X"\n[targets.shared]\npath="."\n')
        system = tmp_path / 'prompt'
        system.write_text('system')
        provider, worker, events = Provider(), Worker(), []
        async def sink(event):
            events.append(event.type)
        service = ApplicationService(Planner(provider, system), worker, {}, sink)
        with pytest.raises(ValueError, match='No enabled'):
            await service.prepare(Request(tmp_path, 'request'))
        assert provider.calls == 0 and not worker.calls
        assert events == ['PlanningStarted', 'ModelAvailabilityChecked', 'PlanningFailed']
        service.models = {'mock': {'medium'}}
        with pytest.raises(ValueError, match='Unavailable model'):
            await service.prepare(Request(tmp_path, 'request', model='invalid', effort='medium'))
        assert provider.calls == 0 and not worker.calls
    asyncio.run(run())


def test_task_receives_only_its_scoped_context_and_exclusions(tmp_path):
    async def run():
        (tmp_path / 'frontend').mkdir()
        (tmp_path / 'backend').mkdir()
        (tmp_path / '.harness.toml').write_text('[project]\nname="X"\n[targets.frontend]\npath="frontend"\n[targets.backend]\npath="backend"\n')
        (tmp_path / 'AGENTS.md').write_text('project rules')
        (tmp_path / 'frontend' / 'AGENTS.md').write_text('frontend rules')
        (tmp_path / 'backend' / 'AGENTS.md').write_text('backend rules')
        system = tmp_path / 'prompt'
        system.write_text('system')
        class TargetProvider:
            def generate(self, system, user, schema):
                row = task('T1', [])
                row['target'] = 'frontend'
                return json.dumps(dict(schema_version='1.0', status='ready', goal='goal', requirements=[dict(requirement_id='R1', description='req')], clarification_questions=[], tasks=[row])), {}
        worker = Worker()
        async def sink(event):
            pass
        service = ApplicationService(Planner(TargetProvider(), system), worker, {'mock': {'medium'}}, sink, context_exclude=('frontend/AGENTS.md',))
        prepared = await service.prepare(Request(tmp_path, 'request'))
        await service.approve(prepared)
        await service.execute(prepared)
        prompt = worker.calls[0][0]
        assert 'project rules' in prompt
        assert 'frontend rules' not in prompt and 'backend rules' not in prompt
        assert worker.calls[0][1] == (tmp_path / 'frontend').resolve()
    asyncio.run(run())


def test_planning_failure_saves_safe_record(tmp_path):
    from ai_harness.tracking.run_tracker import RunTracker
    async def run():
        (tmp_path / '.harness.toml').write_text('[project]\nname="X"\n[targets.shared]\npath="."\n')
        system = tmp_path / 'prompt'
        system.write_text('system')
        async def sink(event):
            pass
        service = ApplicationService(Planner(Provider(), system), Worker(), {}, sink, tracker=RunTracker(tmp_path / 'runs'))
        with pytest.raises(ValueError):
            await service.prepare(Request(tmp_path, 'secret content'))
        records = list((tmp_path / 'runs').glob('*/*/result.json'))
        assert len(records) == 1 and json.loads(records[0].read_text())['status'] == 'planning_failed'
        usage = json.loads((records[0].parent / 'usage.json').read_text())
        assert usage['planning']['input_tokens'] is None
        assert 'secret content' not in ''.join(p.read_text() for p in records[0].parent.iterdir())
    asyncio.run(run())


def test_model_revoked_after_approval_blocks_worker(tmp_path):
    async def run():
        (tmp_path / '.harness.toml').write_text('[project]\nname="X"\n[targets.shared]\npath="."\n')
        system = tmp_path / 'prompt'
        system.write_text('system')
        provider, worker = Provider(), Worker()
        async def sink(event):
            pass
        current = {'mock': {'medium'}}
        async def refresh():
            return dict(current)
        service = ApplicationService(Planner(provider, system), worker, dict(current), sink, refresh_models=refresh)
        prepared = await service.prepare(Request(tmp_path, 'request'))
        await service.approve(prepared)
        current.clear()
        with pytest.raises(ValueError, match='model or effort'):
            await service.execute(prepared)
        assert not worker.calls and provider.calls == 1
    asyncio.run(run())


def test_end_to_end_mock_through_tui(tmp_path):
    import io
    import sys
    from prompt_toolkit.application.current import create_app_session
    from prompt_toolkit.data_structures import Size
    from prompt_toolkit.input.defaults import create_pipe_input
    from prompt_toolkit.output.vt100 import Vt100_Output
    from ai_harness.chat.tui import HarnessTUI
    from ai_harness.tracking.run_tracker import RunTracker
    from ai_harness.workers.codex_app_server import CodexAppServer
    async def wait_for(predicate):
        for _ in range(150):
            if predicate():
                return
            await asyncio.sleep(.02)
        raise AssertionError('Timed out waiting for TUI state')
    async def run():
        (tmp_path / '.harness.toml').write_text('[project]\nname="X"\n[targets.shared]\npath="."\n')
        system = tmp_path / 'system.md'
        system.write_text('planner')
        class Backbone:
            calls = 0
            def generate(self, system, user, schema):
                self.calls += 1
                row = task('T1', [])
                row['model'] = 'mock-model'
                return json.dumps(dict(schema_version='1.0', status='ready', goal='goal', requirements=[dict(requirement_id='R1', description='req')], clarification_questions=[], tasks=[row])), {'input_tokens': 11}
        backbone = Backbone()
        script = Path(__file__).parents[1] / 'fixtures' / 'mock_app_server.py'
        worker = CodexAppServer((sys.executable, str(script)))
        await worker.start()
        try:
            output = Vt100_Output(io.StringIO(), lambda: Size(rows=30, columns=100), term='xterm-256color', enable_cpr=False)
            with create_pipe_input() as pipe, create_app_session(input=pipe, output=output):
                ui = HarnessTUI()
                ui.project = tmp_path
                ui.service = ApplicationService(Planner(backbone, system), worker, {'mock-model': {'medium'}}, ui.on_event, tracker=RunTracker(tmp_path / 'runs'))
                running = asyncio.create_task(ui.application.run_async())
                await asyncio.sleep(.05)
                pipe.send_text('test request\r')
                await wait_for(lambda: ui.prepared is not None)
                assert not worker.thread_id
                pipe.send_text('\r')
                await asyncio.sleep(.05)
                assert not worker.thread_id
                pipe.send_text('\x1b[A\x1b[B\r')
                await wait_for(lambda: ui.approval is not None)
                pipe.send_text('\x1b[B\x1b[B\r')
                await wait_for(lambda: bool(ui.history))
                assert ui.history[-1]['status'] == 'completed'
                assert backbone.calls == 1 and 'hello' in ui.log.text
                records = list((tmp_path / 'runs').glob('*/*/usage.json'))
                assert len(records) == 1 and json.loads(records[0].read_text())['tasks']['T1']['input_tokens'] == 5
                event_log = records[0].parent / 'events.jsonl'
                assert any(json.loads(line)['type'] == 'ApprovalResolved' for line in event_log.read_text().splitlines())
                ui.application.exit()
                await running
        finally:
            await worker.close()
    asyncio.run(run())


def test_context_failure_during_execution_persists_previous_usage(monkeypatch, tmp_path):
    from ai_harness.tracking.run_tracker import RunTracker
    import importlib
    service_module = importlib.import_module('ai_harness.application.service')
    async def run():
        (tmp_path / '.harness.toml').write_text('[project]\nname="X"\n[targets.shared]\npath="."\n')
        system = tmp_path / 'prompt'
        system.write_text('system')
        class EmittingWorker(Worker):
            async def run(self, prompt, cwd, model, effort, emit):
                await emit('TokenUsageUpdated', {'usage': {'inputTokens': 7}})
                return WorkerResult('completed', 'done')
        original = service_module.collect_context
        count = 0
        def context(*args, **kwargs):
            nonlocal count
            count += 1
            if count == 3:
                raise OSError('context unavailable')
            return original(*args, **kwargs)
        monkeypatch.setattr(service_module, 'collect_context', context)
        async def sink(event):
            pass
        service = ApplicationService(Planner(Provider(), system), EmittingWorker(), {'mock': {'medium'}}, sink, tracker=RunTracker(tmp_path / 'runs'))
        prepared = await service.prepare(Request(tmp_path, 'request'))
        await service.approve(prepared)
        with pytest.raises(OSError, match='context unavailable'):
            await service.execute(prepared)
        directory = tmp_path / 'runs' / prepared.project_id / prepared.run_id
        assert json.loads((directory / 'result.json').read_text())['status'] == 'failed'
        assert json.loads((directory / 'usage.json').read_text())['tasks']['T1']['input_tokens'] == 7
    asyncio.run(run())


def test_revocation_records_failed_run(tmp_path):
    from ai_harness.tracking.run_tracker import RunTracker
    async def run():
        (tmp_path / '.harness.toml').write_text('[project]\nname="X"\n[targets.shared]\npath="."\n')
        system = tmp_path / 'prompt'
        system.write_text('system')
        current = {'mock': {'medium'}}
        async def refresh():
            return dict(current)
        events = []
        async def sink(event):
            events.append(event.type)
        service = ApplicationService(Planner(Provider(), system), Worker(), dict(current), sink, tracker=RunTracker(tmp_path / 'runs'), refresh_models=refresh)
        prepared = await service.prepare(Request(tmp_path, 'request'))
        await service.approve(prepared)
        current.clear()
        with pytest.raises(ValueError):
            await service.execute(prepared)
        record = json.loads((tmp_path / 'runs' / prepared.project_id / prepared.run_id / 'result.json').read_text())
        assert record['status'] == 'failed' and all(t['status'] == 'skipped' for t in record['tasks'])
        assert events[-1] == 'RunFailed'
    asyncio.run(run())


def test_cancelling_during_planning_discards_returned_plan(tmp_path):
    import threading
    async def run():
        (tmp_path / '.harness.toml').write_text('[project]\nname="X"\n[targets.shared]\npath="."\n')
        system = tmp_path / 'prompt'
        system.write_text('system')
        entered, release = threading.Event(), threading.Event()
        class SlowProvider(Provider):
            def generate(self, system, user, schema):
                entered.set()
                assert release.wait(2)
                return super().generate(system, user, schema)
        async def sink(event):
            pass
        worker = Worker()
        service = ApplicationService(Planner(SlowProvider(), system), worker, {'mock': {'medium'}}, sink)
        pending = asyncio.create_task(service.prepare(Request(tmp_path, 'request')))
        assert await asyncio.to_thread(entered.wait, 2)
        await service.cancel()
        release.set()
        with pytest.raises(RuntimeError, match='Planning cancelled'):
            await pending
        assert not worker.calls
    asyncio.run(run())


def test_mock_server_crash_preserves_received_usage(tmp_path):
    import sys
    from ai_harness.tracking.run_tracker import RunTracker
    from ai_harness.workers.codex_app_server import CodexAppServer
    async def run():
        (tmp_path / '.harness.toml').write_text('[project]\nname="X"\n[targets.shared]\npath="."\n')
        system = tmp_path / 'prompt'
        system.write_text('system')
        script = Path(__file__).parents[1] / 'fixtures' / 'mock_crash_server.py'
        worker = CodexAppServer((sys.executable, str(script)))
        await worker.start()
        try:
            async def sink(event):
                pass
            service = ApplicationService(Planner(Provider(), system), worker, {'mock': {'medium'}}, sink, tracker=RunTracker(tmp_path / 'runs'))
            prepared = await service.prepare(Request(tmp_path, 'request'))
            await service.approve(prepared)
            result = await asyncio.wait_for(service.execute(prepared), 3)
            assert result.status == 'failed' and result.tasks[1].status == 'skipped'
            path = tmp_path / 'runs' / prepared.project_id / prepared.run_id / 'usage.json'
            assert json.loads(path.read_text())['tasks']['T1']['input_tokens'] == 8
        finally:
            await worker.close()
    asyncio.run(run())


def test_rejected_plan_records_cancellation_and_never_runs(tmp_path):
    from ai_harness.tracking.run_tracker import RunTracker
    async def run():
        (tmp_path / '.harness.toml').write_text('[project]\nname="X"\n[targets.shared]\npath="."\n')
        system = tmp_path / 'prompt'
        system.write_text('system')
        worker = Worker()
        async def sink(event):
            pass
        service = ApplicationService(Planner(Provider(), system), worker, {'mock': {'medium'}}, sink, tracker=RunTracker(tmp_path / 'runs'))
        prepared = await service.prepare(Request(tmp_path, 'request'))
        await service.reject(prepared)
        with pytest.raises(PermissionError):
            await service.execute(prepared)
        result = json.loads((tmp_path / 'runs' / prepared.project_id / prepared.run_id / 'result.json').read_text())
        assert result['status'] == 'cancelled' and not worker.calls
    asyncio.run(run())


@pytest.mark.parametrize(('request_text', 'targets', 'constraint'), [
    ('단순 요청', ['shared'], 'auto'),
    ('복합 요청', ['shared', 'frontend'], 'auto'),
    ('프론트엔드 요청', ['frontend'], 'frontend'),
    ('백엔드 요청', ['backend'], 'backend'),
    ('풀스택 요청', ['backend', 'frontend'], 'auto'),
])
def test_mock_plans_preserve_request_and_target_constraints(tmp_path, request_text, targets, constraint):
    async def run():
        (tmp_path / 'frontend').mkdir()
        (tmp_path / 'backend').mkdir()
        (tmp_path / '.harness.toml').write_text('[project]\nname="X"\n[targets.shared]\npath="."\n[targets.frontend]\npath="frontend"\n[targets.backend]\npath="backend"\n')
        prompt_file = tmp_path / 'prompt'
        prompt_file.write_text('system')
        class ProviderForScenario:
            calls = 0
            def generate(self, system, user, schema):
                self.calls += 1
                assert json.loads(user)['user_request'] == request_text
                tasks = []
                for index, target in enumerate(targets):
                    row = task(f'T{index + 1}', [f'T{index}'] if index else [])
                    row['target'] = target
                    tasks.append(row)
                return json.dumps(dict(schema_version='1.0', status='ready', goal=request_text, requirements=[dict(requirement_id='R1', description=request_text)], clarification_questions=[], tasks=tasks)), {}
        provider, worker = ProviderForScenario(), Worker()
        async def sink(event):
            pass
        service = ApplicationService(Planner(provider, prompt_file), worker, {'mock': {'medium'}}, sink)
        prepared = await service.prepare(Request(tmp_path, request_text, constraint))
        await service.approve(prepared)
        result = await service.execute(prepared)
        assert result.status == 'completed' and provider.calls == 1
        assert len(worker.calls) == len(targets)
        assert all(request_text in call[0] for call in worker.calls)
    asyncio.run(run())


def test_requested_context_is_bounded_and_delivered(tmp_path):
    async def run():
        (tmp_path / '.harness.toml').write_text('[project]\nname="X"\n[targets.shared]\npath="."\n')
        (tmp_path / 'notes.txt').write_text('relevant context')
        (tmp_path / 'private.key').write_text('secret')
        system = tmp_path / 'prompt'
        system.write_text('system')
        class ContextProvider:
            def __init__(self):
                self.path = 'notes.txt'
            def generate(self, system, user, schema):
                row = task('T1', [])
                row['required_context'] = [self.path]
                return json.dumps(dict(schema_version='1.0', status='ready', goal='goal', requirements=[dict(requirement_id='R1', description='req')], clarification_questions=[], tasks=[row])), {}
        provider, worker = ContextProvider(), Worker()
        async def sink(event):
            pass
        service = ApplicationService(Planner(provider, system), worker, {'mock': {'medium'}}, sink)
        prepared = await service.prepare(Request(tmp_path, 'request'))
        await service.approve(prepared)
        await service.execute(prepared)
        assert 'relevant context' in worker.calls[0][0]
        provider.path = 'private.key'
        with pytest.raises(ValueError, match='Invalid required context'):
            await service.prepare(Request(tmp_path, 'request'))
        assert len(worker.calls) == 1
    asyncio.run(run())
