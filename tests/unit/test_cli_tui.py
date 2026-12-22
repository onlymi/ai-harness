import asyncio
from pathlib import Path
from typer.testing import CliRunner
from ai_harness.cli.app import app
from ai_harness.chat.tui import HarnessTUI
from ai_harness.models.event import Event


def test_cli_help_and_models():
    runner = CliRunner()
    assert runner.invoke(app, ['--help']).exit_code == 0
    result = runner.invoke(app, ['models'])
    assert result.exit_code == 0 and 'enabled=False' in result.stdout
    assert runner.invoke(app, ['--mock', 'run', 'test']).exit_code != 0


def test_tui_event_creates_permission_menu():
    async def run():
        ui = HarnessTUI()
        await ui.on_event(Event(type='ApprovalRequested', project_id='p', run_id='r', payload={'request_id': 17, 'method': 'item/commandExecution/requestApproval', 'params': {}}))
        assert ui.approval is not None and ui.approval['request_id'] == 17
        assert 'decline' in ui._choices()
    asyncio.run(run())


def test_real_key_input_and_render_while_service_unavailable():
    import io
    from prompt_toolkit.application.current import create_app_session
    from prompt_toolkit.data_structures import Size
    from prompt_toolkit.input.defaults import create_pipe_input
    from prompt_toolkit.output.vt100 import Vt100_Output

    async def run():
        output_text = io.StringIO()
        output = Vt100_Output(output_text, lambda: Size(rows=24, columns=100), term='xterm-256color', enable_cpr=False)
        with create_pipe_input() as pipe, create_app_session(input=pipe, output=output):
            ui = HarnessTUI()
            ui.status = 'unavailable'
            ui.initialization_error = 'mock offline'
            app_task = asyncio.create_task(ui.application.run_async())
            await asyncio.sleep(0.05)
            for command in ('/help', '/models', '/project', '/queue', 'hello'):
                pipe.send_text(command + '\r')
                await asyncio.sleep(0.08)
            assert '/help /models' in ui.log.text
            assert 'server' in ui.log.text.lower() or '서버' in ui.log.text
            assert 'Project' in ui.log.text and 'Queue empty' in ui.log.text
            assert 'hello' in ui.log.text and 'mock offline' in ui.log.text
            assert '/help /models' in output_text.getvalue()
            ui.application.exit()
            await app_task
    asyncio.run(run())


def test_cli_models_refresh_uses_server_catalog(monkeypatch, tmp_path):
    import importlib
    module = importlib.import_module('ai_harness.cli.app')
    from ai_harness.routing.catalog import ServerModel
    async def refresh(command, cache_path):
        return [ServerModel('id', 'actual-model', 'Actual Model', ('medium',))]
    monkeypatch.setattr(module, 'refresh_catalog', refresh)
    monkeypatch.setattr(module, 'MODEL_CACHE', tmp_path / 'models.json')
    result = CliRunner().invoke(module.app, ['models', '--refresh'])
    assert result.exit_code == 0, result.output
    assert 'actual-model' in result.stdout and 'medium' in result.stdout


def test_project_target_queue_edit_preserves_original_request(tmp_path):
    from ai_harness.execution.request_queue import Request
    async def run():
        first, second = tmp_path / 'one', tmp_path / 'two'
        for root in (first, second):
            root.mkdir()
            (root / 'frontend').mkdir()
            (root / '.harness.toml').write_text('[project]\nname="Example"\n[targets.frontend]\npath="frontend"\n')
        ui = HarnessTUI()
        await ui.submit(f'/project {first}')
        await ui.submit('/target frontend')
        ui.queue.add(Request(ui.project, 'original', ui.target, 'model-id', 'medium'))
        await ui.submit(f'/project {second}')
        await ui.submit('/edit 1 revised')
        request = ui.queue.items()[0]
        assert request.project == first.resolve() and request.target == 'frontend'
        assert request.prompt == 'revised' and request.model == 'model-id' and request.effort == 'medium'
        await ui.submit('/queue')
        assert 'revised' in ui.log.text
    asyncio.run(run())


def test_human_command_does_not_show_session_approval():
    ui = HarnessTUI()
    ui.approval = {'method': 'item/commandExecution/requestApproval', 'params': {'kind': 'humanCommand'}}
    assert 'acceptForSession' not in ui._choices()


