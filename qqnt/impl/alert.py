# -*- coding: utf-8 -*-
"""告警出口：把「台账不对劲」变成一条可送达的消息，而不是等我去翻日志。

三条判据（任一命中就告警）：
  1. 明文库缺失或页账不一致
  2. WAL 积压超过阈值（说明回放没跟上）
  3. 最近 max_stale_hours 内没有任何一次运行（ok 或 skipped 都算活着），
     或最近一条失败记录晚于最近一次成功

送达方式：默认落盘（work/alerts/*.txt + alerts.jsonl），配置里填了 webhook 才 POST。
没有配置外部通道时不假装"已经通知"，只在 stdout 与文件里留痕。
"""
from __future__ import annotations
import json, os, sqlite3, sys, time, datetime, urllib.request, smtplib, ssl
from email.mime.text import MIMEText
from email.header import Header
import common as C


def send_mail(cfg, subject, text):
    """SMTP 外送。返回 'smtp:ok' / 'smtp_error:...' / None（未配置）。

    授权码只从配置读，绝不写日志、不进异常文本——异常里只保留服务端的应答片段。
    """
    s = ((cfg.get('alert') or {}).get('smtp') or {})
    # 授权码不放工作区：优先从工作区外的凭据文件读，config.json 只留路径
    if not s.get('auth') and s.get('credentials_path'):
        try:
            with open(s['credentials_path'], encoding='utf-8') as f:
                s = dict(s, **json.load(f))
        except Exception as e:
            return 'smtp_error:credentials:%s' % str(e)[:80]
    if not (s.get('enabled') and s.get('user') and s.get('auth')):
        return None
    to = s.get('to') or s['user']
    msg = MIMEText(text, 'plain', 'utf-8')
    msg['Subject'] = Header(subject, 'utf-8')
    msg['From'] = s['user']
    msg['To'] = to
    host = s.get('host', 'smtp.qq.com')
    port = int(s.get('port', 465))
    try:
        if s.get('tls', True):
            srv = smtplib.SMTP_SSL(host, port, timeout=20, context=ssl.create_default_context())
        else:
            srv = smtplib.SMTP(host, port, timeout=20)
        with srv:
            if s.get('starttls'):
                srv.starttls(context=ssl.create_default_context())
            srv.login(s['user'], s['auth'])
            srv.sendmail(s['user'], [to], msg.as_string())
        return 'smtp:ok'
    except Exception as e:
        return 'smtp_error:%s' % str(e)[:120]

def notify_new(cfg, group_name, rows, total_new):
    """新消息摘要邮件。只在 alert.notify_new 打开且确有新行时调用。

    rows: [{iso, uin, text}]，按时间倒序；正文截断到每条 120 字，避免一次发几十 KB。
    """
    if not ((cfg.get('alert') or {}).get('notify_new')):
        return None
    if not rows:
        return None
    lines = ['%s  %s  %s' % (r['iso'], r['uin'], (r.get('text') or '').replace('\n', ' ')[:120])
             for r in rows]
    body = '群：%s\n新增：%d 条（下表最多 10 条，完整内容用 qq_messages / export 取）\n\n%s' % (
        group_name or '', total_new, '\n'.join(lines))
    return send_mail(cfg, '[QQ群] %s · %d 条新消息' % (group_name or '群', total_new), body)


