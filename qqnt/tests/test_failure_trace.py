# -*- coding: utf-8 -*-
"""失败留痕：早退分支与看门狗都必须落一行 failures。

为什么单独测：这类分支平时不触发，等真出故障时才发现表里没有记录、告警看不见，
就只能在事后翻日志。这里直接调 record_failure，再真跑一次看门狗自测。
"""
import os, sys, json, sqlite3, subprocess, datetime, io

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, 'impl'))
import common as C
import run_sync


def latest(code):
    con = sqlite3.connect(C.p_ledger(C.load_cfg()))
    row = con.execute('select at,stage,code,detail from failures where code=? order by id desc limit 1',
                      (code,)).fetchone()
    con.close()
    return row


def main():
    cfg = C.load_cfg()
    con = sqlite3.connect(C.p_ledger(cfg))
    before = con.execute('select count(*) from failures').fetchone()[0]
    con.close()
    ok_write = run_sync.record_failure(cfg, 'unit', 'TEST_TRACE', 'from test_failure_trace')
    con = sqlite3.connect(C.p_ledger(cfg))
    after = con.execute('select count(*) from failures').fetchone()[0]
    con.close()
    row = latest('TEST_TRACE')
    ok_row = bool(row) and row[1] == 'unit' and 'test_failure_trace' in (row[3] or '')

    py = sys.executable
    p = subprocess.run([py, os.path.join(ROOT, 'impl', 'run_sync.py'), '--watchdog-selftest', '1'],
                       capture_output=True, text=True, timeout=60)
    wd = latest('WATCHDOG_TIMEOUT')
    con = sqlite3.connect(C.p_ledger(cfg))
    fresh = False
    if wd:
        at = datetime.datetime.fromisoformat(wd[0])
        fresh = abs((datetime.datetime.now(at.tzinfo) - at).total_seconds()) < 120
    ok = bool(ok_write and after == before + 1 and ok_row and p.returncode == 24 and fresh)
    con.execute("delete from failures where stage in ('watchdog_selftest','unit') or code='TEST_TRACE'")
    con.commit(); con.close()
    out = {'ok': ok, 'write': ok_write, 'before': before, 'after': after,
           'row_ok': ok_row, 'wd_rc': p.returncode, 'wd_fresh': fresh,
           'wd_code': wd[2] if wd else None, 'wd_detail': (wd[3] or '')[:60] if wd else None}
    print(('PASS' if ok else 'FAIL') + ' ' + json.dumps(out, ensure_ascii=False))
    return 0 if ok else 1


if __name__ == '__main__':
    raise SystemExit(main())
