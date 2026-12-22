"""Asynchronous line-delimited JSON-RPC with response ID correlation."""
from __future__ import annotations
import asyncio
import json
from typing import Any, Awaitable, Callable, Protocol

MessageHandler = Callable[[dict[str, Any]], Awaitable[None]]


class Writer(Protocol):
    def write(self, data: bytes) -> None: ...
    async def drain(self) -> None: ...


class JsonRpcError(RuntimeError):
    pass


class JsonRpc:
    def __init__(self, reader: asyncio.StreamReader, writer: Writer, handler: MessageHandler) -> None:
        self.reader = reader
        self.writer = writer
        self.handler = handler
        self.pending: dict[int, asyncio.Future[Any]] = {}
        self.next_id = 0
        self.lock = asyncio.Lock()

    async def send(self, message: dict[str, Any]) -> None:
        async with self.lock:
            self.writer.write((json.dumps(message, ensure_ascii=False) + '\n').encode())
            await self.writer.drain()

    async def request(self, method: str, params: dict[str, Any]) -> Any:
        self.next_id += 1
        request_id = self.next_id
        future = asyncio.get_running_loop().create_future()
        self.pending[request_id] = future
        try:
            await self.send({'id': request_id, 'method': method, 'params': params})
            return await future
        finally:
            self.pending.pop(request_id, None)

    async def read_loop(self) -> None:
        try:
            while line := await self.reader.readline():
                message = json.loads(line)
                if not isinstance(message, dict):
                    raise JsonRpcError('Invalid message')
                if 'method' in message:
                    await self.handler(message)
                elif isinstance(message.get('id'), int) and message['id'] in self.pending:
                    future = self.pending[message['id']]
                    if not future.done():
                        if 'error' in message:
                            future.set_exception(JsonRpcError(str(message['error'])))
                        else:
                            future.set_result(message.get('result'))
        finally:
            for future in self.pending.values():
                if not future.done():
                    future.set_exception(JsonRpcError('App server connection closed'))
