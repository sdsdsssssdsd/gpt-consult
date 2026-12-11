# -*- coding: utf-8 -*-
"""给 MCP / CLI 共用的一层薄接口：读群、读消息、查状态、触发同步、导出。

设计约束：
- 不复制业务逻辑，能调 run_sync / export / alert 就调；
- 只读查询直接打台账（ledger.db），不碰 3.7 GB 明文库，毫秒级；
- 触发同步不阻塞调用方：spawn 后用 qq_sync_status 轮询。
"""
from __future__ import annotations
import json, os, sqlite3, subprocess, sys, datetime

import common as C

ROOT = C.WS


def _ledger(cfg):
    con = sqlite3.connect(os.path.join(C.WS, cfg['ledger']))
    con.row_factory = sqlite3.Row
    return con


def groups(cfg=None):
    """群号→群名。优先读缓存 _local/impl_work/groups.json，其次从已解密的 group_info 现取。"""
    cfg = cfg or C.load_cfg()
    cache = os.path.join(C.WS, cfg['work'], 'groups.json')
    if os.path.exists(cache):
        try:
            return json.load(open(cache, encoding='utf-8'))
        except Exception:
            pass
    gi = os.path.join(C.WS, cfg['work'], 'plain', 'group_info.db')
    if not os.path.exists(gi):
        return []
    con = sqlite3.connect(gi)
    out = []
    for gid, name in con.execute("select [60001], [60007] from group_list"):
        if gid:
            out.append({'conv': int(gid), 'name': name or ''})
    con.close()
    os.makedirs(os.path.dirname(cache), exist_ok=True)
    json.dump(out, open(cache, 'w', encoding='utf-8'), ensure_ascii=False)
    return out


def messages(cfg=None, conv=None, limit=20, since=None, kind=None, q=None,
             include_deleted=False):
    cfg = cfg or C.load_cfg()
    conv = int(conv) if conv else int(cfg['group_id'])
    sql = ["select msg_id,conv,ts,iso,uin,uid,len,deleted,edited_at,text",
           "from messages where conv=?", ]
    args = [conv]
    if not include_deleted:
        sql.append("and deleted=0")
    if since:
        sql.append("and iso>=?")
        args.append(since)
    # 台账没有 kind 列（它是导出层按 ts/text 算的分类），带 kind 过滤时先多取再筛
    fetch = max(1, min(int(limit), 500))
    if kind:
        fetch = max(fetch, min(2000, fetch * 8))
    if q:
        sql.append("and text like ?")
        args.append('%' + q + '%')
    sql.append("order by ts desc limit ?")
    args.append(fetch)
    con = _ledger(cfg)
    rows = [dict(r) for r in con.execute(' '.join(sql), args)]
    con.close()
    if kind:
        import export as E
        for r in rows:
            r['kind'] = E.classify(r['ts'], r['text'])
        rows = [r for r in rows if r['kind'] == kind][:max(1, min(int(limit), 500))]
    return {'conv': conv, 'count': len(rows), 'messages': rows}


def announcement(cfg=None, conv=None):
    cfg = cfg or C.load_cfg()
    conv = int(conv) if conv else int(cfg['group_id'])
    con = _ledger(cfg)
    r = con.execute("select conv,chars,sha256,path,text,captured_at from bulletins "
                    "where conv=? order by captured_at desc limit 1", (conv,)).fetchone()
    con.close()
    return dict(r) if r else None


def status(cfg=None):
    cfg = cfg or C.load_cfg()
    out = {'ok': True, 'warnings': []}
    try:
        con = _ledger(cfg)
        out['messages'] = con.execute("select count(*) from messages").fetchone()[0]
        out['deleted'] = con.execute("select count(*) from messages where deleted=1").fetchone()[0]
        out['edited'] = con.execute("select count(*) from messages where edited_at is not null").fetchone()[0]
        out['bulletins'] = con.execute("select count(*) from bulletins").fetchone()[0]
        out['failures'] = con.execute("select count(*) from failures").fetchone()[0]
        runs = [dict(r) for r in con.execute(
            "select id,started_at,finished_at,status,mode,detail from sync_runs order by id desc limit 1")]
        out['last_run'] = runs[0] if runs else None
        con.close()
    except Exception as e:
        out['ok'] = False
        out['warnings'].append('ledger:%s' % e)
    plain = os.path.join(C.WS, cfg['work'], 'plain', 'nt_msg.db')
    out['plain'] = {'path': plain, 'exists': os.path.exists(plain),
                    'bytes': os.path.getsize(plain) if os.path.exists(plain) else 0}
    live = os.path.normpath(os.path.join(cfg['live'].get('dir', ''), cfg['live'].get('db', 'nt_msg.db')))
    out['live_db'] = {'path': live, 'exists': os.path.exists(live),
                      'bytes': os.path.getsize(live) if os.path.exists(live) else 0}
    out['sync'] = sync_status(cfg)
    return out


