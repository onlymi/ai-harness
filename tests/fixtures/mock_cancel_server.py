import json
import sys
import time


def send(msg):
    print(json.dumps(msg), flush=True)


for line in sys.stdin:
    msg = json.loads(line)
    method, ident = msg.get('method'), msg.get('id')
    if method == 'initialize':
        send({'id': ident, 'result': {}})
    elif method == 'thread/start':
        time.sleep(.15)
        send({'id': ident, 'result': {'thread': {'id': 't'}, 'model': 'mock'}})
    elif method == 'turn/start':
        send({'id': ident, 'result': {'turn': {'id': 'u'}}})
    elif method == 'turn/interrupt':
        send({'id': ident, 'result': {}})
        send({'method': 'turn/completed', 'params': {'threadId': 't', 'turn': {'id': 'u', 'status': 'interrupted'}}})
