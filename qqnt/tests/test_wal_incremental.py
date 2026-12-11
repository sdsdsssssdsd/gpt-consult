# -*- coding: utf-8 -*-
"""增量回放的端到端夹具：自造一个小 SQLCipher 库 + 一条 WAL，验证「回放后读到新值」。

不碰真库，全部在临时目录；用来证明 s05_wal.apply_wal 的接线正确，
而不是靠「跑真库没报错」这种没有对照的推理。
"""
import os, sys, struct, sqlite3, tempfile, shutil, hashlib
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
sys.path.insert(0, os.path.join(ROOT, 'impl'))
sys.path.insert(0, os.path.join(ROOT, 'tools', 'ntqq-db-toolkit'))
import ntqq_sqlcipher as S
import s05_wal as W
import common as C

P = S.Params('sha1')
EXT = 1024

def build_plain(path, rows):
    if os.path.exists(path):
        os.remove(path)
    con = sqlite3.connect(path)
    con.execute('pragma page_size=4096')
    con.execute('create table t(x integer)')
    con.executemany('insert into t values(?)', [(r,) for r in rows])
    con.commit(); con.close()
    return open(path, 'rb').read()

def encrypt_db(plain_bytes, key, salt):
    pages = [plain_bytes[i:i + P.page_size] for i in range(0, len(plain_bytes), P.page_size)]
    out = bytearray(b'\x00' * EXT)
    for idx, pg in enumerate(pages, start=1):
        out += encrypt_page(pg, idx, key, salt)
    return bytes(out)

def encrypt_page(plain, pgno, key, salt):
    hk = S.derive_hmac_key(key, salt, P)
    iv = b'\x11' * 16
    if pgno == 1:
        ct = S._aes(key, iv, plain[16:P.data_end], True)
        raw = salt + ct + iv + S.page_hmac(hk, ct, iv, pgno, P)
    else:
        ct = S._aes(key, iv, plain[0:P.data_end], True)
        raw = ct + iv + S.page_hmac(hk, ct, iv, pgno, P)
    return raw + b'\x00' * (P.page_size - len(raw))

def build_wal(pages, key, salt):
    """pages: [(pgno, plaintext, dbsize)] → WAL 字节。校验和字段留零（我方以页 HMAC 为闸门）。"""
    out = bytearray(struct.pack('>IIIIII', 0x377f0682, 3007000, P.page_size, 1, salt_int(salt, 0), salt_int(salt, 1)))
    out += b'\x00' * 8
    for pgno, plain, dbsize in pages:
        enc = encrypt_page(plain, pgno, key, salt)
        out += struct.pack('>IIII', pgno, dbsize, salt_int(salt, 0), salt_int(salt, 1))
        out += b'\x00' * 8
        out += enc
    return bytes(out)

def salt_int(salt, i):
    return struct.unpack('>I', salt[i * 4:i * 4 + 4])[0]

def main():
    tmp = tempfile.mkdtemp(prefix='wal_fixture_')
    try:
        key = bytes(range(32))
        salt = hashlib.sha256(b'fixture-salt').digest()[:16]
        plain = build_plain(os.path.join(tmp, 'p.db'), [1, 2, 3])
        db_enc = os.path.join(tmp, 'enc.db')
        with open(db_enc, 'wb') as f:
            f.write(encrypt_db(plain, key, salt))
        # 解回明文作为回放目标（复用生产解密器，保证与真库同路径）
        target = os.path.join(tmp, 'target.db')
        with open(db_enc, 'rb') as f:
            body = f.read()[EXT:]
        with open(target, 'wb') as w:
            for i in range(0, len(body), P.page_size):
                pgno = i // P.page_size + 1
                raw = body[i:i + P.page_size]
                dec = S.decrypt_page(raw, pgno, key, P)
                if pgno == 1:
                    w.write((b'SQLite format 3\x00' + dec)[:P.page_size].ljust(P.page_size, b'\x00'))
                else:
                    w.write((dec + b'\x00' * (P.page_size - len(dec)))[:P.page_size])
        before = sqlite3.connect('file:' + target + '?mode=ro', uri=True).execute('select count(*), sum(x) from t').fetchone()

        # 造一次「事务提交」：改 t 的内容，携带新的第 2 页与新的 dbsize
        con = sqlite3.connect(target)
        con.execute('update t set x=99 where x=3')
        con.commit(); con.close()
        new_plain = open(target, 'rb').read()
        pages_total = len(new_plain) // P.page_size
        pg2 = new_plain[P.page_size:2 * P.page_size]
        # 目标库已在上面被改动，先还原成旧内容再回放，才能证明「是 WAL 带来的变化」
        old_plain = plain[:P.page_size * pages_total] if len(plain) >= P.page_size * pages_total else plain
        with open(target, 'wb') as w:
            w.write(old_plain.ljust(P.page_size * pages_total, b'\x00'))
        wal = build_wal([(2, pg2, pages_total)], key, salt)
        wal_path = os.path.join(tmp, 'target.db-wal')
        with open(wal_path, 'wb') as f:
            f.write(wal)

        res = W.apply_wal(target, wal_path, key, P, 0, salt=salt)
        after = sqlite3.connect('file:' + target + '?mode=ro', uri=True).execute('select count(*), sum(x) from t').fetchone()
        ok = (res['applied'] == 1 and after == (3, 99 + 1 + 2))
        print((('PASS' if ok else 'FAIL') + ' before=%s after=%s applied=%s frames=%s')
              % (before, after, res.get('applied'), res.get('frames_total')))
        return 0 if ok else 1
    finally:
        shutil.rmtree(tmp, ignore_errors=True)

if __name__ == '__main__':
    raise SystemExit(main())
