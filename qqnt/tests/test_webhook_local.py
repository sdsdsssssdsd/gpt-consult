# -*- coding: utf-8 -*-
"""告警外送：本地回环 HTTP 收 POST，验证 webhook 真的被调用、body 真的有内容。

不测这一条的话，"配了 webhook"只能算配置项存在：URL 拼错、body 字段名不对、
异常被吞掉，都看不出来。这里用一个 127.0.0.1 的临时服务收包，不联外网。
"""
import os, sys, json, threading, http.server, socketserver

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, 'impl'))
import common as C
import alert as A

RECV = []


class H(http.server.BaseHTTPRequestHandler):
    def do_POST(self):
        n = int(self.headers.get('Content-Length') or 0)
        body = self.rfile.read(n).decode('utf-8', 'replace')
        RECV.append({'path': self.path, 'ctype': self.headers.get('Content-Type'), 'body': body})
        self.send_response(200); self.end_headers(); self.wfile.write(b'ok')

    def log_message(self, *a):
        pass


def serve():
    srv = socketserver.TCPServer(('127.0.0.1', 0), H)
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    return srv, srv.server_address[1]


def main():
    srv, port = serve()
    cfg = json.loads(json.dumps(C.load_cfg()))
    cfg.setdefault('alert', {})['smtp'] = {'enabled': False}  # 夹具不外发真实邮件
    cfg.setdefault('alert', {})
    cfg['alert']['webhook'] = 'http://127.0.0.1:%d/hook' % port
    cfg['alert']['dir'] = '_local/impl_work/alerts_unit'
    r = A.raise_alerts(cfg, issues=[('unit_probe', '本地回环测试')], source='unit')
    srv.shutdown()
    got = RECV[0] if RECV else None
    # body 是 JSON，中文被 json.dumps 转成了 \uXXXX，必须解析后比，不能直接搜原文
    try:
        text = json.loads(got['body']).get('text', '') if got else ''
    except ValueError:
        text = ''
    body_ok = 'unit_probe' in text and '本地回环测试' in text
    # 端口关掉之后再发一次：必须落盘且在 webhook 字段里标明 error，而不是整个函数炸掉
    # 用 1 号端口制造"连接被拒"（约 2 秒返回），比等 8 秒超时快
    cfg['alert']['webhook'] = 'http://127.0.0.1:1/hook'
    r2 = A.raise_alerts(cfg, issues=[('unit_probe2', '端口已关')], source='unit')
    err_ok = str(r2.get('webhook', '')).startswith('error:') and os.path.exists(r2.get('path') or '')
    ok = (r.get('raised') == 1 and r.get('webhook') == 200 and body_ok and err_ok)
    print(('PASS' if ok else 'FAIL') + ' ' + json.dumps(
        {'raised': r.get('raised'), 'status': r.get('webhook'), 'body_ok': body_ok,
         'ctype': (got or {}).get('ctype'), 'err_ok': err_ok, 'text': text[:40],
         'err': str(r2.get('webhook'))[:60]}, ensure_ascii=False))
    return 0 if ok else 1


if __name__ == '__main__':
    raise SystemExit(main())
