# -*- coding: utf-8 -*-
"""真数据增量回放测试：用 group_info.db（28 MB）+ 它自己的 WAL。

为什么选它：真 SQLCipher 库、页布局与主库一致、体积小到可以反复跑。
判据：回放后 sqlite 能打开、行数与回放前一致或更多、不再报 malformed。
"""
import os, sys, shutil, sqlite3, tempfile
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, 'impl'))
sys.path.insert(0, os.path.join(ROOT, 'tools', 'ntqq-db-toolkit'))
import ntqq_sqlcipher as S
import s05_wal as W
import scan_key_memory as K

SNAP = os.path.join(ROOT, '_local', 'impl_work', 'snapshot')
P = S.Params('sha1')

def decrypt_whole(src, dst, key):
    with open(src, 'rb') as f:
        f.seek(P.ext_header)
        body = f.read()
    total = len(body) // P.page_size
    with open(dst, 'wb') as w:
        for pgno in range(1, total + 1):
            raw = body[(pgno - 1) * P.page_size: pgno * P.page_size]
            dec = S.decrypt_page(raw, pgno, key, P)
            if pgno == 1:
                page = (b'SQLite format 3\x00' + dec)
            else:
                page = dec + b'\x00' * (P.page_size - len(dec))
            w.write(page[:P.page_size].ljust(P.page_size, b'\x00'))
    return total

def main():
    db = os.path.join(SNAP, 'group_info.db')
    wal = db + '-wal'
    if not os.path.exists(db):
        print('SKIP no snapshot'); return 0
    p1 = S.read_page1(db, P)
    f = K.Finder(db, P)
    passphrase = key = None
    for pid, _ in K.list_processes('QQ'):
        f.scan_process(pid, 'QQ')
    for kind, cand, k, where in f.hits:
        ok, ek = S.verify_passphrase(p1, cand, P)
        if ok:
            passphrase, key = cand, ek; break
    if not key:
        print('SKIP no key'); return 0
    salt = p1[:16]
    tmp = tempfile.mkdtemp(prefix='gi_wal_')
    try:
        target = os.path.join(tmp, 'group_info.db')
        pages = decrypt_whole(db, target, key)
        con = sqlite3.connect('file:' + target + '?mode=ro', uri=True)
        before = con.execute('select count(*) from group_list').fetchone()[0]
        con.close()
        res = W.apply_wal(target, wal, key, P, 0, salt=salt)
        con = sqlite3.connect('file:' + target + '?mode=ro', uri=True)
        after = con.execute('select count(*) from group_list').fetchone()[0]
        nbul = con.execute('select count(*) from group_bulletin').fetchone()[0]
        con.close()
        ok = (after >= before and res['applied'] >= 0 and nbul >= 1)
        print((('PASS' if ok else 'FAIL') + ' pages=%s frames=%s applied=%s before=%s after=%s bulletins=%s')
              % (pages, res.get('frames_total'), res.get('applied'), before, after, nbul))
        return 0 if ok else 1
    finally:
        shutil.rmtree(tmp, ignore_errors=True)

if __name__ == '__main__':
    raise SystemExit(main())
