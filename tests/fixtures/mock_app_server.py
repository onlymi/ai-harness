"""Small stdio protocol peer; no inference or real Codex execution."""
import json
import sys


def send(message):
    print(json.dumps(message), flush=True)


for line in sys.stdin:
    msg = json.loads(line)
    method, request_id = msg.get('method'), msg.get('id')
    params = msg.get('params', {})
    if method == 'initialize':
        send({'id': request_id, 'result': {}})
    elif method == 'model/list':
        send({'id': request_id, 'result': {'data': [{'model': 'mock-model', 'hidden': False, 'supportedReasoningEfforts': [{'reasoningEffort': 'medium'}]}], 'nextCursor': None}})
    elif method == 'thread/start':
        send({'id': request_id, 'result': {'thread': {'id': 'thread-1'}, 'model': params['model']}})
    elif method == 'turn/start':
        assert params['model'] == 'mock-model' and params['effort'] == 'medium'
        send({'id': request_id, 'result': {'turn': {'id': 'turn-1'}}})
        send({'method': 'item/agentMessage/delta', 'params': {'threadId': 'thread-1', 'turnId': 'turn-1', 'delta': 'hello'}})
        send({'id': 'approval-1', 'method': 'item/commandExecution/requestApproval', 'params': {'threadId': 'thread-1', 'turnId': 'turn-1', 'command': 'echo ok'}})
    elif request_id == 'approval-1':
        assert msg['result']['decision'] == 'decline'
        send({'method': 'thread/tokenUsage/updated', 'params': {'threadId': 'thread-1', 'turnId': 'turn-1', 'tokenUsage': {'total': {'inputTokens': 5, 'outputTokens': 2}}}})
        send({'method': 'turn/completed', 'params': {'threadId': 'thread-1', 'turn': {'id': 'turn-1', 'status': 'completed'}}})
