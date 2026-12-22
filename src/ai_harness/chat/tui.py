"""Event-driven, full-screen client. All state changes run on the UI event loop."""
from __future__ import annotations
import asyncio
import subprocess
import sys
from pathlib import Path
from typing import Any
from prompt_toolkit.application import Application
from prompt_toolkit.completion import WordCompleter
from prompt_toolkit.document import Document
from prompt_toolkit.lexers import Lexer
from prompt_toolkit.filters import Condition
from prompt_toolkit.formatted_text import StyleAndTextTuples
from prompt_toolkit.key_binding import KeyBindings
from prompt_toolkit.layout import HSplit, Layout, Window, ConditionalContainer
from prompt_toolkit.layout.dimension import Dimension
from prompt_toolkit.mouse_events import MouseButton, MouseEventType
from prompt_toolkit.utils import get_cwidth
from prompt_toolkit.layout.controls import FormattedTextControl
from prompt_toolkit.styles import Style
from prompt_toolkit.widgets import TextArea
from ai_harness.application.service import ApplicationService, PreparedPlan
from ai_harness.execution.request_queue import Request, RequestQueue
from ai_harness.models.event import Event
from ai_harness.workers.approval_manager import approval_choices


class PlanLexer(Lexer):
    def __init__(self) -> None:
        self.rows: list[list[tuple[str, str]]] = []

    def lex_document(self, document: Document) -> Any:
        def line(index: int) -> list[tuple[str, str]]:
            return self.rows[index] if index < len(self.rows) else [('', document.lines[index])]
        return line


