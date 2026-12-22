"""Event-driven, full-screen client. All state changes run on the UI event loop."""
from __future__ import annotations
import asyncio
from pathlib import Path
from typing import Any
from prompt_toolkit.application import Application
from prompt_toolkit.completion import WordCompleter
from prompt_toolkit.document import Document
from prompt_toolkit.formatted_text import StyleAndTextTuples
from prompt_toolkit.key_binding import KeyBindings
from prompt_toolkit.layout import HSplit, Layout, Window
from prompt_toolkit.layout.controls import FormattedTextControl
from prompt_toolkit.styles import Style
from prompt_toolkit.widgets import TextArea
from ai_harness.application.service import ApplicationService, PreparedPlan
from ai_harness.execution.request_queue import Request, RequestQueue
from ai_harness.models.event import Event


class HarnessTUI:
    def __init__(self) -> None:
        self.service: ApplicationService | None = None
        self.worker: Any = None
        self.project = Path.cwd()
        self.target = 'auto'
        self.queue = RequestQueue()
        self.prepared: PreparedPlan | None = None
        self.approval: dict[str, Any] | None = None
        self.menu_index = 0
        self.busy = False
        self.status = 'starting'
        self.log = TextArea(read_only=True, scrollbar=True, focusable=True, wrap_lines=True)
        self.entry = TextArea(prompt='cx> ', multiline=True, height=3, completer=WordCompleter(['/help', '/queue', '/remove', '/stop', '/clear', '/stats', '/exit'], sentence=True))
        self.plan = TextArea(read_only=True, height=7, scrollbar=True)
        self.menu = FormattedTextControl(self._menu)
        bindings = KeyBindings()

        @bindings.add('enter', eager=True)
        def enter(event: Any) -> None:
            if self.approval is not None or self.prepared is not None:
                event.app.create_background_task(self.choose())
            else:
                text = self.entry.text.strip()
                self.entry.buffer.reset()
                if text:
                    event.app.create_background_task(self.submit(text))

        @bindings.add('escape', 'enter', eager=True)
        def newline(event: Any) -> None:
            self.entry.buffer.insert_text('\n')

        @bindings.add('up')
        def up(event: Any) -> None:
            if self.approval is not None or self.prepared is not None:
                self.menu_index = (self.menu_index - 1) % len(self._choices())
            else:
                self.entry.buffer.cursor_up()

        @bindings.add('down')
        def down(event: Any) -> None:
            if self.approval is not None or self.prepared is not None:
                self.menu_index = (self.menu_index + 1) % len(self._choices())
            else:
                self.entry.buffer.cursor_down()

        @bindings.add('f2')
        def focus_log(event: Any) -> None:
            event.app.layout.focus(self.log)

        @bindings.add('f4')
        def focus_entry(event: Any) -> None:
            self.log.buffer.cursor_position = len(self.log.text)
            event.app.layout.focus(self.entry)

        @bindings.add('c-c')
        def stop(event: Any) -> None:
            if self.entry.text:
                self.entry.buffer.reset()
            elif self.service:
                event.app.create_background_task(self.service.cancel())

        @bindings.add('c-d')
        def exit_app(event: Any) -> None:
            if not self.busy:
                event.app.exit()

        self.application: Application[None] = Application(layout=Layout(HSplit([
            Window(FormattedTextControl(lambda: [('class:header', f'  CX Interactive                                      {self.project.name} · {self.target}  ')]), height=1),
            self.log,
            Window(FormattedTextControl(' Execution Plan'), height=1), self.plan,
            Window(self.menu, height=4),
            Window(FormattedTextControl(lambda: f' Queue: {len(self.queue.items())} · {self.status}'), height=1),
            self.entry,
            Window(FormattedTextControl(lambda: [('class:header', ' Auto Routing  ·  /help  ·  F2 log  ·  F4 latest  ·  Ctrl+C stop ')]), height=1),
        ]), focused_element=self.entry), key_bindings=bindings, mouse_support=True, full_screen=True, style=Style.from_dict({'': 'bg:#10141c #ffffff', 'header': 'bg:#202936 #ffffff', 'text-area': 'bg:#1b2330 #ffffff', 'selected': 'bg:#16484c #22d3ee'}))

    def _append(self, text: str) -> None:
        self.log.buffer.set_document(Document(self.log.text + text + '\n', cursor_position=len(self.log.text + text + '\n')), bypass_readonly=True)
        self.application.invalidate()

    def _choices(self) -> list[str]:
        if self.approval is not None:
            method = self.approval['method']
            return ['accept', 'decline'] if method == 'item/permissions/requestApproval' else ['accept', 'acceptForSession', 'decline', 'cancel']
        return ['실행', '계획 상세 보기', '취소'] if self.prepared else []

    def _menu(self) -> StyleAndTextTuples:
        choices = self._choices()
        if not choices:
            return [('', '')]
        title = ' Codex permission approval' if self.approval else ' 실행 계획을 승인하시겠습니까?'
        fragments: StyleAndTextTuples = [('', title + '\n')]
        for i, choice in enumerate(choices):
            fragments.append(('class:selected' if i == self.menu_index else '', (' ❯ ' if i == self.menu_index else '   ') + choice + '\n'))
        return fragments

    async def on_event(self, event: Event) -> None:
        self.status = event.type
        if event.type == 'ApprovalRequested':
            self.approval = event.payload
            self.menu_index = 0
            self._append(f"Permission request: {event.payload}")
        elif event.type == 'TaskOutput':
            self._append(str(event.payload.get('delta') or event.payload.get('item')))
        elif event.type in ('TaskStarted', 'TaskCompleted', 'TaskFailed', 'RunCompleted', 'RunFailed'):
            self._append(f'{event.type} {event.task_id or ""}')
        self.application.invalidate()

    async def submit(self, text: str) -> None:
        if text == '/exit':
            if not self.busy:
                self.application.exit()
            return
        if text == '/clear':
            self.log.buffer.set_document(Document(''), bypass_readonly=True)
            return
        if text == '/help':
            self._append('/help /queue /remove N /stop /clear /exit · Alt+Enter newline')
            return
        if text == '/stats':
            from ai_harness.config.loader import load_settings
            from ai_harness.tracking.run_tracker import RunTracker
            self._append(str(RunTracker(load_settings().storage_path).statistics()))
            return
        if text == '/queue':
            self._append('\n'.join(f'{i+1}: {r.prompt}' for i, r in enumerate(self.queue.items())) or 'Queue empty')
            return
        if text.startswith('/remove '):
            try:
                index = int(text.split()[1]) - 1
                if index < 0:
                    raise ValueError('Invalid queue index')
                self.queue.remove(index)
            except (ValueError, IndexError):
                self._append('Invalid queue index')
            return
        if text == '/stop':
            if self.service:
                await self.service.cancel()
            return
        if text.startswith('/'):
            self._append('Unknown command')
            return
        if not self.service:
            self._append('Service unavailable')
            return
        request = Request(self.project, text, self.target)
        if self.busy or self.prepared:
            self.queue.add(request)
            self._append('Request queued')
            return
        await self._prepare(request)

    async def _prepare(self, request: Request) -> None:
        assert self.service is not None
        self.busy = True
        self._append(f'❯ {request.prompt}')
        try:
            prepared = await self.service.prepare(request)
            plan = prepared.plan()
            if plan.status == 'clarification_required':
                self._append('\n'.join(plan.clarification_questions))
            else:
                self.prepared = prepared
                self.menu_index = 0
                rows = [f'{task.task_id}  {task.target}  {task.title}  {task.model} {task.effort}  deps: {", ".join(task.dependencies) or "—"}\n  {task.routing_reason}' for task in plan.tasks]
                self.plan.buffer.set_document(Document('\n'.join(rows)), bypass_readonly=True)
        except Exception as exc:
            self._append(f'Error: {exc}')
        finally:
            self.busy = False
            self.application.invalidate()

    async def choose(self) -> None:
        if self.service is None:
            return
        choice = self._choices()[self.menu_index]
        if self.approval is not None:
            approval, self.approval = self.approval, None
            try:
                await self.service.respond_approval(approval['request_id'], choice)
            except Exception as exc:
                self._append(f'Approval error: {exc}')
            return
        if self.prepared is None:
            return
        if choice == '계획 상세 보기':
            self._append(self.prepared.plan().model_dump_json(indent=2))
            return
        prepared, self.prepared = self.prepared, None
        if choice == '취소':
            self._append('Plan cancelled')
            return
        self.busy = True
        try:
            await self.service.approve(prepared)
            await self.service.execute(prepared)
        except Exception as exc:
            self._append(f'Error: {exc}')
        finally:
            self.busy = False
            self.application.invalidate()
        request = self.queue.pop()
        if request:
            await self._prepare(request)

    async def run(self) -> None:
        from ai_harness.cli.app import setup
        async def initialize() -> None:
            try:
                self.service, self.worker = await setup(self.on_event)
                self.status = 'ready'
            except Exception as exc:
                self.status = 'unavailable'
                self._append(f'Initialization error: {exc}')
            self.application.invalidate()
        async def start() -> None:
            await initialize()
        def schedule() -> None:
            self.application.create_background_task(start())
        self.application.pre_run_callables.append(schedule)
        try:
            await self.application.run_async()
        finally:
            if self.worker:
                await self.worker.close()


def run_tui() -> None:
    asyncio.run(HarnessTUI().run())
