# -*- coding: utf-8 -*-
"""编排：快路径 → 增量回放 → 全量解密 → 台账 → 提取。

三种模式：
  noop         活库与上次完全一致，什么都不做（只读 stat + 4KB 头哈希）
  incremental  .db 未变、WAL 盐未变且更长 → 只回放新帧
  full         .db 变了或 WAL 盐变了（发生过 checkpoint）→ 全量复制 + 全量解密
"""
from __future__ import annotations
import os, sys, json, traceback, sqlite3, threading, time
import common as C
import s01_snapshot, s02_decrypt, s03_ledger, s04_extract, s05_wal, alert as alert_mod

SYS_PATH_READY = True


def record_failure(cfg, stage, code, detail=''):
    """把一次失败写进 failures 表——早退分支（无库/磁盘不足/快照不稳）必须留痕。

    为什么：alert 的 last_run_failed 只看 failures 表。早退时只 print 不写表，
    告警看不见，只能等 6 小时后按 stale 报——把"立刻能报"拖成"半天后才知道"。
    """
    try:
        con = s03_ledger.connect(cfg, init=True)
        con.execute('insert into failures(at,stage,code,detail) values(?,?,?,?)',
                    (C.now(), stage, code, str(detail)[:2000]))
        con.commit(); con.close()
        return True
    except Exception as e:
        C.log('failure_record_error', stage=stage, code=code, error=str(e)[:200])
        return False


def _watchdog_fire(cfg, start, limit=None, stage='watchdog'):
    """进程级看门狗：卡死在 ReadProcessMemory / 磁盘 IO 时，靠这个把进程结束掉。

    为什么必须有：alert.max_run_seconds 只在**跑完之后**评估，进程卡死时永远走不到评估那一步；
    实测有过一次 PID 47936 在 11:10 自动触发后卡 4 分钟、CPU 只 13 s、日志零新增的情况。
    """
    try:
        C.log('watchdog_timeout', started=start,
              limit=(limit if limit is not None else cfg.get('watchdog_seconds', 600)))
        record_failure(cfg, stage, 'WATCHDOG_TIMEOUT', 'started=%s limit=%s' % (start, limit))
    finally:
        os._exit(C.EXIT['WATCHDOG'])


def live_paths(cfg):
    d = cfg['live']['dir']
    db = os.path.join(d, cfg['live']['db'])
    return db, db + '-wal'

def plain_path(cfg):
    return C.p_work(cfg, 'plain', cfg['live']['db'])

def wal_health(key, res):
    """增量回放能不能信（纯函数）：没取到密钥，或有帧 HMAC 不过，都必须回落全量。

    为什么不能只看 stopped_bad=0：密钥换过之后，旧密钥派生的 HMAC 会把所有新帧判为坏帧，
    表现为"回放成功但一条没进"——这种静默陈旧比报错更危险。
    """
    if not key:
        return False, 'key_missing'
    if (res or {}).get('stopped_bad', 0) > 0:
        return False, 'frame_hmac_mismatch'
    return True, ''

def full_rebuild(cfg, sig_db, sig_wal):
    """全量：快照 → 解密 → 回放快照自带的 WAL → 返回 (meta, base)。

    密钥必须在**快照副本**上重新扫描/派生：QQ 重启后口令会换，沿用增量分支里的旧 key
    去回放新 WAL，只会得到一堆 HMAC 不过的帧。
    """
    ident = s01_snapshot.snapshot(cfg)
    if not ident['stable']:
        raise RuntimeError('SNAPSHOT_UNSTABLE')
    rc = s02_decrypt.main()
    if rc != C.EXIT['OK']:
        raise RuntimeError('S02_RC_%d' % rc)
    snap_db = os.path.join(C.p_work(cfg, 'snapshot'), cfg['live']['db'])
    snap_wal = snap_db + '-wal'
    p = s02_decrypt.S.Params('sha1')
    pp, key, _ = s02_decrypt.find_passphrase(cfg, snap_db, p)
    salt = s02_decrypt.S.read_page1(snap_db, p)[:16]
    res = s05_wal.apply_wal(plain_path(cfg), snap_wal, key, p, 0, salt=salt)
    meta = {'mode': 'full', 'wal_apply': res}
    base = {'db_sig': C.file_sig_sampled(snap_db),
            'salt_hex': salt.hex(),
            'wal_salt': (res.get('header') or {}).get('salt'),
            'wal_sig': sig_wal,
            'wal_offset': res.get('next_offset') or 32,
            'db_pages': res.get('page_count') or 0}
    return meta, base, ident

