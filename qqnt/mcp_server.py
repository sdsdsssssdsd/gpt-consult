# -*- coding: utf-8 -*-
"""QQ NT 群消息 MCP 服务器（stdio，newline-delimited JSON-RPC）。

DSH 侧注册示例（config 或 mcp_connector_configure）：
  command: C:/python/python3-12.3/python.exe
  args:    ["E:/qq邮箱dsh-mcp/gpt consult qq/mcp_server.py"]
  cwd:     E:/qq邮箱dsh-mcp/gpt consult qq

工具：qq_status / qq_groups / qq_messages / qq_announcement / qq_export /
      qq_sync / qq_sync_status / qq_alert_test
"""
from __future__ import annotations
import json, os, sys

ROOT = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(ROOT, 'impl'))
import api  # noqa: E402

PROTO = '2024-11-05'
SERVER = {'name': 'qq-nt', 'version': '2.15.0'}

TOOLS = [
    {
        'name': 'qq_status',
        'description': 'QQ 同步体系体检：台账消息数、最近一次同步、明文库是否存在、锁是否被占用。只读，毫秒级。',
        'inputSchema': {'type': 'object', 'properties': {}},
    },
    {
        'name': 'qq_groups',
        'description': '列出已解密群目录（群号 + 群名，110 个）。只读。',
        'inputSchema': {'type': 'object', 'properties': {}},
    },
    {
        'name': 'qq_messages',
        'description': '读群消息（默认目标群 491059981）。参数 conv 群号、limit 条数、since ISO 时间下界、q 全文包含、kind=text|card|attachment|system|empty、include_deleted。只读，按时间倒序。',
        'inputSchema': {'type': 'object', 'properties': {
            'conv': {'type': 'integer', 'description': '群号，省略用配置里的目标群'},
            'limit': {'type': 'integer', 'description': '1-500，默认 20'},
            'since': {'type': 'string', 'description': 'ISO 时间下界，如 2026-12-01T00:00:00+08:00'},
            'q': {'type': 'string', 'description': '正文包含的关键词'},
            'kind': {'type': 'string', 'enum': ['text', 'card', 'attachment', 'system', 'empty']},
            'include_deleted': {'type': 'boolean', 'description': '包含已撤回/删除的行'}}},
    },
    {
        'name': 'qq_announcement',
        'description': '读目标群最新公告（559 字符，含入口与售后信息）。只读。',
        'inputSchema': {'type': 'object', 'properties': {
            'conv': {'type': 'integer', 'description': '群号，省略用目标群'}}},
    },
    {
        'name': 'qq_export',
        'description': '把台账导出为 CSV/Markdown/JSON（exports/<群号>/），返回文件路径与行数。',
        'inputSchema': {'type': 'object', 'properties': {
            'conv': {'type': 'integer', 'description': '群号，省略用目标群'}}},
    },
    {
        'name': 'qq_sync',
        'description': '触发一次同步（快照→取密钥→解密→WAL 回放→提取→告警）。不阻塞：立刻返回 pid 与日志路径，随后用 qq_sync_status 轮询。force=true 强制全量重解。',
        'inputSchema': {'type': 'object', 'properties': {
            'force': {'type': 'boolean', 'description': '强制全量，默认按签名自动判定'}}},
    },
    {
        'name': 'qq_sync_status',
        'description': '查同步是否在跑、上一次 MCP 触发的 pid/日志，以及台账里最近一次运行结果。',
        'inputSchema': {'type': 'object', 'properties': {}},
    },
    {
        'name': 'qq_alert_test',
        'description': '发一封告警测试邮件（SMTP 通道自测），返回 smtp:ok 与收件地址；不修改任何数据。',
        'inputSchema': {'type': 'object', 'properties': {}},
    },
]

DISPATCH = {
    'qq_status': lambda a: api.status(),
    'qq_groups': lambda a: {'groups': api.groups(), 'count': len(api.groups())},
    'qq_messages': lambda a: api.messages(
        conv=a.get('conv'), limit=a.get('limit', 20), since=a.get('since'),
        q=a.get('q'), kind=a.get('kind'), include_deleted=bool(a.get('include_deleted'))),
    'qq_announcement': lambda a: {'announcement': api.announcement(conv=a.get('conv'))},
    'qq_export': lambda a: api.export_now(conv=a.get('conv')),
    'qq_sync': lambda a: api.start_sync(force=bool(a.get('force'))),
    'qq_sync_status': lambda a: api.sync_status(),
    'qq_alert_test': lambda a: api.test_alert(),
}


def reply(obj):
    sys.stdout.write(json.dumps(obj, ensure_ascii=False) + '\n')
    sys.stdout.flush()


def handle(req):
    mid = req.get('id')
    method = req.get('method')
    params = req.get('params') or {}
    if method == 'initialize':
        return {'jsonrpc': '2.0', 'id': mid, 'result': {
            'protocolVersion': params.get('protocolVersion') or PROTO,
            'capabilities': {'tools': {'listChanged': False}},
            'serverInfo': SERVER,
            'instructions': 'QQ NT 群消息只读接口；qq_sync 异步触发，用 qq_sync_status 轮询。'}}
    if method == 'ping':
        return {'jsonrpc': '2.0', 'id': mid, 'result': {}}
    if method == 'tools/list':
        return {'jsonrpc': '2.0', 'id': mid, 'result': {'tools': TOOLS}}
    if method == 'tools/call':
        name = params.get('name')
        args = params.get('arguments') or {}
        fn = DISPATCH.get(name)
        if not fn:
            return {'jsonrpc': '2.0', 'id': mid,
                    'error': {'code': -32602, 'message': 'unknown tool: %s' % name}}
        try:
            res = fn(args)
            return {'jsonrpc': '2.0', 'id': mid,
                    'result': {'content': [{'type': 'text',
                                            'text': json.dumps(res, ensure_ascii=False, indent=1)}],
                               'isError': False}}
        except Exception as e:
            return {'jsonrpc': '2.0', 'id': mid,
                    'result': {'content': [{'type': 'text',
                                            'text': 'ERROR %s: %s' % (type(e).__name__, e)}],
                               'isError': True}}
    if mid is None:
        return None
    return {'jsonrpc': '2.0', 'id': mid,
            'error': {'code': -32601, 'message': 'method not found: %s' % method}}


def main():
    # 不依赖宿主代码页：MCP 协议固定 UTF-8，Windows 下默认 cp936 会把中文写坏
    try:
        sys.stdout.reconfigure(encoding='utf-8', newline='\n')
    except Exception:
        pass
    for line in sys.stdin.buffer:
        line = line.strip()
        if not line:
            continue
        try:
            req = json.loads(line.decode('utf-8'))
        except Exception:
            continue
        out = handle(req)
        if out is not None:
            reply(out)


if __name__ == '__main__':
    main()
