# -*- coding: utf-8 -*-
"""S02 解密：内存取口令 → page-1 验签 → 整库解密 → 抽样页验签。"""
from __future__ import annotations
import os, sys, json, time, hashlib
import common as C

sys.path.insert(0, os.path.join(C.WS, 'tools', 'ntqq-db-toolkit'))
import ntqq_sqlcipher as S  # noqa: E402
import scan_key_memory as K  # noqa: E402

def qq_pids():
    """QQ 进程列表；QQ 没开时取不到密钥，任务应安静跳过而不是记一条失败。"""
    try:
        return [pid for pid, _ in K.list_processes('QQ')]
    except Exception:
        return []


def find_passphrase(cfg, db_path, p):
    f = K.Finder(db_path, p)
    pids = [pid for pid, _ in K.list_processes('QQ')]
    if not pids:
        return None, None, []
    for pid in pids:
        # 逐进程留痕：11:10 那次卡死没有阶段日志，无法指认卡在哪个进程；
        # 现在卡住时最后一条 scan_pid 就是现场。
        C.log('stage', name='scan_pid', pid=pid)
        f.scan_process(pid, 'QQ')
    C.log('stage', name='scan_pids_done', count=len(pids), hits=len(f.hits))
    for kind, cand, key, where in f.hits:
        ok, ek = S.verify_passphrase(S.read_page1(db_path, p), cand, p)
        if ok:
            return cand, ek, pids
    return None, None, pids

def decrypt(in_path, out_path, key, p, progress_every=200000):
    with open(in_path, 'rb') as f:
        f.seek(p.ext_header)
        body = f.read()
    total = len(body) // p.page_size
    t0 = time.time()
    with open(out_path, 'wb') as w:
        for pgno in range(1, total + 1):
            raw = body[(pgno - 1) * p.page_size: pgno * p.page_size]
            dec = S.decrypt_page(raw, pgno, key, p)
            if pgno == 1:
                page = bytearray(b'SQLite format 3\x00' + dec)
                page += b'\x00' * (p.page_size - len(page))
                w.write(page)
            else:
                w.write(dec + b'\x00' * (p.page_size - len(dec)))
    return total, time.time() - t0

def verify_pages(path, key, p, n=7):
    size = os.path.getsize(path)
    total = size // p.page_size
    picks = sorted({1, 2, total // 3, total // 2, 2 * total // 3, total - 1, total})
    ok, bad = [], []
    with open(path, 'rb') as f:
        for pgno in picks:
            f.seek((pgno - 1) * p.page_size)
            raw = f.read(p.page_size)
            if len(raw) < p.page_size:
                bad.append({'page': pgno, 'why': 'short'}); continue
            dec = S.decrypt_page(raw, pgno, key, p)
            if dec == b'\x00' * len(dec):
                bad.append({'page': pgno, 'why': 'all-zero'}); continue
            ok.append(pgno)
    return {'picked': picks, 'ok': ok, 'bad': bad, 'pages': total}

def main():
    cfg = C.load_cfg()
    snap = C.p_work(cfg, 'snapshot')
    src = os.path.join(snap, cfg['live']['db'])
    dst_dir = C.p_work(cfg, 'plain'); os.makedirs(dst_dir, exist_ok=True)
    p = S.Params('sha1')
    C.log('stage', name='key_scan_start')
    passphrase, key, pids = find_passphrase(cfg, src, p)
    C.log('stage', name='key_scan_done', found=bool(passphrase), pids=pids)
    if passphrase is None:
        C.log('key_not_found', pids=pids)
        print(json.dumps({'ok': False, 'stage': 'key', 'pids': pids}, ensure_ascii=False))
        return C.EXIT['KEY_NOT_FOUND']
    out = os.path.join(dst_dir, cfg['live']['db'])
    C.log('stage', name='decrypt_start', path=out)
    total, secs = decrypt(src, out, key, p)
    v = verify_pages(out, key, p)
    gi_src = os.path.join(snap, cfg['live']['group_info'])
    gi_out = None
    if os.path.exists(gi_src):
        gi_out = os.path.join(dst_dir, cfg['live']['group_info'])
        p1 = S.read_page1(gi_src, p)
        ok, k2 = S.verify_passphrase(p1, passphrase, p)
        if ok:
            decrypt(gi_src, gi_out, k2, p)
    meta = {'ok': True, 'pages': total, 'seconds': round(secs, 2), 'pids': pids,
            'verify': v, 'plain': out, 'plain_bytes': os.path.getsize(out),
            'group_info_plain': gi_out, 'key_sha256_8': hashlib.sha256(key).hexdigest()[:8]}
    with open(os.path.join(dst_dir, 'decrypt.json'), 'w', encoding='utf-8') as f:
        json.dump(meta, f, ensure_ascii=False, indent=1)
    C.log('decrypt', pages=total, seconds=meta['seconds'], bad=len(v['bad']))
    print(json.dumps(meta, ensure_ascii=False))
    return C.EXIT['OK']

if __name__ == '__main__':
    raise SystemExit(main())
