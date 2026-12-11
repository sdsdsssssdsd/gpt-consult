# -*- coding: utf-8 -*-
"""S05 WAL 增量回放：以「页 HMAC」为唯一完整性闸门，把 WAL 帧并回明文库。

为什么不校验 WAL 自己的 checksum：SQLite 的 WAL 帧校验和按写入方 CPU 原生字节序计算，
同一文件里「数值字段大端、校验和字小端」混排；本机实测标准算法对既有 118 帧全部不匹配，
而页 HMAC（SQLCipher 自带、与 pgno 绑定）对 118 帧全部通过。HMAC 比 checksum 更强：
它同时证明「这一页确实由持有密钥的进程写出」，校验和只证明「没被随机改坏」。

盐不匹配的帧不是错误：一次 checkpoint 之后 WAL 会换盐，旧世代帧还躺在文件头部，
它们的内容早已 checkpoint 进主库。跳过（stale）而不是中断，中断会白白丢掉后面真正的新帧。
"""
from __future__ import annotations
import os, struct
import common as C
import sys
sys.path.insert(0, os.path.join(C.WS, 'tools', 'ntqq-db-toolkit'))
import ntqq_sqlcipher as S

STRIDE_EXTRA = 24

def read_frames(wal_bytes, gen_salt, page_size, hmac_key, p, start_offset=0):
    """从 start_offset 起逐帧扫描。

    - 盐不匹配 -> stale（旧世代，跳过继续）
    - 页 HMAC 失败 -> bad（半写帧，立即停；其后内容不可信）
    返回 (frames, stats)，stats['next_offset'] 是安全续跑位置。
    """
    frames = []
    stale = bad = scanned = 0
    off = 32 if start_offset < 32 else start_offset
    stride = STRIDE_EXTRA + page_size
    while off + stride <= len(wal_bytes):
        scanned += 1
        pgno = struct.unpack('>I', wal_bytes[off:off + 4])[0]
        dbsize = struct.unpack('>I', wal_bytes[off + 4:off + 8])[0]
        s = struct.unpack('>II', wal_bytes[off + 8:off + 16])
        raw = wal_bytes[off + 24:off + 24 + page_size]
        if s != tuple(gen_salt):
            stale += 1
            off += stride
            continue
        # 第 1 页的密文从第 16 字节起步：前 16 字节是 SQLCipher 的 salt（明文存放），
        # 不参与 HMAC；照抄非首页的切片会把 salt 当密文算，必失败（实测 117/118 就卡这一帧）。
        if pgno == 1:
            ct = raw[16:p.data_end]
        else:
            ct = raw[:p.data_end]
        iv = raw[p.data_end:p.data_end + 16]
        stored = raw[p.data_end + 16:p.data_end + 16 + p.hmac_size]
        if not S._hmac.compare_digest(S.page_hmac(hmac_key, ct, iv, pgno, p), stored):
            bad += 1
            break
        frames.append({'pgno': pgno, 'dbsize': dbsize, 'raw': raw, 'off': off})
        off += stride
    return frames, {'scanned': scanned, 'stale': stale, 'stopped_bad': bad,
                    'next_offset': off, 'bytes_total': len(wal_bytes)}

def apply_frames(db_path, frames, key, p, salt):
    """把帧解密后写回明文库；dbsize 非零表示一次提交，用最后一次提交定页数。"""
    applied, last_dbsize = 0, 0
    with open(db_path, 'r+b') as f:
        for fr in frames:
            pgno = fr['pgno']
            dec = S.decrypt_page(fr['raw'], pgno, key, p)
            if pgno == 1:
                page = b'SQLite format 3\x00' + dec
                page = page + b'\x00' * (p.page_size - len(page))
            else:
                page = dec + b'\x00' * (p.page_size - len(dec))
            f.seek((pgno - 1) * p.page_size)
            f.write(page)
            applied += 1
            if fr['dbsize']:
                last_dbsize = fr['dbsize']
        if last_dbsize:
            f.seek(28)
            f.write(struct.pack('>I', last_dbsize))
    return {'applied': applied, 'page_count': last_dbsize}

def wal_header(wal_bytes):
    if len(wal_bytes) < 32:
        return None
    magic, ver, ps, ck, s1, s2 = struct.unpack('>IIIIII', wal_bytes[:24])
    return {'magic': hex(magic), 'version': ver, 'page_size': ps,
            'ckpt': ck, 'salt': [s1, s2]}

def apply_wal(db_path, wal_path, key, p, start_offset=0, salt=None):
    """对明文库做一次增量回放。start_offset 为已应用到的 WAL 字节偏移。"""
    if not os.path.exists(wal_path):
        return {'ok': True, 'applied': 0, 'reason': 'no_wal', 'next_offset': start_offset}
    wal = open(wal_path, 'rb').read()
    hdr = wal_header(wal)
    if not hdr:
        return {'ok': True, 'applied': 0, 'reason': 'short_wal', 'next_offset': start_offset}
    if salt is None:
        p1 = S.read_page1(db_path, p)
        salt = p1[:16]
    hmac_key = S.derive_hmac_key(key, salt, p)
    frames, stats = read_frames(wal, hdr['salt'], hdr['page_size'], hmac_key, p, start_offset)
    res = apply_frames(db_path, frames, key, p, hdr['salt'])
    return {'ok': True, 'header': hdr, 'frames_total': stats['scanned'],
            'applied': res['applied'], 'page_count': res['page_count'],
            'stale': stats['stale'], 'stopped_bad': stats['stopped_bad'],
            'next_offset': stats['next_offset'], 'wal_bytes': len(wal)}
