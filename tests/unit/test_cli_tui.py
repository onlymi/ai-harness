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
