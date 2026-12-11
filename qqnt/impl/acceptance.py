# -*- coding: utf-8 -*-
"""P7 验收：不是「跑完没报错」，是十条可复现的判据逐条出证据。

每条检查都留三样东西：判据、命令、实测值。任一条失败即整体失败（退出码非零），
失败项原样打印，不粉饰。
"""
from __future__ import annotations
import json, os, sqlite3, subprocess, sys, time, datetime
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import common as C
import run_sync as R

PY = sys.executable
ROOT = C.ROOT

def sh(args, timeout=900):
    p = subprocess.run(args, cwd=os.path.dirname(ROOT), capture_output=True, text=True,
                       encoding='utf-8', errors='replace', timeout=timeout,
                       creationflags=0x08000000 if os.name == 'nt' else 0)
    return p.returncode, (p.stdout or '') + (p.stderr or '')

def main(argv):
    cfg = C.load_cfg()
    rep = {'at': C.now(), 'checks': []}
    def add(cid, title, ok, evidence):
        rep['checks'].append({'id': cid, 'title': title, 'ok': bool(ok), 'evidence': str(evidence)[:800]})
        print(('PASS ' if ok else 'FAIL ') + cid + ' ' + title + ' :: ' + str(evidence)[:200])

    # A1 台账 schema
    con = sqlite3.connect(C.p_ledger(cfg))
    cols = [r[1] for r in con.execute('pragma table_info(messages)')]
    pk = [r[1] for r in con.execute('pragma table_info(messages)') if r[5]]
    add('A1', '台账 schema v2（msg_id 主键）', 'msg_id' in cols and 'deleted' in cols and pk == ['conv', 'msg_id'],
        'cols=%s pk=%s' % (len(cols), pk))

    # A2 消息行数与唯一性
    n = con.execute('select count(*) from messages').fetchone()[0]
    dup = con.execute('select count(*) from (select conv,msg_id,count(*) c from messages group by 1,2 having c>1)').fetchone()[0]
    nul = con.execute('select count(*) from messages where msg_id is null or msg_id=0').fetchone()[0]
    add('A2', '目标群消息入库且 msg_id 唯一', n >= 583 and dup == 0 and nul == 0, 'rows=%s dup=%s null=%s' % (n, dup, nul))

    # A3 群公告
    b = con.execute('select chars, sha256, text from bulletins order by captured_at desc limit 1').fetchone()
    add('A3', '群公告落库（>=100 字符且含站点域名）', b and b[0] >= 100 and 'zhangsan' in (b[2] or ''), 'chars=%s sha=%s' % (b[0], b[1][:12]) if b else 'no bulletin')

    # A4 明文库页账
    plain = os.path.join(C.p_work(cfg, 'plain'), cfg['live']['db'])
    size = os.path.getsize(plain)
    head = open(plain, 'rb').read(100)
    pc = int.from_bytes(head[28:32], 'big')
    add('A4', '明文库页数与库头一致', size % 4096 == 0 and size // 4096 == pc, 'bytes=%s pages=%s header_pc=%s' % (size, size // 4096, pc))

    # A5 baseline 与 salt
    st = C.load_state(cfg)
    base = st.get('baseline') or {}
    add('A5', 'baseline 已固化（salt/pages/wal_offset）',
        bool(base.get('salt_hex')) and bool(base.get('db_pages')) and base.get('wal_offset') is not None,
        'salt=%s pages=%s wal_offset=%s' % (base.get('salt_hex'), base.get('db_pages'), base.get('wal_offset')))

    # A6 模式判定（纯函数单测；不靠"跑得快"这种不可复现证据）
    sys.path.insert(0, ROOT)
    import run_sync as RS
    sig = {'bytes': 10, 'hash': 'aaa'}
    base = {'db_sig': sig, 'wal_salt': [1, 2], 'wal_sig': {'bytes': 10, 'hash': 'w'},
            'wal_offset': 32 + 2 * (24 + 4096), 'salt_hex': '00'}
    wal_same = {'salt': [1, 2]}
    cases = [
        ('noop', RS.decide_mode(base, sig, base['wal_sig'], wal_same, True)),
        ('incremental', RS.decide_mode(base, sig, {'bytes': 9000, 'hash': 'w2'}, wal_same, True)),
        ('incremental', RS.decide_mode(base, sig, {'bytes': 9000, 'hash': 'w2'}, {'salt': [9, 9]}, True)),
        ('full', RS.decide_mode(base, {'bytes': 11, 'hash': 'bbb'}, base['wal_sig'], wal_same, True)),
        ('full', RS.decide_mode(base, sig, base['wal_sig'], wal_same, False)),
    ]
    bad = [c for c in cases if c[0] != c[1][0]]
    add('A6', '三模式判定（noop/incremental/full）', not bad, 'cases=%s bad=%s' % ([c[1][0] for c in cases], bad))

    # A6b 真实复跑：内容未变时应落到 noop/incremental（不做硬性要求，仅记录）
    rc, out = sh([PY, os.path.join(ROOT, 'run_sync.py')])
    try:
        j2 = json.loads(out.strip().splitlines()[-1])
    except Exception:
        j2 = {}
    add('A6b', '真实复跑记录（QQ 活跃时可能是 full）', rc == 0,
        'rc=%s mode=%s' % (rc, j2.get('mode')))

    # A7 并发互斥
    holder = subprocess.Popen([PY, os.path.join(ROOT, 'hold_lock.py'), '8'], cwd=os.path.dirname(ROOT),
                              stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
                              creationflags=0x08000000 if os.name == 'nt' else 0)
    time.sleep(2.0)
    rc2, out2 = sh([PY, os.path.join(ROOT, 'run_sync.py')])
    holder.wait(timeout=30)
    add('A7', '持锁时第二个实例退出 10 且不写台账', rc2 == 10 and 'LOCKED' in out2, 'rc=%s out=%s' % (rc2, out2.strip()[-120:]))

    # A8 计划任务在册
    rc3, out3 = sh(['schtasks', '/Query', '/TN', 'qq-nt-db-sync', '/FO', 'LIST'], timeout=60)
    add('A8', '计划任务 qq-nt-db-sync 已注册', rc3 == 0 and 'qq-nt-db-sync' in out3,
        'rc=%s has_task=%s' % (rc3, 'qq-nt-db-sync' in out3))

    # A9 日志可解析
    logs = sorted(os.listdir(os.path.join(ROOT, 'logs')))
    bad = 0; total = 0
    if logs:
        with open(os.path.join(ROOT, 'logs', logs[-1]), 'r', encoding='utf-8') as f:
            for line in f:
                line = line.strip()
                if not line: continue
                total += 1
                try: json.loads(line)
                except ValueError: bad += 1
    add('A9', '运行日志逐行合法 JSON', total > 0 and bad == 0, 'file=%s lines=%s bad=%s' % (logs[-1] if logs else None, total, bad))

    # A10 增量回放能力（真库夹具）
    rc4, out4 = sh([PY, os.path.join(os.path.dirname(ROOT), 'tests', 'test_wal_real_group_info.py')], timeout=600)
    add('A10', '真库 WAL 回放夹具通过', rc4 == 0 and 'PASS' in out4, out4.strip().splitlines()[-1] if out4.strip() else 'no output')

    # A11 编辑/撤回追踪（真库只读，用同 schema 夹具验分支）
    rc5, out5 = sh([PY, os.path.join(os.path.dirname(ROOT), 'tests', 'test_ledger_tracking.py')], timeout=300)
    add('A11', '编辑与撤回追踪（夹具）', rc5 == 0 and out5.strip().startswith('PASS'),
        out5.strip().splitlines()[-1] if out5.strip() else 'no output')

    # A12 告警判据（夹具：空台账/缺明文库/页账不一致/落盘）
    rc6, out6 = sh([PY, os.path.join(os.path.dirname(ROOT), 'tests', 'test_alert.py')], timeout=120)
    add('A12', '告警判据与落盘（夹具）', rc6 == 0 and out6.strip().startswith('PASS'),
        out6.strip().splitlines()[-1] if out6.strip() else 'no output')

    # A13 状态命令含耗时统计（运维可观测）
    rc7, out7 = sh([PY, os.path.join(ROOT, 'status.py')], timeout=60)
    try:
        s7 = json.loads(out7[out7.index('{'):])
    except Exception:
        s7 = {}
    add('A13', 'status 输出耗时与健康位', rc7 == 0 and s7.get('ok') is True
        and isinstance(s7.get('duration', {}).get('last_s'), (int, float)),
        'ok=%s last_s=%s avg10=%s' % (s7.get('ok'), s7.get('duration', {}).get('last_s'),
                                     s7.get('duration', {}).get('avg10_s')))

    # A14 导出可用（CSV 行数 = 台账行数，且带 BOM）
    rc8, out8 = sh([PY, os.path.join(ROOT, 'export.py')], timeout=120)
    expdir = os.path.join(C.WS, 'exports', str(cfg['group_id']))
    sm = os.path.join(expdir, 'summary.json')
    ok14 = False; ev14 = 'no summary'
    if rc8 == 0 and os.path.exists(sm):
        s = json.load(open(sm, encoding='utf-8'))
        csvp = os.path.join(expdir, 'messages.csv')
        with open(csvp, 'rb') as f:
            bom = f.read(3) == b'\xef\xbb\xbf'
        import csv as _csv
        # 不能按换行数算：消息正文里有空行，行数会被高估（实测 2,544 vs 583）
        with open(csvp, encoding='utf-8-sig', newline='') as f:
            rows_csv = sum(1 for _ in _csv.reader(f)) - 1
        ledger_n = con.execute('select count(*) from messages where conv=?', (cfg['group_id'],)).fetchone()[0]
        kinds = s.get('kinds') or {}
        kinds_ok = bool(kinds) and sum(kinds.values()) == s['messages']
        ok14 = s['messages'] == ledger_n == rows_csv and bom and kinds_ok
        ev14 = 'csv=%s ledger=%s bom=%s kinds=%s bytes=%s' % (
            rows_csv, ledger_n, bom, kinds, s['bytes']['messages_csv'])
    add('A14', '导出 CSV 与台账一致且带 BOM', ok14, ev14)

    # A15 错口令必须判否（负面路径）
    rc15, out15 = sh([PY, os.path.join(ROOT, '..', 'tests', 'test_key_negative.py')], timeout=300)
    ok15 = rc15 == 0 and '"real_ok": true' in out15 and '"ok": true' not in out15.replace('"real_ok": true', '')
    add('A15', '错口令判否、真实口令判是', ok15, (out15 or '').strip().splitlines()[-1][:180])

    # A16 磁盘闸门（纯函数）
    rc16, out16 = sh([PY, os.path.join(ROOT, '..', 'tests', 'test_disk_guard.py')], timeout=60)
    add('A16', '磁盘不足在解密前退出', rc16 == 0 and 'DISK_FULL' in (out16 or ''), (out16 or '').strip()[:120])

    # A17 增量闸门（无密钥 / 坏帧 → 必须回落）
    rc17, out17 = sh([PY, os.path.join(ROOT, '..', 'tests', 'test_wal_health.py')], timeout=60)
    add('A17', '无密钥或坏帧回落全量', rc17 == 0 and '"bad": []' in (out17 or ''), (out17 or '').strip()[:120])

    # A18 卡死兜底：看门狗 + 阶段日志（卡住时唯一能指认位置的东西）
    src_rs = open(os.path.join(ROOT, 'run_sync.py'), encoding='utf-8').read()
    wd_ok = ("threading.Timer" in src_rs and "_watchdog_fire" in src_rs
             and C.EXIT.get('WATCHDOG') == 24)
    log_path = os.path.join(ROOT, 'logs', 'run-%s.jsonl' % datetime.datetime.now().strftime('%Y%m%d'))
    stages = []
    if os.path.exists(log_path):
        for line in open(log_path, encoding='utf-8'):
            try:
                r = json.loads(line)
            except ValueError:
                continue
            if r.get('event') == 'stage':
                stages.append(r.get('name'))
    need = {'locked', 'snapshot_start', 'key_scan_start', 'decrypt_start'}
    add('A18', '看门狗 24 + 阶段日志齐备', wd_ok and need.issubset(set(stages)),
        'watchdog=%s stages=%s' % (wd_ok, sorted(set(stages))[:6]))

    # A19 告警活性：skipped 也算活着，避免 QQ 没开被误报 stale
    rc19, out19 = sh([PY, os.path.join(ROOT, '..', 'tests', 'test_alert_liveness.py')], timeout=120)
    add('A19', '告警活性把 skipped 计入、无运行才 stale', rc19 == 0 and 'PASS cases=4' in (out19 or ''),
        (out19 or '').strip()[:120])

    # A20 看门狗动态自测（真起子进程看退出码，不只静态 grep）
    rc20, out20 = sh([PY, os.path.join(ROOT, '..', 'tests', 'test_watchdog.py')], timeout=120)
    add('A20', '看门狗到点写日志并以 24 退出', rc20 == 0 and 'PASS rc=24' in (out20 or ''),
        (out20 or '').strip()[:120])

    # A21 环境体检：库在/任务在/空间够/锁可用，ready 必须为真
    rc21, out21 = sh([PY, os.path.join(ROOT, 'status.py')], timeout=120)
    st = {}
    if rc21 == 0:
        try:
            st = json.loads(out21)
        except ValueError:
            st = {}
    env = st.get('env') or {}
    ok21 = (bool(st.get('ready')) and env.get('db_exists') and env.get('task_registered')
            and env.get('lock_free') and (env.get('disk_free') or 0) >= (env.get('disk_need') or 1)
            and env.get('blockers') == [])
    add('A21', '环境体检 ready 且无阻塞项',
        ok21, json.dumps({k: env.get(k) for k in ('qq_running', 'db_exists', 'task_registered',
                                                  'lock_free', 'blockers')}, ensure_ascii=False)[:160])

    # A22 失败留痕：早退分支与看门狗都要写 failures（否则告警看不见）
    src = open(os.path.join(ROOT, 'run_sync.py'), encoding='utf-8').read()
    calls = src.count('record_failure(')
    rc22, out22 = sh([PY, os.path.join(ROOT, '..', 'tests', 'test_failure_trace.py')], timeout=120)
    add('A22', '早退与看门狗失败留痕', calls >= 6 and rc22 == 0 and 'PASS' in (out22 or ''),
        'calls=%d %s' % (calls, (out22 or '').strip()[:100]))

    # A23 告警外送：本地回环收 POST，且端口不通时必须落盘并标 error（不能整体炸）
    rc23, out23 = sh([PY, os.path.join(ROOT, '..', 'tests', 'test_webhook_local.py')], timeout=120)
    add('A23', 'webhook 真被调用且失败不炸', rc23 == 0 and 'PASS' in (out23 or ''),
        (out23 or '').strip()[:140])

    # A24 台账可重建：空台账从明文库重提取，必须与生产台账逐条一致
    rc24, out24 = sh([PY, os.path.join(ROOT, '..', 'tests', 'test_ledger_rebuild.py')], timeout=300)
    add('A24', '台账删掉可从明文库重建且逐条一致', rc24 == 0 and 'same_pairs": true' in (out24 or ''),
        (out24 or '').strip()[:140])

    # A25 方案-实现-验收对照表：引用文件必须存在，每个 A 编号都要在表里
    rc25, out25 = sh([PY, os.path.join(ROOT, '..', 'tests', 'test_traceability.py')], timeout=120)
    add('A25', '对照表引用可达且覆盖全部验收项', rc25 == 0 and 'PASS' in (out25 or ''),
        (out25 or '').strip()[:160])

    # A26 邮件通道：假 SMTP 端到端 + 凭据不进工作区
    rc26, out26 = sh([PY, os.path.join(ROOT, '..', 'tests', 'test_mail_local.py')], timeout=120)
    _cfg = json.load(open(os.path.join(ROOT, 'config.json'), encoding='utf-8'))
    _smtp = ((_cfg.get('alert') or {}).get('smtp') or {})
    cred_out = bool(_smtp.get('credentials_path')) and 'auth' not in _smtp
    add('A26', '邮件通道可用且授权码在工作区外',
        rc26 == 0 and 'PASS' in (out26 or '') and cred_out,
        (out26 or '').strip()[:110] + ' cred_out=%s' % cred_out)

    # A27 MCP 协议端到端：起进程、initialize、tools/list、tools/call
    rc27, out27 = sh([PY, os.path.join(ROOT, '..', 'tests', 'test_mcp_server.py')], timeout=120)
    add('A27', 'MCP 服务器协议可用（8 工具 / 读群消息）', rc27 == 0 and 'PASS' in (out27 or ''),
        (out27 or '').strip()[:150])

    con.close()
    rep['ok'] = all(c['ok'] for c in rep['checks'])
    rep['passed'] = sum(1 for c in rep['checks'] if c['ok'])
    outdir = os.path.join(C.WS, 'consult', 'GPT', '2026-12-05_B01_初版全案', '执行验收')
    os.makedirs(outdir, exist_ok=True)
    with open(os.path.join(outdir, 'acceptance-v2.json'), 'w', encoding='utf-8') as f:
        json.dump(rep, f, ensure_ascii=False, indent=1)
    print('SUMMARY %s %d/%d' % ('OK' if rep['ok'] else 'FAIL', rep['passed'], len(rep['checks'])))
    return 0 if rep['ok'] else 1

if __name__ == '__main__':
    raise SystemExit(main(sys.argv[1:]))