def evaluate(cfg):
    issues = []
    con = sqlite3.connect(C.p_ledger(cfg), timeout=15)
    con.row_factory = sqlite3.Row
    try:
        msgs = con.execute('select count(*) from messages').fetchone()[0]
        last_ok = con.execute("select max(finished_at) from sync_runs where status='ok'").fetchone()[0]
        # 活性用 ok + skipped：QQ 没开时 run_sync 写 skipped，那说明调度还在跑、流水线没死；
        # 只看 ok 会把「昨晚 QQ 没开」误报成 stale，阈值一收紧就变成天天告警。
        last_live = con.execute(
            "select max(finished_at) from sync_runs where status in ('ok','skipped')").fetchone()[0]
        # 自测留下的行不算生产失败：否则跑一次看门狗自测就会永久点亮 last_run_failed
        last_fail = con.execute("select max(at) from failures "
                                "where stage not in ('watchdog_selftest','unit')").fetchone()[0]
        if msgs == 0:
            issues.append(('ledger_empty', '台账 messages 为 0 行'))
        if last_fail and (not last_ok or last_fail > last_ok):
            issues.append(('last_run_failed', '最近失败 %s 晚于最近成功 %s' % (last_fail, last_ok)))
        rows = [dict(r) for r in con.execute(
            "select started_at, finished_at from sync_runs where status='ok' and finished_at is not null "
            "order by id desc limit 5")]
        if rows:
            durs = []
            for r in rows:
                try:
                    a = datetime.datetime.fromisoformat(r['started_at'])
                    b = datetime.datetime.fromisoformat(r['finished_at'])
                    durs.append((b - a).total_seconds())
                except ValueError:
                    pass
            if durs and durs[0] > cfg.get('alert', {}).get('max_run_seconds', 900):
                issues.append(('slow_run', '最近一次同步耗时 %.0f 秒' % durs[0]))
        if last_live:
            try:
                age = (datetime.datetime.now().astimezone()
                       - datetime.datetime.fromisoformat(last_live)).total_seconds() / 3600
                if age > cfg.get('alert', {}).get('max_stale_hours', 30):
                    issues.append(('stale', '最近一次运行已 %.1f 小时前' % age))
            except ValueError:
                pass
        else:
            issues.append(('never_ran', '没有任何运行记录'))
    finally:
        con.close()

    plain = os.path.join(C.p_work(cfg, 'plain'), cfg['live']['db'])
    if not os.path.exists(plain):
        issues.append(('plain_missing', '明文库不存在'))
    else:
        size = os.path.getsize(plain)
        head = open(plain, 'rb').read(100)
        pc = int.from_bytes(head[28:32], 'big') if head[:15] == b'SQLite format 3' else None
        if pc and size // 4096 != pc:
            issues.append(('page_mismatch', '文件 %d 页 / 库头 %d 页' % (size // 4096, pc)))
    live = os.path.join(cfg['live']['dir'], cfg['live']['db'] + '-wal')
    pending = (os.path.getsize(live) if os.path.exists(live) else 0)
    base = (C.load_state(cfg).get('baseline') or {})
    pending = max(0, pending - (base.get('wal_offset') or 0))
    if pending > cfg.get('alert', {}).get('max_pending_wal', 8 << 20):
        issues.append(('wal_backlog', 'WAL 积压 %d 字节' % pending))
    return issues

def raise_alerts(cfg, issues=None, source='status'):
    issues = evaluate(cfg) if issues is None else issues
    if not issues:
        return {'raised': 0}
    d = os.path.join(C.WS, cfg.get('alert', {}).get('dir', '_local/impl_work/alerts'))
    os.makedirs(d, exist_ok=True)
    now = datetime.datetime.now()
    text = '[%s] %s\n' % (now.isoformat(timespec='seconds'), source) + ''.join(
        '- %s: %s\n' % (code, msg) for code, msg in issues)
    path = os.path.join(d, now.strftime('%Y%m%d-%H%M%S') + '.txt')
    with open(path, 'w', encoding='utf-8') as f:
        f.write(text)
    with open(os.path.join(d, 'alerts.jsonl'), 'a', encoding='utf-8') as f:
        f.write(json.dumps({'at': C.now(), 'source': source,
                            'issues': [{'code': c, 'msg': m} for c, m in issues]}, ensure_ascii=False) + '\n')
    hook = (cfg.get('alert') or {}).get('webhook')
    sent = None
    if hook:
        try:
            req = urllib.request.Request(hook, data=json.dumps({'text': text}).encode('utf-8'),
                                         headers={'Content-Type': 'application/json'})
            with urllib.request.urlopen(req, timeout=8) as r:
                sent = r.status
        except Exception as e:
            sent = 'error:%s' % str(e)[:120]
    mail = send_mail(cfg, '[QQ同步告警] %d 项' % len(issues), text)
    C.log('alert', issues=[c for c, _ in issues], path=path, webhook_status=sent, mail_status=mail)
    return {'raised': len(issues), 'path': path, 'webhook': sent, 'mail': mail, 'text': text}

def main(argv=None):
    argv = argv or []
    cfg = C.load_cfg()
    if '--test-send' in argv:
        r = raise_alerts(cfg, issues=[('self_test', '告警通道自测（由 --test-send 触发）')],
                         source='selftest')
        r.pop('text', None)
        print(json.dumps(r, ensure_ascii=False, indent=1))
        return 0 if str(r.get('mail')) in ('None', 'smtp:ok') else 4
    r = raise_alerts(cfg, source='cli')
    print(json.dumps(r, ensure_ascii=False, indent=1))
    return 0 if r['raised'] == 0 else 3

if __name__ == '__main__':
    raise SystemExit(main(sys.argv[1:]))
