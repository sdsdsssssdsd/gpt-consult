# -*- coding: utf-8 -*-
"""MCP 协议端到端：真起进程、真发 JSON-RPC、真解析返回。

不依赖 DSH：如果这里通过，说明服务器本身可用；DSH 侧只是把它挂上去。
"""
import json, os, subprocess, sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def main():
    p = subprocess.Popen([sys.executable, os.path.join(ROOT, 'mcp_server.py')],
                         cwd=ROOT, stdin=subprocess.PIPE, stdout=subprocess.PIPE,
                         stderr=subprocess.PIPE, text=True, encoding='utf-8',
                         env=dict(os.environ, PYTHONIOENCODING='utf-8'))

    def send(obj):
        p.stdin.write(json.dumps(obj, ensure_ascii=False) + '\n')
        p.stdin.flush()

    send({'jsonrpc': '2.0', 'id': 1, 'method': 'initialize',
          'params': {'protocolVersion': '2024-11-05', 'capabilities': {},
                     'clientInfo': {'name': 'test', 'version': '0'}}})
    send({'jsonrpc': '2.0', 'method': 'notifications/initialized'})
    send({'jsonrpc': '2.0', 'id': 2, 'method': 'tools/list'})
    send({'jsonrpc': '2.0', 'id': 3, 'method': 'tools/call',
          'params': {'name': 'qq_status', 'arguments': {}}})
    send({'jsonrpc': '2.0', 'id': 4, 'method': 'tools/call',
          'params': {'name': 'qq_messages', 'arguments': {'limit': 1}}})
    out = [json.loads(p.stdout.readline()) for _ in range(4)]
    p.kill()
    names = [t['name'] for t in out[1]['result']['tools']]
    st = json.loads(out[2]['result']['content'][0]['text'])
    ms = json.loads(out[3]['result']['content'][0]['text'])
    ok = (out[0]['result']['serverInfo']['name'] == 'qq-nt'
          and len(names) >= 8 and 'qq_messages' in names and 'qq_sync' in names
          and st.get('ok') is True and st.get('messages', 0) >= 1
          and ms.get('count') == 1 and ms['messages'][0].get('text'))
    print(('PASS' if ok else 'FAIL') + ' ' + json.dumps(
        {'tools': len(names), 'messages': st.get('messages'), 'sample_iso': ms['messages'][0]['iso']},
        ensure_ascii=False))
    return 0 if ok else 1


if __name__ == '__main__':
    raise SystemExit(main())
