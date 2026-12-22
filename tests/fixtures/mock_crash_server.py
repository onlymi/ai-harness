import json
import sys


def send(msg):
    print(json.dumps(msg), flush=True)


for line in sys.stdin:
    msg = json.loads(line)
    method, ident = msg.get('method'), msg.get('id')
    if method == 'initialize':
        send({'id': ident, 'result': {}})
    elif method == 'thread/start':
        send({'id': ident, 'result': {'thread': {'id': 't'}, 'model': 'mock'}})
    elif method == 'turn/start':
        send({'id': ident, 'result': {'turn': {'id': 'u'}}})
        send({'method': 'thread/tokenUsage/updated', 'params': {'threadId': 't', 'turnId': 'u', 'tokenUsage': {'total': {'inputTokens': 8}}}})
        sys.exit(2)
