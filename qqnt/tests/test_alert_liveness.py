# -*- coding: utf-8 -*-
"""告警活性判据：skipped 也算活着，避免「QQ 没开」被误报成 stale。

背景：QQ 关掉时 run_sync 写 status='skipped'（不是失败，是常态）。
若 stale 只认 status='ok'，一夜过去就报警；阈值从 30 小时收紧到 6 小时后这会变成天天误报。
"""
import os, sys, sqlite3, tempfile, datetime
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, 'impl'))
import common as C
import s03_ledger
import alert as A


def iso(delta_hours):
    return (datetime.datetime.now().astimezone()
            - datetime.timedelta(hours=delta_hours)).isoformat(timespec='seconds')


def build(cfg, rows):
    led = os.path.join(C.WS, cfg['ledger'])
    os.makedirs(os.path.dirname(led), exist_ok=True)
    if os.path.exists(led):
        os.remove(led)
    con = s03_ledger.connect(cfg, init=True)
    for status, hours in rows:
        con.execute("insert into sync_runs(started_at,finished_at,status,group_id,mode) "
                    "values(?,?,?,1,'full')", (iso(hours), iso(hours), status))
    con.execute("insert into messages(conv,msg_id,ts,uin,uid,len,sha256,text,iso) "
                "values(491059981,'m1',1,'u','u',3,'x','abc','2026-01-01')")
    con.commit(); con.close()


def main():
    cases = []
    base = {'work': '_local/_tmp_live', 'live': {'db': 'nt_msg.db', 'dir': tempfile.gettempdir()},
            'group_id': 1, 'alert': {'dir': '_local/_tmp_live/alerts', 'max_stale_hours': 6,
                                     'max_pending_wal': 1 << 30}}
    # 1) 最近 1 小时是 skipped，成功在 3 小时前 → 不算 stale
    cfg = dict(base, ledger='_local/_tmp_live/a.db')
    build(cfg, [('ok', 3), ('skipped', 1)])
    codes = dict(A.evaluate(cfg))
    cases.append(('skipped_recent_no_stale', 'stale' not in codes))

    # 2) 7 小时没有任何运行（成功也在 7 小时前）→ 必须 stale
    cfg = dict(base, ledger='_local/_tmp_live/b.db')
    build(cfg, [('ok', 7), ('skipped', 8)])
    codes = dict(A.evaluate(cfg))
    cases.append(('idle_7h_is_stale', 'stale' in codes))

    # 3) 从未运行 → never_ran
    cfg = dict(base, ledger='_local/_tmp_live/c.db')
    build(cfg, [])
    codes = dict(A.evaluate(cfg))
    cases.append(('never_ran', 'never_ran' in codes))

    # 4) 失败晚于成功 → last_run_failed（活性不掩盖失败）
    cfg = dict(base, ledger='_local/_tmp_live/d.db')
    build(cfg, [('ok', 2)])
    con = sqlite3.connect(os.path.join(C.WS, cfg['ledger']), timeout=15)
    con.execute("insert into failures(at,stage,code,detail) values(?,?,?,?)",
                (iso(1), 'extract', 'EXTRACT_FAIL', 'boom'))
    con.commit(); con.close()
    codes = dict(A.evaluate(cfg))
    cases.append(('fail_after_ok', 'last_run_failed' in codes))

    bad = [n for n, ok in cases if not ok]
    print('PASS cases=%d' % len(cases) if not bad else 'FAIL %s' % bad)
    return 0 if not bad else 1


if __name__ == '__main__':
    raise SystemExit(main())