def check_disk(db_bytes, work_dir, free=None):
    """全量解密前的磁盘闸门（纯函数，便于测）：需要 2 × 库大小 + 512 MB。"""
    need = db_bytes * 2 + (512 << 20)
    free = C.disk_free(work_dir) if free is None else free
    return {'ok': free >= need, 'free': free, 'need': need,
            'code': None if free >= need else 'DISK_FULL'}

def decide_mode(base, sig_db, sig_wal, wal, plain_exists):
    """模式判定抽成纯函数，便于单测：返回 (mode, note)。

    noop        主库与 WAL 内容都未变
    incremental 主库未变、WAL 有新内容（含换世代的盐）
    full        主库内容变了（checkpoint 已把页写进主库）或明文库缺失
    """
    if not base or not plain_exists:
        return 'full', 'no_baseline'
    if sig_db != base.get('db_sig'):
        return 'full', 'db_changed'
    same_salt = bool(wal) and wal['salt'] == base.get('wal_salt')
    if same_salt and sig_wal == base.get('wal_sig'):
        return 'noop', ''
    if wal:
        # WAL 内容与基线不同（变长、换世代、或被重写）→ 重扫整条 WAL。
        # 不依赖字节偏移：帧回放是幂等的（同一页写回同一内容），重扫代价只有几百帧，
        # 比"偏移算错、悄悄漏帧"便宜得多。
        return 'incremental', ''
    return 'noop', 'wal_vanished_treated_as_noop'


def sanity(plain):
    """回放后自检：能打开、能计数、不是 malformed。"""
    try:
        con = sqlite3.connect('file:' + plain + '?mode=ro', uri=True)
        n = con.execute('select count(*) from sqlite_master').fetchone()[0]
        con.close()
        return {'ok': n > 0, 'objects': n}
    except Exception as e:
        return {'ok': False, 'error': str(e)[:200]}

