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
