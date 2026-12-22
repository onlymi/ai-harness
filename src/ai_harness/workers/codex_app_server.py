"""Codex app-server client for the 0.179.0 stdio protocol."""
from __future__ import annotations
import asyncio
import contextlib
from pathlib import Path
from typing import Any, Sequence
from ai_harness.workers.base import EventCallback, WorkerResult
from ai_harness.workers.jsonrpc import JsonRpc, JsonRpcError

APPROVALS = {'item/commandExecution/requestApproval', 'item/fileChange/requestApproval', 'item/permissions/requestApproval'}


class CodexAppServer:
    def __init__(self, command: Sequence[str] = ('codex', 'app-server')) -> None:
        self.command = tuple(command)
        self.process: asyncio.subprocess.Process | None = None
        self.rpc: JsonRpc | None = None
        self.reader_task: asyncio.Task[None] | None = None
        self.messages: asyncio.Queue[dict[str, Any]] = asyncio.Queue()
        self.pending: dict[str | int, tuple[str, dict[str, Any]]] = {}
        self.thread_id: str | None = None
        self.turn_id: str | None = None
        self._active = False
        self._cancel_requested = False

    async def _handle(self, message: dict[str, Any]) -> None:
        await self.messages.put(message)

    async def start(self) -> None:
        if self.process is not None:
            raise RuntimeError('App server already started')
        self.process = await asyncio.create_subprocess_exec(*self.command, stdin=asyncio.subprocess.PIPE, stdout=asyncio.subprocess.PIPE, stderr=asyncio.subprocess.DEVNULL)
        assert self.process.stdin is not None and self.process.stdout is not None
        self.rpc = JsonRpc(self.process.stdout, self.process.stdin, self._handle)
        self.reader_task = asyncio.create_task(self.rpc.read_loop())
        try:
            await self.rpc.request('initialize', {'clientInfo': {'name': 'ai-harness', 'version': '0.1.0'}})
            await self.rpc.send({'method': 'initialized'})
        except BaseException:
            await self.close()
            raise

    async def model_catalog(self) -> list[dict[str, Any]]:
        rpc = self._rpc()
        models: list[dict[str, Any]] = []
        cursor: str | None = None
        seen: set[str] = set()
        while True:
            result = await rpc.request('model/list', {'cursor': cursor, 'includeHidden': False})
            for item in result['data']:
                if not item.get('hidden', False):
                    model = item['model']
                    models.append({'id': item.get('id', model), 'model': model, 'displayName': item.get('displayName', model), 'efforts': [entry['reasoningEffort'] for entry in item['supportedReasoningEfforts']]})
            cursor = result.get('nextCursor')
            if not cursor:
                return models
            if cursor in seen:
                raise JsonRpcError('Repeated model list cursor')
            seen.add(cursor)

    async def models(self) -> dict[str, set[str]]:
        return {row['model']: set(row['efforts']) for row in await self.model_catalog()}

    def _rpc(self) -> JsonRpc:
        if self.rpc is None:
            raise RuntimeError('App server is not started')
        return self.rpc

    async def _next(self) -> dict[str, Any]:
        assert self.reader_task is not None
        get = asyncio.create_task(self.messages.get())
        done, _ = await asyncio.wait((get, self.reader_task), return_when=asyncio.FIRST_COMPLETED)
        if get in done:
            return get.result()
        get.cancel()
        with contextlib.suppress(asyncio.CancelledError):
            await get
        await self.reader_task
        raise JsonRpcError('App server connection closed before turn completion')

    async def run(self, prompt: str, cwd: Path, model: str, effort: str, emit: EventCallback) -> WorkerResult:
        rpc = self._rpc()
        if self._active:
            raise RuntimeError('Only one task may run at a time')
        self._active = True
        self._cancel_requested = False
        try:
            opened = await rpc.request('thread/start', {'cwd': str(cwd.resolve(strict=True)), 'model': model, 'approvalPolicy': 'on-request', 'approvalsReviewer': 'user'})
        except BaseException:
            self._active = False
            raise
        self.thread_id = opened['thread']['id']
        effective_model = opened.get('model')
        # thread defaults do not prove the override applied to the turn.
        effective_effort = None
        output: list[str] = []
        usage: dict[str, Any] | None = None
        try:
            started = await rpc.request('turn/start', {'threadId': self.thread_id, 'input': [{'type': 'text', 'text': prompt}], 'model': model, 'effort': effort})
            self.turn_id = started['turn']['id']
            if self._cancel_requested:
                await self.cancel()
            while True:
                message = await self._next()
                method = message.get('method')
                params = message.get('params') or {}
                request_id = message.get('id')
                if request_id is not None:
                    if method in APPROVALS and params.get('threadId') == self.thread_id and params.get('turnId') == self.turn_id:
                        self.pending[request_id] = (method, params)
                        await emit('ApprovalRequested', {'request_id': request_id, 'method': method, 'params': params})
                    else:
                        await rpc.send({'id': request_id, 'error': {'code': -32601, 'message': 'Unsupported request'}})
                    continue
                if params.get('threadId') != self.thread_id:
                    continue
                if method == 'turn/completed' and params['turn']['id'] == self.turn_id:
                    turn = params['turn']
                    status = {'completed': 'completed', 'interrupted': 'cancelled'}.get(turn['status'], 'failed')
                    return WorkerResult(status, ''.join(output), str(turn.get('error')) if turn.get('error') else None, usage, effective_model, effective_effort)
                if method == 'serverRequest/resolved':
                    resolved_id = params.get('requestId')
                    if isinstance(resolved_id, (str, int)):
                        self.pending.pop(resolved_id, None)
                    continue
                if params.get('turnId') != self.turn_id:
                    continue
                if method == 'item/agentMessage/delta':
                    output.append(params['delta'])
                    await emit('TaskOutput', {'method': method, 'delta': params['delta']})
                elif method in ('item/started', 'item/completed'):
                    item = params.get('item', {})
                    if item.get('type') in ('agentMessage', 'commandExecution', 'fileChange'):
                        await emit('TaskOutput', {'method': method, 'item': item})
                elif method == 'thread/tokenUsage/updated':
                    usage = params['tokenUsage']['total']
                    await emit('TokenUsageUpdated', {'usage': usage})
        finally:
            self.pending.clear()
            self.thread_id = None
            self.turn_id = None
            self._active = False
            self._cancel_requested = False

    async def respond(self, request_id: str | int, decision: str) -> None:
        if request_id not in self.pending:
            raise ValueError('Unknown approval request')
        method, params = self.pending[request_id]
        if method == 'item/permissions/requestApproval':
            if decision not in ('accept', 'decline'):
                raise ValueError('Unsupported permissions decision')
            result = {'permissions': params['permissions'] if decision == 'accept' else {}, 'scope': 'turn'}
        else:
            allowed = {'accept', 'decline', 'cancel', 'acceptForSession'}
            if params.get('kind') == 'humanCommand':
                allowed.discard('acceptForSession')
            if decision not in allowed:
                raise ValueError('Unsupported approval decision')
            result = {'decision': decision}
        await self._rpc().send({'id': request_id, 'result': result})
        del self.pending[request_id]

    async def cancel(self) -> None:
        if self._active:
            self._cancel_requested = True
        if self.thread_id and self.turn_id:
            await self._rpc().request('turn/interrupt', {'threadId': self.thread_id, 'turnId': self.turn_id})

    async def close(self) -> None:
        if self.process is None:
            return
        if self.process.stdin:
            self.process.stdin.close()
        if self.process.returncode is None:
            with contextlib.suppress(ProcessLookupError):
                self.process.terminate()
        try:
            await asyncio.wait_for(self.process.wait(), 3)
        except asyncio.TimeoutError:
            self.process.kill()
            await self.process.wait()
        if self.reader_task:
            with contextlib.suppress(asyncio.CancelledError, Exception):
                await self.reader_task
        self.process = None
        self.rpc = None
        self.reader_task = None