def main(argv):
    force = '--force' in argv
    cfg = C.load_cfg()
    start = C.now()
    # 看门狗自测：只证明"到点会写日志并以 24 退出"，不碰锁、不碰库。
    # 用法：python impl/run_sync.py --watchdog-selftest 3
    if '--watchdog-selftest' in argv:
        i = argv.index('--watchdog-selftest')
        secs = float(argv[i + 1]) if len(argv) > i + 1 else 2.0
        wd = threading.Timer(secs, _watchdog_fire, args=(cfg, start, secs, 'watchdog_selftest'))
        wd.daemon = True
        wd.start()
        print(json.dumps({'selftest': True, 'watchdog_seconds': secs}, ensure_ascii=False))
        time.sleep(max(5.0, secs + 5))
        return C.EXIT['OK']
    try:
        with C.Lock(C.p_work(cfg, 'run.lock')):
            wd = threading.Timer(float(cfg.get('watchdog_seconds', 600)), _watchdog_fire, args=(cfg, start))
            wd.daemon = True
            wd.start()
            C.log('stage', name='locked')
            state = C.load_state(cfg)
            base = state.get('baseline') or {}
            live_db, live_wal = live_paths(cfg)
            if not os.path.exists(live_db):
                C.log('abort', stage='pre', reason='no_db')
                record_failure(cfg, 'pre', 'NO_DB', live_db)
                print(json.dumps({'ok': False, 'stage': 'pre', 'code': 'NO_DB'}, ensure_ascii=False))
                return C.EXIT['NO_DB']
            # 内容签名（采样）而非 mtime：checkpoint 频繁 touch 主库，mtime 无判别力
            sig_db = C.file_sig_sampled(live_db)
            sig_wal = C.file_sig_sampled(live_wal, samples=2)
            plain = plain_path(cfg)
            mode = 'full'
            note = ''

            wal = None
            if sig_wal:
                with open(live_wal, 'rb') as f:
                    head = f.read(32)
                wal = s05_wal.wal_header(head) if len(head) == 32 else None
            if force:
                mode, note = 'full', 'forced'
            else:
                mode, note = decide_mode(base, sig_db, sig_wal, wal, os.path.exists(plain))

            # QQ 没开就没有密钥；高频调度下这会是常态，记一条 skipped 而不是失败
            if mode in ('full', 'incremental') and not s02_decrypt.qq_pids():
                C.log('skip_no_qq', mode=mode)
                con = s03_ledger.connect(cfg, init=True)
                con.execute('insert into sync_runs(started_at,finished_at,status,group_id,mode,snapshot_json,stats_json,detail) '
                            "values(?,?,'skipped',?,?,?,?,?)",
                            (start, C.now(), cfg['group_id'], mode, '{}', '{}', 'no_qq_process'))
                con.commit(); con.close()
                print(json.dumps({'ok': True, 'skipped': 'no_qq', 'mode': mode}, ensure_ascii=False))
                return C.EXIT['OK']

            meta = {}
            if mode == 'full':
                # 3.9 GB 全量解密要写 3.9 GB 明文；盘不够时宁可早退，也不留半个库。
                # 判据：工作盘剩余 < 源库大小 * 2 + 512 MB（明文 + 快照 + 余量）。
                C.log('stage', name='full_start')
                dg = check_disk(os.path.getsize(live_db), C.p_work(cfg, 'plain'))
                if not dg['ok']:
                    C.log('abort', stage='precheck', reason='disk_full', free=dg['free'], need=dg['need'])
                    record_failure(cfg, 'precheck', 'DISK_FULL', 'free=%s need=%s' % (dg['free'], dg['need']))
                    print(json.dumps({'ok': False, 'stage': 'precheck', 'code': 'DISK_FULL',
                                      'free': dg['free'], 'need': dg['need']}, ensure_ascii=False))
                    return C.EXIT['DISK_FULL']
                try:
                    meta, base, _ident = full_rebuild(cfg, sig_db, sig_wal)
                except RuntimeError as e:
                    code = str(e)
                    C.log('abort', stage='s01/s02', code=code)
                    record_failure(cfg, 's01/s02', code)
                    rc = int(code.split('_')[-1]) if code.startswith('S02_RC_') else C.EXIT['SNAPSHOT_UNSTABLE']
                    print(json.dumps({'ok': False, 'stage': 's01/s02', 'code': code}, ensure_ascii=False))
                    return rc
            elif mode == 'incremental':
                C.log('stage', name='incremental_start')
                snap_db = os.path.join(C.p_work(cfg, 'snapshot'), cfg['live']['db'])
                p = s02_decrypt.S.Params('sha1')
                pp, key, _ = s02_decrypt.find_passphrase(cfg, snap_db, p)
                salt = bytes.fromhex(base['salt_hex'])
                res = s05_wal.apply_wal(plain, live_wal, key, p, 0, salt=salt)
                ok_health, why = wal_health(key, res)
                chk = sanity(plain) if ok_health else {'ok': False, 'skipped': why}
                if not ok_health or not chk['ok']:
                    C.log('wal_apply_failed', detail=chk, why=why, fallback='full')
                    note = 'incremental_%s' % (why or 'sanity_failed')
                    dg = check_disk(os.path.getsize(live_db), C.p_work(cfg, 'plain'))
                    if not dg['ok']:
                        C.log('abort', stage='precheck', reason='disk_full', free=dg['free'], need=dg['need'])
                        record_failure(cfg, 'precheck', 'DISK_FULL', 'free=%s need=%s' % (dg['free'], dg['need']))
                        print(json.dumps({'ok': False, 'stage': 'precheck', 'code': 'DISK_FULL',
                                          'free': dg['free'], 'need': dg['need']}, ensure_ascii=False))
                        return C.EXIT['DISK_FULL']
                    try:
                        meta, base, _ident = full_rebuild(cfg, sig_db, sig_wal)
                    except RuntimeError as e:
                        code = str(e)
                        C.log('abort', stage='fallback', code=code)
                        record_failure(cfg, 'fallback', code)
                        rc = int(code.split('_')[-1]) if code.startswith('S02_RC_') else C.EXIT['SNAPSHOT_UNSTABLE']
                        print(json.dumps({'ok': False, 'stage': 'fallback', 'code': code}, ensure_ascii=False))
                        return rc
                    meta['fallback'] = True
                    meta['fallback_reason'] = why or 'sanity'
                    meta['sanity'] = chk
                else:
                    meta = {'mode': 'incremental', 'wal_apply': res, 'sanity': chk}
                    base['wal_offset'] = res.get('next_offset') or base.get('wal_offset', 32)
                    base['wal_salt'] = (res.get('header') or {}).get('salt')
                    base['wal_sig'] = sig_wal
                    base['db_pages'] = res.get('page_count') or base.get('db_pages', 0)
            else:
                meta = {'mode': 'noop'}

            state['baseline'] = base
            state['last'] = {'at': C.now(), 'mode': meta.get('mode'), 'note': note}
            C.save_state(cfg, state)

            con = s03_ledger.connect(cfg, init=True)
            gi = C.p_work(cfg, 'plain', cfg['live']['group_info'])
            m = s04_extract.extract_messages(cfg, plain, cfg['group_id'], con)
            b = s04_extract.extract_bulletin(cfg, gi, cfg['group_id'], con)
            total = con.execute('select count(*) from messages where conv=? and deleted=0',
                                (cfg['group_id'],)).fetchone()[0]
            edits = con.execute('select count(*) from messages where conv=? and edited_at is not null',
                                (cfg['group_id'],)).fetchone()[0]
            stats = {'messages': m, 'bulletin': b, 'total': total, 'edits': edits,
                     'mode': meta.get('mode'), 'wal': meta.get('wal_apply')}
            con.execute('insert into sync_runs(started_at,finished_at,status,group_id,mode,snapshot_json,stats_json,detail) '
                        'values(?,?,?,?,?,?,?,?)',
                        (start, C.now(), 'ok', cfg['group_id'], meta.get('mode'),
                         json.dumps({'baseline': base, 'sig_db': sig_db, 'sig_wal': sig_wal}, ensure_ascii=False),
                         json.dumps(stats, ensure_ascii=False), note))
            mail = None
            if m.get('inserted'):
                try:
                    rows = [dict(x) for x in con.execute(
                        'select iso,uin,text from messages where conv=? and deleted=0 and inserted_at>=? '
                        'order by ts desc limit 10', (cfg['group_id'], start))]
                    gname = ''
                    gj = os.path.join(C.p_work(cfg, 'groups.json'))
                    if os.path.exists(gj):
                        for g in json.load(open(gj, encoding='utf-8')):
                            if int(g.get('conv')) == int(cfg['group_id']):
                                gname = g.get('name') or ''
                                break
                    mail = alert_mod.notify_new(cfg, gname, rows, m['inserted'])
                except Exception as e:
                    mail = 'notify_error:%s' % str(e)[:80]
            con.commit(); con.close()
            C.log('run_ok', **{k: v for k, v in stats.items() if k != 'wal'}, notify=mail)
            try:
                al = alert_mod.raise_alerts(cfg, source='run')
            except Exception as e:
                al = {'raised': 'error:%s' % str(e)[:80]}
            print(json.dumps({'ok': True, **stats, 'alert': al.get('raised')}, ensure_ascii=False))
            return C.EXIT['OK']
    except BlockingIOError:
        C.log('abort', stage='lock', reason='already_running')
        print(json.dumps({'ok': False, 'stage': 'lock', 'code': 'LOCKED'}, ensure_ascii=False))
        return C.EXIT['LOCKED']
    except Exception as e:
        detail = traceback.format_exc()
        C.log('abort', stage='exception', error=str(e))
        try:
            con = s03_ledger.connect(cfg, init=True)
            con.execute('insert into failures(at,stage,code,detail) values(?,?,?,?)',
                        (C.now(), 'run_sync', type(e).__name__, detail[-2000:]))
            con.commit(); con.close()
        except Exception:
            pass
        try:
            alert_mod.raise_alerts(cfg, source='run_exception')
        except Exception:
            pass
        print(json.dumps({'ok': False, 'stage': 'exception', 'error': str(e)}, ensure_ascii=False))
        return 1

if __name__ == '__main__':
    raise SystemExit(main(sys.argv[1:]))
