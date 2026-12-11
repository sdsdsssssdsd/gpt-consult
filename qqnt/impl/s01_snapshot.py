# -*- coding: utf-8 -*-
"""S01 快照：把活库三件套复制到工作区，并证明复制期间源文件未变。"""
from __future__ import annotations
import os, shutil, struct, json, time
import common as C

def wal_salt(path):
    if not os.path.exists(path):
        return None
    with open(path, 'rb') as f:
        head = f.read(32)
    if len(head) < 32:
        return None
    # WAL 头除 magic 外均为大端；用小端读会把 3007000 读成 417475840
    magic, ver, psize, ckpt, s1, s2 = struct.unpack('>IIIIII', head[:24])
    return {'magic': hex(magic), 'version': ver, 'page_size': psize, 'ckpt': ckpt,
            'salt': [hex(s1), hex(s2)]}

def stat_sig(path):
    st = os.stat(path)
    return (st.st_size, st.st_mtime_ns)

def snapshot(cfg, force=False, tries=3):
    """复制活库并证明拿到的是**一致的**快照。

    判据只看主库与 group_info 主库：WAL/SHM 由 QQ 持续追加，把它们也纳入
    "不许变"会让每次快照都判不稳定（实测 QQ 前台时 -wal 每秒都在长）。
    WAL 的正确性交给帧级 HMAC 闸门（s05），不靠 mtime 静止这种假条件。
    """
    C.log('stage', name='snapshot_start')
    live = cfg['live']
    src_dir = live['dir']
    dst_dir = C.p_work(cfg, 'snapshot')
    os.makedirs(dst_dir, exist_ok=True)
    mains = [live['db'], live['group_info']]
    sidecars = [live['db'] + '-wal', live['db'] + '-shm', live['group_info'] + '-wal']

    def sigs(names):
        out = {}
        for n in names:
            p = os.path.join(src_dir, n)
            if os.path.exists(p):
                out[n] = stat_sig(p)
        return out

    before = sigs(mains)
    if not before.get(live['db']):
        raise FileNotFoundError(os.path.join(src_dir, live['db']))

    last = None
    for attempt in range(1, tries + 1):
        for n in mains:
            shutil.copyfile(os.path.join(src_dir, n), os.path.join(dst_dir, n))
        after = sigs(mains)
        changed = [n for n in mains if before.get(n) != after.get(n)]
        # 头 4KB 也必须一致：mtime 可能被 touch 而不改内容，头哈希能戳破这种假稳定
        for n in mains:
            sp = os.path.join(src_dir, n)
            dp = os.path.join(dst_dir, n)
            if os.path.exists(dp) and os.path.exists(sp):
                if C.sha256_file(sp, 4096) != C.sha256_file(dp, 4096):
                    changed.append(n + ':head')
        last = {'attempt': attempt, 'changed': sorted(set(changed)), 'sig': after}
        if not last['changed']:
            break
        before = after
        time.sleep(1.0)

    # 主库确认静止后再取边车：WAL 允许在复制期间增长（帧级校验兜底）
    for n in sidecars:
        sp = os.path.join(src_dir, n)
        dp = os.path.join(dst_dir, n)
        if os.path.exists(sp):
            shutil.copyfile(sp, dp)
        elif os.path.exists(dp):
            os.remove(dp)

    ident = {
        'taken_at': C.now(),
        'src_dir': src_dir,
        'files': {},
        'stable': not last['changed'],
        'attempts': last['attempt'],
    }
    for n in mains + sidecars:
        dp = os.path.join(dst_dir, n)
        if os.path.exists(dp):
            st = os.stat(dp)
            ident['files'][n] = {'bytes': st.st_size, 'mtime_ns': st.st_mtime_ns,
                                 'sha256_head': C.sha256_file(dp, 4096)}
    ident['wal'] = wal_salt(os.path.join(dst_dir, live['db'] + '-wal'))
    ident['db_sha256'] = C.sha256_file(os.path.join(dst_dir, live['db']))
    with open(os.path.join(dst_dir, 'identity.json'), 'w', encoding='utf-8') as f:
        json.dump(ident, f, ensure_ascii=False, indent=1)
    return ident

def main():
    cfg = C.load_cfg()
    ident = snapshot(cfg)
    C.log('snapshot', stable=ident['stable'], attempts=ident['attempts'],
          bytes=ident['files'].get(cfg['live']['db'], {}).get('bytes'))
    print(json.dumps({'stable': ident['stable'], 'attempts': ident['attempts'],
                      'db_bytes': ident['files'].get(cfg['live']['db'], {}).get('bytes'),
                      'wal': ident['wal']}, ensure_ascii=False))
    return C.EXIT['OK'] if ident['stable'] else C.EXIT['SNAPSHOT_UNSTABLE']

if __name__ == '__main__':
    raise SystemExit(main())
