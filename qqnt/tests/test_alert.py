# -*- coding: utf-8 -*-
"""告警判据的夹具：把「台账不该为空」「明文库不该消失」变成可复跑的断言。

不联网、不发通知：webhook 留空时只落盘，测试只检查 issues 列表与落盘文件存在。
"""
import os, sys, json, sqlite3, tempfile, shutil
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, 'impl'))
import common as C
import s03_ledger
import alert as A

def main():
    tmp = tempfile.mkdtemp(prefix='alert_')
    try:
        cfg = {'ledger': '_local/_tmp_alert/ledger.db', 'work': '_local/_tmp_alert',
               'live': {'db': 'nt_msg.db', 'dir': tmp},
               'group_id': 1, 'alert': {'dir': '_local/_tmp_alert/alerts', 'max_stale_hours': 30,
                                        'max_pending_wal': 1024}}
        led = os.path.join(C.WS, cfg['ledger'])
        os.makedirs(os.path.dirname(led), exist_ok=True)
        if os.path.exists(led):
            os.remove(led)
        con = s03_ledger.connect(cfg, init=True)
        con.execute("insert into sync_runs(started_at,finished_at,status,group_id,mode) values(?,?,'ok',1,'full')",
                    (C.now(), C.now()))
        con.commit(); con.close()

        issues = dict(A.evaluate(cfg))
        # 空台账 + 缺明文库：必须两条都报
        ok1 = ('ledger_empty' not in issues) is False and issues.get('plain_missing', '').startswith('明文库不存在')

        # 造一个「页账不一致」的明文库：文件 2 页，库头写 5 页
        pdir = os.path.join(C.WS, cfg['work'], 'plain')
        os.makedirs(pdir, exist_ok=True)
        p = os.path.join(pdir, 'nt_msg.db')
        head = bytearray(4096 * 2)
        head[0:16] = b'SQLite format 3\x00'
        head[28:32] = (5).to_bytes(4, 'big')
        with open(p, 'wb') as f:
            f.write(head)
        issues2 = dict(A.evaluate(cfg))
        ok2 = 'page_mismatch' in issues2

        # 告警落盘
        r = A.raise_alerts(cfg, source='test')
        ok3 = r['raised'] >= 1 and os.path.exists(r['path'])

        ok = ok1 and ok2 and ok3
        print(('PASS' if ok else 'FAIL') + ' issues=%s mismatch=%s raised=%s' % (sorted(issues), 'page_mismatch' in issues2, r.get('raised')))
        return 0 if ok else 1
    finally:
        shutil.rmtree(tmp, ignore_errors=True)
        shutil.rmtree(os.path.join(C.WS, '_local', '_tmp_alert'), ignore_errors=True)

if __name__ == '__main__':
    raise SystemExit(main())