class HarnessTUI:
    def __init__(self, *, mock: bool = False) -> None:
        self.mock = mock
        self.service: ApplicationService | None = None
        self.worker: Any = None
        self.project = Path.cwd()
        self.target = 'auto'
        try:
            from ai_harness.workspace.resolver import resolve_project
            project, self.target = resolve_project(self.project)
            self.project = project.root
        except (OSError, ValueError):
            pass
        self.model: str | None = None
        self.effort: str | None = None
        self.input_height: int | None = None
        self.drag_origin: tuple[int, int] | None = None
        self.separator_row: int | None = None
        self.history: list[dict[str, str]] = []
        from ai_harness.config.loader import load_settings
        self.queue = RequestQueue(load_settings().max_pending_requests)
        self.prepared: PreparedPlan | None = None
        self.approval: dict[str, Any] | None = None
        self.menu_index = 0
        self.menu_selected = False
        self.busy = False
        self.follow_log = True
        self.status = 'starting'
        self.initialization_error: str | None = None
        self.log = TextArea(text='AI Harness · /help\n', read_only=True, scrollbar=True, focusable=True, wrap_lines=True, height=Dimension(min=3, weight=1))
        self.entry = TextArea(prompt='cx> ', multiline=True, height=lambda: Dimension.exact(self._entry_height()), completer=WordCompleter(['/help', '/models', '/models refresh', '/project', '/project list', '/target', '/model', '/queue', '/edit', '/remove', '/history', '/last', '/continue', '/load', '/plan', '/approval', '/resize', '/stop', '/clear', '/stats', '/exit'], sentence=True))
        self.plan_lexer = PlanLexer()
        self.plan = TextArea(read_only=True, height=7, scrollbar=True, lexer=self.plan_lexer)
        self.menu = FormattedTextControl(self._menu)
        self.separator = Window(FormattedTextControl(lambda: '─' * max(1, self.application.output.get_size().columns)), height=1)
        bindings = KeyBindings()

        input_focus = Condition(lambda: self.application.layout.has_focus(self.entry))

        @bindings.add('enter', filter=input_focus, eager=True)
        def enter(event: Any) -> None:
            text = self.entry.text.strip()
            if text:
                self.entry.buffer.reset()
                event.app.create_background_task(self.submit(text))
            elif self.approval is not None or self.prepared is not None:
                event.app.create_background_task(self.choose())

        @bindings.add('escape', 'enter', filter=input_focus, eager=True)
        def newline(event: Any) -> None:
            self.entry.buffer.insert_text('\n')

        @bindings.add('up', filter=input_focus)
        def up(event: Any) -> None:
            if self.approval is not None or self.prepared is not None:
                self.menu_index = (self.menu_index - 1) % len(self._choices())
                self.menu_selected = True
            else:
                self.entry.buffer.cursor_up()

        @bindings.add('down', filter=input_focus)
        def down(event: Any) -> None:
            if self.approval is not None or self.prepared is not None:
                self.menu_index = (self.menu_index + 1) % len(self._choices())
                self.menu_selected = True
            else:
                self.entry.buffer.cursor_down()

        @bindings.add('pageup')
        def page_up(event: Any) -> None:
            self.follow_log = False
            event.app.layout.focus(self.log)
            doc = self.log.buffer.document
            self.log.buffer.cursor_position = doc.translate_row_col_to_index(max(0, doc.cursor_position_row - 12), 0)

        @bindings.add('pagedown')
        def page_down(event: Any) -> None:
            event.app.layout.focus(self.log)
            doc = self.log.buffer.document
            self.log.buffer.cursor_position = doc.translate_row_col_to_index(min(doc.line_count - 1, doc.cursor_position_row + 12), 0)

        @bindings.add('f2')
        def focus_log(event: Any) -> None:
            event.app.layout.focus(self.log)

        @bindings.add('f4')
        def focus_entry(event: Any) -> None:
            self.follow_log = True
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
            Window(FormattedTextControl(lambda: [('class:header', f'  CX Interactive {"[MOCK]" if self.mock else "[LIVE]"}                              {self.project.name} · {self.target}  ')]), height=1),
            self.log,
            ConditionalContainer(HSplit([Window(FormattedTextControl(' Execution Plan'), height=1), self.plan]), filter=Condition(lambda: bool(self.plan.text))),
            ConditionalContainer(Window(self.menu, height=6), filter=Condition(lambda: bool(self._choices()))),
            Window(FormattedTextControl(lambda: f' Queue: {len(self.queue.items())} · {self.status}'), height=1),
            self.separator,
            self.entry,
            Window(FormattedTextControl(lambda: [('class:header', f' {self.model or "Auto Routing"} {self.effort or ""}  ·  /help  ·  F2 log  ·  F4 latest  ·  Ctrl+C stop ')]), height=1),
        ]), focused_element=self.entry), key_bindings=bindings, mouse_support=True, full_screen=True, style=Style.from_dict({'': 'bg:#10141c #ffffff', 'header': 'bg:#202936 #ffffff', 'text-area': 'bg:#1b2330 #ffffff', 'selected': 'bg:#16484c #22d3ee', 'frontend': '#6ee7b7', 'backend': '#fcd34d', 'shared': '#c4b5fd', 'model': '#93c5fd'}))
        self._install_mouse_handlers()
        self.application.after_render += self._capture_resize_drag

    def _resize_mouse(self, event: Any, fallback: Any) -> Any:
        if event.event_type == MouseEventType.MOUSE_DOWN and event.button == MouseButton.LEFT and event.position.y == self.separator_row:
            self.drag_origin = (event.position.y, self._entry_height())
            return None
        if self.drag_origin is not None and event.event_type in (MouseEventType.MOUSE_MOVE, MouseEventType.MOUSE_UP):
            origin, height = self.drag_origin
            self.input_height = max(1, min(20, height + origin - event.position.y))
            if event.event_type == MouseEventType.MOUSE_UP:
                self.drag_origin = None
            self.application.invalidate()
            return None
        return fallback(event)

    def _capture_resize_drag(self, application: Any) -> None:
        # prompt_toolkit has no public global-drag hook; guard this compatibility
        # path so unsupported versions retain /resize and normal mouse behavior.
        screen = getattr(application.renderer, 'last_rendered_screen', None)
        handlers = getattr(getattr(application.renderer, 'mouse_handlers', None), 'mouse_handlers', None)
        if screen is None or handlers is None:
            return
        position = screen.visible_windows_to_write_positions.get(self.separator)
        if position is None:
            return
        self.separator_row = position.ypos
        for row in handlers.values():
            for column, original in list(row.items()):
                if getattr(original, '_harness_resize', False):
                    continue
                def handle(event: Any, fallback: Any = original) -> Any:
                    return self._resize_mouse(event, fallback)
                setattr(handle, '_harness_resize', True)
                row[column] = handle

    def _install_mouse_handlers(self) -> None:
        for area in (self.log, self.entry):
            original = area.control.mouse_handler

            def handle(mouse_event: Any, area: Any = area, original: Any = original) -> Any:
                event = mouse_event
                if event.event_type == MouseEventType.MOUSE_DOWN and event.button == MouseButton.LEFT:
                    self.application.layout.focus(area)
                    if area is self.log:
                        self.follow_log = False
                if area is self.log and event.event_type in (MouseEventType.SCROLL_UP, MouseEventType.SCROLL_DOWN):
                    self.follow_log = False
                result = original(event)
                if event.event_type == MouseEventType.MOUSE_UP and event.button == MouseButton.LEFT and area.buffer.selection_state:
                    _, selected = area.buffer.document.cut_selection()
                    if selected.text:
                        self.application.clipboard.set_text(selected.text)
                        if sys.platform == 'darwin':
                            try:
                                subprocess.run(['pbcopy'], input=selected.text, text=True, check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, timeout=2)
                            except (OSError, subprocess.SubprocessError):
                                self._append('Clipboard copy failed')
                return result
            area.control.mouse_handler = handle

    def _render_plan(self, plan: Any) -> None:
        fragments: list[list[tuple[str, str]]] = []
        for task in plan.tasks:
            target_style = task.target if task.target in ('frontend', 'backend') else 'shared'
            clean = lambda value: str(value).replace('\n', ' ').replace('\r', ' ')
            fragments.append([('', f'{clean(task.task_id)}  '), (f'class:{target_style}', f'{clean(task.target)}  '), ('', f'{clean(task.title)}  '), ('class:model', f'{clean(task.model)} {clean(task.effort)}'), ('', f'  deps: {", ".join(map(clean, task.dependencies)) or "—"}')])
            fragments.append([('', f'  {clean(task.routing_reason)}')])
        self.plan_lexer.rows = fragments
        text = '\n'.join(''.join(value for _, value in row) for row in fragments)
        self.plan.buffer.set_document(Document(text), bypass_readonly=True)

    def _entry_height(self) -> int:
        if self.input_height is not None:
            return self.input_height
        try:
            size = self.application.output.get_size()
            width = max(1, size.columns - 4)
            lines = sum(max(1, (get_cwidth(line) + width - 1) // width) for line in self.entry.text.split('\n'))
            return min(5, max(1, size.rows - 8), lines)
        except (AttributeError, OSError):
            return 1

    def _append(self, text: str) -> None:
        combined = self.log.text + text + '\n'
        dropped = max(0, len(combined) - 200000)
        combined = combined[dropped:]
        selection = self.log.buffer.selection_state
        cursor = len(combined) if self.follow_log and selection is None else max(0, min(self.log.buffer.cursor_position - dropped, len(combined)))
        self.log.buffer.set_document(Document(combined, cursor_position=cursor), bypass_readonly=True)
        if selection is not None:
            selection.original_cursor_position = max(0, selection.original_cursor_position - dropped)
            self.log.buffer.selection_state = selection
        self.application.invalidate()

    def _choices(self) -> list[str]:
        if self.approval is not None:
            return approval_choices(self.approval['method'], self.approval.get('params', {}))
        return ['실행', '계획 상세 보기', '취소'] if self.prepared else []

    def _menu(self) -> StyleAndTextTuples:
        choices = self._choices()
        if not choices:
            return [('', '')]
        title = ' Codex permission approval' if self.approval else ' 실행 계획을 승인하시겠습니까?'
        fragments: StyleAndTextTuples = [('', title + '\n')]
        start = max(0, self.menu_index - 4)
        for i in range(start, min(len(choices), start + 5)):
            choice = choices[i]
            label = choice
            if self.approval and choice.startswith('network:'):
                item = self.approval.get('params', {}).get('proposedNetworkPolicyAmendments', [])[int(choice.split(':', 1)[1])]
                label = f'{choice} ({item.get("action")} {item.get("host")})'
            elif choice == 'acceptSimilar':
                label = 'acceptSimilar (proposed command policy)'
            def select(event: Any, index: int = i) -> None:
                if event.event_type == MouseEventType.MOUSE_UP:
                    self.menu_index = index
                    self.menu_selected = True
                    self.application.invalidate()
            fragments.append(('class:selected' if i == self.menu_index else '', (' ❯ ' if i == self.menu_index else '   ') + label + '\n', select))
        return fragments

    async def on_event(self, event: Event) -> None:
        self.status = event.type
        if event.type == 'ApprovalRequested':
            self.approval = event.payload
            self.menu_index = 0
            self.menu_selected = False
            self._append(f"Permission request: {event.payload}")
        elif event.type == 'TaskOutput':
            self._append(str(event.payload.get('delta') or event.payload.get('item')))
        elif event.type in ('PlanningStarted', 'ModelAvailabilityChecked', 'ContextCollectionStarted', 'BackboneStarted', 'PlanningCompleted', 'PlanningFailed', 'PlanValidationFailed', 'ClarificationRequired', 'PlanApprovalRequired', 'ApprovalResolved', 'TaskStarted', 'TaskCompleted', 'TaskFailed', 'TaskCancelled', 'RunCompleted', 'RunFailed', 'RunCancelled'):
            labels = {'PlanningStarted': '계획 생성 시작', 'ModelAvailabilityChecked': '모델 사용 가능 여부 확인', 'ContextCollectionStarted': '프로젝트 Context 수집', 'BackboneStarted': 'Backbone 호출', 'PlanningCompleted': '계획 생성 완료', 'PlanApprovalRequired': '계획 승인 대기', 'PlanningFailed': '계획 생성 실패', 'PlanValidationFailed': '계획 검증 실패'}
            self._append(f'{labels.get(event.type, event.type)} {event.task_id or ""}')
        self.application.invalidate()

    async def submit(self, text: str) -> None:
        if text == '/exit':
            if not self.busy:
                self.application.exit()
            else:
                self._append('작업 중입니다. /stop으로 취소한 뒤 종료하세요.')
            return
        if text == '/clear':
            self.log.buffer.set_document(Document(''), bypass_readonly=True)
            return
        if text == '/help':
            self._append('/help /models [refresh] /project [list|path] /target [name|auto] /model [auto|id effort] /queue /edit N text /remove N /history /last /continue <요청> /load <경로> /plan /approval /resize N /stop /clear /stats /exit · Alt+Enter newline')
            return
        if text in ('/models', '/models refresh', '/models --refresh'):
            await self.show_models(refresh=text != '/models')
            return
        if text == '/project list':
            from ai_harness.cli.app import ROOT
            from ai_harness.config.loader import load_settings
            from ai_harness.workspace.resolver import discover_projects
            try:
                projects = discover_projects(load_settings().workspace_root, harness_root=ROOT)
                self._append('\n'.join(f'{p.name}: {p.root}' for p in projects) or 'No configured projects')
            except (OSError, ValueError) as exc:
                self._append(f'Project discovery failed: {exc}')
            return
        if text.startswith('/project '):
            from ai_harness.workspace.resolver import resolve_project
            try:
                project, target = resolve_project(Path(text[len('/project '):].strip()).expanduser())
                self.project, self.target = project.root, target
                self._append(f'Project: {project.name} · {project.root} · target: {target}')
            except (OSError, ValueError) as exc:
                self._append(f'Project selection failed: {exc}')
            return
        if text == '/project':
            from ai_harness.workspace.resolver import resolve_project
            try:
                project, _ = resolve_project(self.project)
                self._append(f'Project: {project.name} · {project.root} · target: {self.target}')
            except (OSError, ValueError) as exc:
                self._append(f'Project not selected: {exc} · cwd: {self.project}')
            return
        if text == '/target' or text.startswith('/target '):
            from ai_harness.workspace.resolver import resolve_project
            try:
                project, _ = resolve_project(self.project)
                selected = text[len('/target'):].strip()
                if selected:
                    if selected != 'auto' and selected not in project.targets:
                        raise ValueError('Unknown target')
                    self.target = selected
                self._append(f'Target: {self.target} · available: auto, ' + ', '.join(project.targets))
            except (OSError, ValueError) as exc:
                self._append(f'Target selection failed: {exc}')
            return
        if text == '/model' or text.startswith('/model '):
            parts = text.split()
            if len(parts) == 1:
                self._append(f'Model: {self.model or "auto"} · effort: {self.effort or "auto"}')
            elif parts == ['/model', 'auto']:
                self.model, self.effort = None, None
                self._append('Model routing: auto')
            elif len(parts) == 3 and self.service and parts[1] in self.service.models and parts[2] in self.service.models[parts[1]]:
                self.model, self.effort = parts[1], parts[2]
                self._append(f'Model: {self.model} · effort: {self.effort}')
            else:
                self._append('Model/effort unavailable or not server-confirmed; use /models refresh')
            return
        if text.startswith('/edit '):
            try:
                parts = text.split(maxsplit=2)
                index = int(parts[1]) - 1
                if index < 0 or len(parts) < 3:
                    raise ValueError('Invalid edit')
                self.queue.edit(index, parts[2])
                self._append('Queue request updated')
            except (ValueError, IndexError):
                self._append('Usage: /edit N new request')
            return
        if text in ('/history', '/last'):
            rows = self.history if text == '/history' else self.history[-1:]
            self._append('\n'.join(f"{row['status']}: {row['prompt']}" for row in rows) or 'No session history')
            return
        if text.startswith('/load '):
            from ai_harness.config.loader import load_settings
            from ai_harness.context.manager import load_request_file
            from ai_harness.workspace.resolver import resolve_project
            try:
                project, _ = resolve_project(self.project)
                content = load_request_file(project, text[len('/load '):].strip(), exclude=load_settings().context_exclude)
                self.entry.buffer.text = content
                self.entry.buffer.cursor_position = len(content)
                self._append('File loaded into input for review')
            except (OSError, ValueError) as exc:
                self._append(f'Load failed: {exc}')
            return
        if text.startswith('/continue '):
            if not self.history:
                self._append('No previous result')
            else:
                previous = self.history[-1]
                followup = text[len('/continue '):].strip()
                if not followup:
                    self._append('Provide a new request after /continue')
                else:
                    await self.submit(f"Previous result ({previous['status']}): {previous.get('output', '')[:4000]}\nNew request: {followup}")
            return
        if text.startswith('/plan '):
            prompt = text[len('/plan '):].strip()
            if not self.service:
                self._append('Service unavailable')
            elif self.busy or self.prepared:
                self._append('Another request is active')
            elif prompt:
                await self._prepare(Request(self.project, prompt, self.target, self.model, self.effort))
            else:
                self._append('Provide a request after /plan')
            return
        if text == '/plan':
            self._append(self.prepared.plan().model_dump_json(indent=2) if self.prepared else 'No plan awaiting approval')
            return
        if text == '/approval':
            self._append(str(self.approval) if self.approval else 'No permission approval pending')
            return
        if text.startswith('/resize '):
            try:
                value = text.split()[1]
                if value == 'reset':
                    self.input_height = None
                    self._append('Input height: auto')
                    return
                height = int(value)
                if not 1 <= height <= 20:
                    raise ValueError('Invalid height')
                self.input_height = height
                self._append(f'Input height: {height}')
            except (ValueError, IndexError):
                self._append('Usage: /resize 1–20 or /resize reset')
            return
        if text == '/stats' or text.startswith('/stats '):
            from ai_harness.config.loader import load_settings
            from ai_harness.tracking.run_tracker import RunTracker
            tracker = RunTracker(load_settings().storage_path)
            group = text[len('/stats'):].strip()
            try:
                self._append(str(tracker.summary(group) if group else {'tasks': tracker.statistics(), 'planning': tracker.planning_statistics()}))
            except ValueError as exc:
                self._append(f'Stats error: {exc}; use model, project_id, or run_id')
            return
        if text == '/queue start':
            if self.busy or self.prepared or self.approval:
                self._append('Cannot start queued request while another request is active')
            elif not self.service:
                self._append('Service unavailable')
            else:
                request = self.queue.pop()
                if request:
                    await self._prepare(request)
                else:
                    self._append('Queue empty')
            return
        if text == '/queue':
            self._append('\n'.join(f'{i+1}: {r.prompt} · {r.project} · {r.target} · {r.model or "auto"}/{r.effort or "auto"}' for i, r in enumerate(self.queue.items())) or 'Queue empty')
            return
        if text.startswith('/remove '):
            try:
                index = int(text.split()[1]) - 1
                if index < 0:
                    raise ValueError('Invalid queue index')
                self.queue.remove(index)
                self._append('Queue request removed')
            except (ValueError, IndexError):
                self._append('Invalid queue index')
            return
        if text == '/stop':
            if self.service and self.busy:
                await self.service.cancel()
                self._append('Cancellation requested')
            else:
                self._append('No active task')
            return
        if text.startswith('/'):
            self._append('Unknown command')
            return
        if not self.service:
            self._append(f'❯ {text}\n요청 접수 · Service unavailable: {self.initialization_error or self.status}. Use /models refresh to retry.')
            return
        request = Request(self.project, text, self.target, self.model, self.effort)
        if self.busy or self.prepared:
            try:
                self.queue.add(request)
                self._append('Request queued')
            except ValueError as exc:
                self._append(f'Queue error: {exc}')
            return
        await self._prepare(request)

    async def _prepare(self, request: Request) -> None:
        assert self.service is not None
        self.busy = True
        self._append(f'❯ {request.prompt}\n요청 접수 · 모델 사용 가능 여부 확인')
        try:
            prepared = await self.service.prepare(request)
            plan = prepared.plan()
            if plan.status == 'clarification_required':
                self._append('\n'.join(plan.clarification_questions))
            else:
                self.prepared = prepared
                self.menu_index = 0
                self.menu_selected = False
                self._render_plan(plan)
        except Exception as exc:
            self._append(f'Error: {exc}')
        finally:
            self.busy = False
            self.application.invalidate()

    async def show_models(self, *, refresh: bool = False) -> None:
        if self.mock:
            self._append('[MOCK] mock-model: medium · no server or inference')
            return
        from ai_harness.cli.app import MODEL_CACHE, ROOT
        from ai_harness.config.loader import load_settings
        from ai_harness.routing.catalog import describe, read_cache, refresh_catalog
        from ai_harness.routing.registry import load_registry
        try:
            registry = load_registry(ROOT / 'config' / 'models.json')
            if refresh:
                self._append('App Server 모델 목록 확인 중…')
                settings = load_settings()
                catalog = await refresh_catalog((settings.codex_executable, 'app-server'), MODEL_CACHE)
                self._append('실시간 모델 확인 완료')
                # Refresh the worker-backed service only if it is not executing.
                if not self.busy and self.prepared is None:
                    await self.initialize_service()
            else:
                cached = read_cache(MODEL_CACHE)
                catalog = cached[1] if cached else None
                self._append(f'캐시 확인 시각: {cached[0]} (실행 시 재확인)' if cached else '서버 확인 전 · /models refresh')
            self._append('\n'.join(describe(registry, catalog)))
        except Exception as exc:
            self._append(f'모델 조회 실패: {type(exc).__name__}: {exc}')

    async def initialize_service(self) -> None:
        from ai_harness.cli.app import setup
        if self.mock:
            from ai_harness.application.mock import MockBackbone, MockWorker
            from ai_harness.config.resources import resource_root
            from ai_harness.planner.planner import Planner
            self.worker = MockWorker()
            self.service = ApplicationService(Planner(MockBackbone(), resource_root() / 'prompts' / 'planner.md'), self.worker, {'mock-model': {'medium'}}, self.on_event)
            self.status = 'MOCK · ready'
            self._append('[MOCK] 시뮬레이션: 실제 모델 호출이나 프로젝트 변경이 없습니다.')
            return
        try:
            service, worker = await setup(self.on_event)
            if self.worker:
                await self.worker.close()
            self.service, self.worker = service, worker
            self.initialization_error = None
            self.status = 'ready' if service.models else 'no available models'
            if not service.models:
                self._append('활성화되고 서버에서 확인된 모델이 없습니다. /models refresh 후 설정을 확인하세요.')
        except Exception as exc:
            self.initialization_error = f'{type(exc).__name__}: {exc}'
            self.status = 'unavailable'
            self._append(f'App Server 연결 실패: {self.initialization_error}. 로컬 명령은 사용할 수 있습니다.')
        self.application.invalidate()

    async def choose(self) -> None:
        if self.service is None:
            return
        if not self.menu_selected:
            self._append('방향키 또는 마우스로 선택한 후 Enter를 누르세요.')
            return
        choice = self._choices()[self.menu_index]
        if self.approval is not None:
            approval = self.approval
            try:
                await self.service.respond_approval(approval['request_id'], choice)
                self.approval = None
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
            await self.service.reject(prepared)
            self._append('Plan cancelled')
            return
        self.busy = True
        status = 'failed'
        result_output = ''
        try:
            await self.service.approve(prepared)
            result = await self.service.execute(prepared)
            status = result.status
            result_output = '\n'.join(task.output for task in result.tasks if task.output)[:4000]
        except Exception as exc:
            self._append(f'Error: {exc}')
        finally:
            self.busy = False
            self.application.invalidate()
        self.history.append({'prompt': prepared.request.prompt, 'status': status, 'output': result_output})
        if status != 'completed':
            if self.queue.items():
                self._append('Queue paused after failed or cancelled run')
            return
        request = self.queue.pop()
        if request:
            await self._prepare(request)

    async def run(self) -> None:
        async def start() -> None:
            await self.initialize_service()
        def schedule() -> None:
            self.application.create_background_task(start())
        self.application.pre_run_callables.append(schedule)
        try:
            await self.application.run_async()
        finally:
            if self.worker:
                await self.worker.close()


def run_tui(*, mock: bool = False) -> None:
    asyncio.run(HarnessTUI(mock=mock).run())
