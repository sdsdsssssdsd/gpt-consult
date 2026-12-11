# -*- coding: utf-8 -*-
"""SMTP 外送：本地假邮件服务器验证 1) 真发出去 2) 授权码从工作区外读。

不联外网、不用真实授权码。假服务器只实现 EHLO / AUTH / MAIL / RCPT / DATA / QUIT，
足够让 smtplib 走完整个会话；body 会被留下来供断言。
"""
import os, sys, json, threading, socketserver, email

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, 'impl'))
import common as C
import alert as A

BODY = []
AUTH = []


class SMTPHandler(socketserver.StreamRequestHandler):
    def handle(self):
        self.wfile.write(b'220 fake.local ESMTP\r\n')
        data = False
        while True:
            line = self.rfile.readline()
            if not line:
                break
            if data:
                if line.strip() == b'.':
                    data = False
                    self.wfile.write(b'250 OK queued\r\n')
                else:
                    BODY.append(line.decode('utf-8', 'replace'))
                continue
            cmd = line.decode('utf-8', 'replace').strip()
            u = cmd.upper()
            if u.startswith('EHLO') or u.startswith('HELO'):
                self.wfile.write(b'250-fake.local\r\n250-AUTH PLAIN LOGIN\r\n250 OK\r\n')
            elif u.startswith('AUTH'):
                AUTH.append(cmd.split(' ', 2)[:2])
                self.wfile.write(b'235 Authentication successful\r\n')
            elif u.startswith('MAIL FROM') or u.startswith('RCPT TO'):
                self.wfile.write(b'250 OK\r\n')
            elif u.startswith('DATA'):
                self.wfile.write(b'354 End data with <CR><LF>.<CR><LF>\r\n')
                data = True
            elif u.startswith('QUIT'):
                self.wfile.write(b'221 Bye\r\n')
                break
            else:
                self.wfile.write(b'250 OK\r\n')


def main():
    srv = socketserver.TCPServer(('127.0.0.1', 0), SMTPHandler)
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    port = srv.server_address[1]
    cfg = {'alert': {'smtp': {'enabled': True, 'host': '127.0.0.1', 'port': port,
                              'tls': False, 'user': 'bot@example.com', 'auth': 'secret', 
                              'to': 'to@example.com'}}}
    r = A.send_mail(cfg, '[测试] 邮件通道', '正文：hello smtp')
    srv.shutdown()
    joined = ''.join(BODY)
    # MIMEText 对非 ASCII 正文默认 base64，必须解码后再比，不能在原始报文里搜中文
    payload = ''
    try:
        msg = email.message_from_string(joined)
        payload = msg.get_payload(decode=True).decode(msg.get_content_charset() or 'utf-8', 'replace')
    except Exception:
        payload = joined
    ok1 = r == 'smtp:ok' and 'hello smtp' in payload and bool(AUTH)
    # 授权码只写文件、不进 config：credentials_path 指向的文件不存在时必须报错而不是静默跳过
    cfg2 = {'alert': {'smtp': {'enabled': True, 'host': '127.0.0.1', 'port': port,
                               'tls': False, 'user': 'u', 'to': 't',
                               'credentials_path': 'C:/nonexistent/smtp.json'}}}
    r2 = A.send_mail(cfg2, 'x', 'y')
    ok2 = str(r2).startswith('smtp_error:credentials')
    # 新消息摘要：notify_new 关闭时不许发；打开时正文要带消息文本
    srv2 = socketserver.TCPServer(('127.0.0.1', 0), SMTPHandler)
    threading.Thread(target=srv2.serve_forever, daemon=True).start()
    BODY.clear(); AUTH.clear()
    cfg3 = {'alert': {'smtp': {'enabled': True, 'host': '127.0.0.1', 'port': srv2.server_address[1],
                               'tls': False, 'user': 'u@x', 'auth': 'p', 'to': 't@x'},
                      'notify_new': True}}
    r3 = A.notify_new(cfg3, 'Share售后10群', [{'iso': '2026-12-04T16:45:45+08:00', 'uin': 1159217956,
                                                'text': '账号已经补充到位'}], 3)
    srv2.shutdown()
    joined2 = ''.join(BODY)
    msg2 = email.message_from_string(joined2)
    payload2 = msg2.get_payload(decode=True).decode(msg2.get_content_charset() or 'utf-8', 'replace')
    cfg3['alert']['notify_new'] = False
    r4 = A.notify_new(cfg3, 'x', [{'iso': 'x', 'uin': 1, 'text': 'y'}], 1)
    ok3 = r3 == 'smtp:ok' and '账号已经补充到位' in payload2 and '新增：3 条' in payload2 and r4 is None
    ok = ok1 and ok2 and ok3
    print(('PASS' if ok else 'FAIL') + ' ' + json.dumps(
        {'result': r, 'auth_seen': bool(AUTH), 'body_has_text': 'hello smtp' in payload,
         'cred_err': str(r2)[:60], 'notify_ok': ok3}, ensure_ascii=False))
    return 0 if ok else 1


if __name__ == '__main__':
    raise SystemExit(main())