def sync_status(cfg=None):
    cfg = cfg or C.load_cfg()
    p = os.path.join(C.WS, cfg['work'], 'mcp_last_sync.json')
    info = {}
    if os.path.exists(p):
        try:
            info = json.load(open(p, encoding='utf-8'))
        except Exception:
            pass
    running = False
    # Lock 是上下文管理器（__enter__ 抢锁、__exit__ 放锁），没有 acquire/release 方法。
    # 写成 lk.acquire() 会抛 AttributeError，把「空闲」永远误报成「在跑」。
    try:
        with C.Lock(os.path.join(C.WS, cfg['work'], 'run.lock')):
            pass
    except BlockingIOError:
        running = True
    except Exception:
        pass
    info['running'] = running
    return info


def _task_name(cfg):
    return (cfg.get('schedule') or {}).get('task_name', 'qq-nt-db-sync')


def _task_exists(name):
    try:
        r = subprocess.run(['schtasks', '/Query', '/TN', name],
                           stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, timeout=15,
                           creationflags=0x08000000 if os.name == 'nt' else 0)
        return r.returncode == 0
    except Exception:
        return False


def start_sync(cfg=None, force=False):
    cfg = cfg or C.load_cfg()
    st = sync_status(cfg)
    if st.get('running'):
        return {'started': False, 'reason': 'already_running', 'pid': st.get('pid')}
    # 非 force 优先交给计划任务：它是同一条命令，但由 Task Scheduler 拉起，
    # 没有"MCP 进程直接 spawn 后长时间不进入临界区"的不确定性。
    name = _task_name(cfg)
    if not force and _task_exists(name):
        flags = 0x08000000 if os.name == 'nt' else 0
        r = subprocess.run(['schtasks', '/Run', '/TN', name],
                           stdout=subprocess.PIPE, stderr=subprocess.STDOUT, timeout=30,
                           creationflags=flags, text=True, encoding='utf-8', errors='replace')
        info = {'pid': None, 'via': 'schtasks', 'task': name, 'started_at': C.now(),
                'schtasks_rc': r.returncode, 'schtasks_out': (r.stdout or '').strip()[:120]}
        json.dump(info, open(os.path.join(C.WS, cfg['work'], 'mcp_last_sync.json'), 'w',
                             encoding='utf-8'), ensure_ascii=False)
        C.log('mcp_sync_start', via='schtasks', task=name, rc=r.returncode)
        return {'started': r.returncode == 0, **info}
    logs = os.path.join(C.WS, cfg['work'], 'logs')
    os.makedirs(logs, exist_ok=True)
    ts = datetime.datetime.now().strftime('%Y%m%d-%H%M%S')
    log = os.path.join(logs, 'mcp-sync-%s.log' % ts)
    argv = [sys.executable, os.path.join(ROOT, 'impl', 'run_sync.py')]
    if force:
        argv.append('--force')
    flags = 0x08000000 if os.name == 'nt' else 0
    env = dict(os.environ, PYTHONIOENCODING='utf-8')
    with open(log, 'wb') as f:
        p = subprocess.Popen(argv, cwd=ROOT, stdout=f, stderr=subprocess.STDOUT,
                             creationflags=flags, env=env)
    info = {'pid': p.pid, 'via': 'spawn', 'started_at': C.now(), 'log': log, 'force': bool(force)}
    json.dump(info, open(os.path.join(C.WS, cfg['work'], 'mcp_last_sync.json'), 'w',
                         encoding='utf-8'), ensure_ascii=False)
    C.log('mcp_sync_start', pid=p.pid, force=bool(force), log=log)
    return {'started': True, **info}


def export_now(cfg=None, conv=None):
    cfg = cfg or C.load_cfg()
    import export as E
    return E.export(cfg, conv)


def test_alert(cfg=None):
    cfg = cfg or C.load_cfg()
    import alert as A
    r = A.raise_alerts(cfg, issues=[('self_test', 'MCP 触发的告警通道自测')], source='mcp')
    r.pop('text', None)
    return r
