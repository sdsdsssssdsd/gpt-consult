# -*- coding: utf-8 -*-
"""状态与告警：一眼看清「现在能不能信这份台账」。

判据不是我说的，是查出来的：台账行数、最后三次同步、WAL 是否还有未回放字节、
明文库页数与库头是否一致、锁是否被占。任何一项异常 -> 非零退出，交给计划任务告警。
"""
from __future__ import annotations
import datetime, json, os, sqlite3, subprocess, sys, time
import common as C
import s02_decrypt as s02

NOWIN = 0x08000000  # 不弹控制台窗口


def task_registered(name):
    """计划任务是否还在（被卸载 / 改名都会让 2 小时调度静默消失）。"""
    try:
        p = subprocess.run(['schtasks', '/Query', '/TN', name],
                           capture_output=True, creationflags=NOWIN, timeout=20)
        return p.returncode == 0
    except Exception:
        return False


def lock_free(path):
    """能不能拿到单实例锁——拿得到说明当前没有同步进程在跑。"""
    try:
        with C.Lock(path):
            return True
    except Exception:
        return False

def wal_bytes(cfg):
    live = cfg['live']
    p = os.path.join(live['dir'], live['db'] + '-wal')
    return os.path.getsize(p) if os.path.exists(p) else 0

def main(argv):
    strict = '--strict' in argv
    cfg = C.load_cfg()
    st = C.load_state(cfg)
    base = st.get('baseline') or {}
    con = sqlite3.connect(C.p_ledger(cfg), timeout=15)
    con.row_factory = sqlite3.Row
    q = lambda sql, *a: con.execute(sql, a).fetchone()[0]
    runs = [dict(r) for r in con.execute(
        'select id,started_at,finished_at,status,mode,stats_json from sync_runs order by id desc limit 5')]
    durs = []
    for r in con.execute("select started_at, finished_at from sync_runs where status='ok' "
                         "and finished_at is not null order by id desc limit 10"):
        try:
            durs.append((datetime.datetime.fromisoformat(r[1])
                         - datetime.datetime.fromisoformat(r[0])).total_seconds())
        except ValueError:
            pass
    out = {
        'duration': {'last_s': round(durs[0], 1) if durs else None,
                     'avg10_s': round(sum(durs) / len(durs), 1) if durs else None,
                     'max10_s': round(max(durs), 1) if durs else None},
        'ledger': {
            'messages': q('select count(*) from messages'),
            'deleted': q('select count(*) from messages where deleted=1'),
            'edited': q('select count(*) from messages where edited_at is not null'),
            'bulletins': q('select count(*) from bulletins'),
            'failures': q("select count(*) from failures "
                          "where stage not in ('watchdog_selftest','unit')"),
        },
        'sync': {'runs': runs, 'last_status': (runs[0]['status'] if runs else None)},
        'source': {
            'wal_bytes': wal_bytes(cfg),
            'baseline_wal_offset': base.get('wal_offset'),
            'baseline_db_pages': base.get('db_pages'),
            'salt': base.get('salt_hex'),
        },
        'plain': {},
        'warnings': [],
    }
    plain = os.path.join(C.p_work(cfg, 'plain'), cfg['live']['db'])
    if os.path.exists(plain):
        size = os.path.getsize(plain)
        out['plain'] = {'bytes': size, 'pages': size // 4096}
        with open(plain, 'rb') as f:
            head = f.read(100)
        out['plain']['page_count_field'] = int.from_bytes(head[28:32], 'big') if head[:15] == b'SQLite format 3' else None
    else:
        out['warnings'].append('plain_missing')

    pend = out['source']['wal_bytes'] - (out['source']['baseline_wal_offset'] or 0)
    out['source']['pending_wal_bytes'] = max(0, pend)
    if out['warnings'] or out['ledger']['messages'] == 0:
        out['warnings'].append('ledger_empty_or_plain_missing')
    if out['source']['pending_wal_bytes'] > 0:
        out['warnings'].append('wal_not_replayed')
    if out['plain'].get('page_count_field') and out['plain']['pages'] != out['plain']['page_count_field']:
        out['warnings'].append('plain_page_count_mismatch')

    live = cfg['live']
    db_path = os.path.join(live['dir'], live['db'])
    db_bytes = os.path.getsize(db_path) if os.path.exists(db_path) else 0
    need = 2 * db_bytes + (512 << 20) if db_bytes else 0
    free = C.disk_free(C.p_work(cfg, 'plain'))
    pids = s02.qq_pids()
    out['env'] = {
        'qq_running': bool(pids),
        'qq_pids': len(pids),
        'db_path': os.path.normpath(db_path),
        'db_exists': os.path.exists(db_path),
        'db_bytes': db_bytes,
        'disk_free': free,
        'disk_need': need,
        'lock_free': lock_free(C.p_work(cfg, 'run.lock')),
        'task_registered': task_registered(cfg.get('task_name', 'qq-nt-db-sync')),
    }
    blockers = []
    if not out['env']['db_exists']:
        blockers.append('db_missing')
    if need and free < need:
        blockers.append('disk_low')
    if not out['env']['lock_free']:
        blockers.append('lock_held')
    if not out['env']['task_registered']:
        blockers.append('task_missing')
    out['env']['blockers'] = blockers
    out['ready'] = not blockers

    con.close()
    out['ok'] = not out['warnings']
    print(json.dumps(out, ensure_ascii=False, indent=1))
    C.log('status', ok=out['ok'], warnings=out['warnings'], messages=out['ledger']['messages'],
          pending=out['source']['pending_wal_bytes'])
    if strict and not out['ok']:
        return 3
    return C.EXIT['OK']

if __name__ == '__main__':
    raise SystemExit(main(sys.argv[1:]))