def test_cli_default_target_tracks_current_directory(monkeypatch, tmp_path):
    import importlib
    module = importlib.import_module('ai_harness.cli.app')
    from ai_harness.execution.request_queue import Request
    from ai_harness.models.plan import ExecutionPlan
    frontend = tmp_path / 'frontend'
    frontend.mkdir()
    (tmp_path / '.harness.toml').write_text('[project]\nname="X"\n[targets.frontend]\npath="frontend"\n')
    captured = []
    class Prepared:
        def plan(self):
            return ExecutionPlan.model_validate(dict(schema_version='1.0', status='clarification_required', goal='x', requirements=[], clarification_questions=['?'], tasks=[]))
    class Service:
        async def prepare(self, request: Request):
            captured.append(request)
            return Prepared()
    class Worker:
        async def close(self):
            pass
    async def setup(sink):
        return Service(), Worker()
    monkeypatch.setattr(module, 'setup', setup)
    result = CliRunner().invoke(module.app, ['plan', '--project', str(frontend), 'hello'])
    assert result.exit_code == 0, result.output
    assert captured[-1].target == 'frontend'
    result = CliRunner().invoke(module.app, ['plan', '--project', str(frontend), '--target', 'auto', 'hello'])
    assert result.exit_code == 0, result.output
    assert captured[-1].target == 'auto'


def test_menu_mouse_selection_and_resize():
    from prompt_toolkit.data_structures import Point
    from prompt_toolkit.mouse_events import MouseButton, MouseEvent, MouseEventType
    async def run():
        ui = HarnessTUI()
        ui.approval = {'method': 'item/commandExecution/requestApproval', 'params': {}}
        from typing import Any, cast
        fragment = cast(Any, ui._menu()[3])
        handler = fragment[2]
        event = MouseEvent(position=Point(x=0, y=0), event_type=MouseEventType.MOUSE_UP, button=MouseButton.LEFT, modifiers=frozenset())
        handler(event)
        assert ui._choices()[ui.menu_index] == 'decline'
        await ui.submit('/resize 5')
        assert ui._entry_height() == 5
        await ui.submit('/resize reset')
        assert ui.input_height is None
    asyncio.run(run())


def test_plan_render_uses_target_and_model_styles():
    from ai_harness.models.plan import ExecutionPlan
    raw = {'schema_version': '1.0', 'status': 'ready', 'goal': 'g', 'requirements': [{'requirement_id': 'R1', 'description': 'r'}], 'clarification_questions': [], 'tasks': [{'task_id': 'T1', 'title': 'work', 'description': 'scope', 'target': 'frontend', 'prompt': 'do', 'model': 'm', 'effort': 'medium', 'dependencies': [], 'requirement_ids': ['R1'], 'required_context': [], 'required_tools': [], 'acceptance_criteria': ['done'], 'routing_reason': 'reason'}]}
    ui = HarnessTUI()
    ui._render_plan(ExecutionPlan.model_validate(raw))
    assert ('class:frontend', 'frontend  ') in ui.plan_lexer.rows[0]
    assert ('class:model', 'm medium') in ui.plan_lexer.rows[0]


def test_separator_drag_updates_input_height():
    from prompt_toolkit.data_structures import Point
    from prompt_toolkit.mouse_events import MouseButton, MouseEvent, MouseEventType
    ui = HarnessTUI()
    ui.input_height = 3
    ui.separator_row = 12
    fallback = lambda event: 'fallback'
    def mouse(kind, y):
        return MouseEvent(position=Point(x=0, y=y), event_type=kind, button=MouseButton.LEFT, modifiers=frozenset())
    ui._resize_mouse(mouse(MouseEventType.MOUSE_DOWN, 12), fallback)
    ui._resize_mouse(mouse(MouseEventType.MOUSE_MOVE, 10), fallback)
    ui._resize_mouse(mouse(MouseEventType.MOUSE_UP, 10), fallback)
    assert ui.input_height == 5 and ui.drag_origin is None


def test_explicit_mock_mode_does_not_use_app_server(tmp_path):
    async def run():
        (tmp_path / '.harness.toml').write_text('[project]\nname="X"\n[targets.shared]\npath="."\n')
        ui = HarnessTUI(mock=True)
        ui.project = tmp_path
        await ui.initialize_service()
        assert '[MOCK]' in ui.log.text
        assert ui.service is not None
        prepared = await ui.service.prepare(__import__('ai_harness.execution.request_queue', fromlist=['Request']).Request(tmp_path, 'test'))
        await ui.service.approve(prepared)
        result = await ui.service.execute(prepared)
        assert result.status == 'completed' and '[MOCK]' in result.tasks[0].output
        assert not (tmp_path / '.runs').exists()
    asyncio.run(run())


def test_failed_run_does_not_start_pending_queue(tmp_path):
    from types import SimpleNamespace
    from typing import cast
    from ai_harness.application.service import ApplicationService, PreparedPlan
    from ai_harness.execution.request_queue import Request
    async def run():
        class FakeService:
            async def approve(self, prepared):
                pass
            async def execute(self, prepared):
                return SimpleNamespace(status='failed', tasks=[])
        ui = HarnessTUI()
        ui.service = cast(ApplicationService, FakeService())
        prepared = cast(PreparedPlan, SimpleNamespace(request=Request(tmp_path, 'first')))
        ui.prepared = prepared
        ui.menu_selected = True
        ui.queue.add(Request(tmp_path, 'second'))
        await ui.choose()
        assert ui.queue.items()[0].prompt == 'second'
        assert 'Queue paused' in ui.log.text
    asyncio.run(run())
