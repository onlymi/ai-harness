import asyncio
import json
from ai_harness.workers.jsonrpc import JsonRpc


class Writer:
    def __init__(self):
        self.data = []
    def write(self, data):
        self.data.append(json.loads(data))
    async def drain(self):
        pass


def test_correlates_out_of_order_responses_and_server_requests():
    async def run():
        reader = asyncio.StreamReader()
        writer = Writer()
        events = []
        async def handler(message):
            events.append(message)
        rpc = JsonRpc(reader, writer, handler)
        read = asyncio.create_task(rpc.read_loop())
        first = asyncio.create_task(rpc.request('first', {}))
        second = asyncio.create_task(rpc.request('second', {}))
        await asyncio.sleep(0)
        reader.feed_data(b'{"id":2,"result":"second"}\n{"id":17,"method":"approval","params":{}}\n{"id":1,"result":"first"}\n')
        assert await first == 'first'
        assert await second == 'second'
        assert events[0]['id'] == 17
        reader.feed_eof()
        await read
    asyncio.run(run())
