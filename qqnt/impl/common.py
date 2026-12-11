# -*- coding: utf-8 -*-
"""公共设施：配置、路径、锁、日志、退出码。"""
from __future__ import annotations
import json, os, sys, time, datetime, hashlib, msvcrt

EXIT = {
    'OK': 0,
    'LOCKED': 10,          # 已有实例在跑
    'NO_DB': 20,           # 源库不存在
    'SNAPSHOT_UNSTABLE': 21,
    'DISK_FULL': 22,       # 工作盘放不下一次全量解密
    'WATCHDOG': 24,        # 卡死看门狗（进程级超时）
    'KEY_NOT_FOUND': 30,
    'KEY_VERIFY_FAIL': 31,
    'DECRYPT_FAIL': 40,
    'SCHEMA_FAIL': 50,
    'EXTRACT_FAIL': 60,
    'BROKEN_PIPE': 70,
}

ROOT = os.path.dirname(os.path.abspath(__file__))
WS = os.path.dirname(ROOT)

def disk_free(path):
    """返回 path 所在卷的剩余字节；路径还不存在时向上找到最近的已存在目录。"""
    import shutil
    p = os.path.abspath(path)
    while p and not os.path.exists(p):
        p = os.path.dirname(p)
    return shutil.disk_usage(p).free

def load_cfg():
    with open(os.path.join(ROOT, 'config.json'), 'r', encoding='utf-8') as f:
        c = json.load(f)
    c['_root'] = ROOT
    c['_ws'] = WS
    return c

def p_work(cfg, *parts):
    base = os.path.join(WS, cfg['work'])
    os.makedirs(base, exist_ok=True)
    return os.path.join(base, *parts)

def p_ledger(cfg):
    path = os.path.join(WS, cfg['ledger'])
    os.makedirs(os.path.dirname(path), exist_ok=True)
    return path

def now():
    return datetime.datetime.now().astimezone().isoformat(timespec='seconds')

def log(event, **kw):
    rec = {'ts': now(), 'event': event, **kw}
    day = datetime.datetime.now().strftime('%Y%m%d')
    path = os.path.join(ROOT, 'logs', f'run-{day}.jsonl')
    with open(path, 'a', encoding='utf-8') as f:
        f.write(json.dumps(rec, ensure_ascii=False) + '\n')
    return rec

class Lock:
    """单实例锁：独占打开 lock 文件并锁住首字节。"""
    def __init__(self, path):
        self.path = path
        self.fh = None
    def __enter__(self):
        self.fh = open(self.path, 'a+b')
        try:
            msvcrt.locking(self.fh.fileno(), msvcrt.LK_NBLCK, 1)
        except OSError:
            self.fh.close(); self.fh = None
            raise BlockingIOError('lock held')
        return self
    def __exit__(self, *a):
        try:
            self.fh.seek(0)
            msvcrt.locking(self.fh.fileno(), msvcrt.LK_UNLCK, 1)
        finally:
            self.fh.close()

def sha256_file(path, limit=None):
    h = hashlib.sha256()
    with open(path, 'rb') as f:
        left = limit
        while True:
            n = 1 << 20 if left is None else min(1 << 20, left)
            if n <= 0: break
            b = f.read(n)
            if not b: break
            h.update(b)
            if left is not None: left -= len(b)
    return h.hexdigest()

def state_path(cfg):
    return p_work(cfg, 'state.json')

def load_state(cfg):
    import os, json
    p = state_path(cfg)
    if not os.path.exists(p):
        return {}
    try:
        with open(p, 'r', encoding='utf-8') as f:
            return json.load(f)
    except ValueError:
        return {}

def save_state(cfg, state):
    import json
    p = state_path(cfg)
    tmp = p + '.tmp'
    with open(tmp, 'w', encoding='utf-8') as f:
        json.dump(state, f, ensure_ascii=False, indent=1)
    os.replace(tmp, p)

def file_sig_sampled(path, samples=32, block=4096):
    """内容签名：字节数 + 首块 + 分散采样块 + 末块。

    为什么不看 mtime：QQ 的 checkpoint 会周期性 touch 主库，mtime 每次变而内容常常没变；
    按 mtime 判定会把每一轮都推成「全量重解」（实测连续 6 轮全部 full，白烧 40 秒/轮）。
    为什么仍然采样而不是只看首块：checkpoint 可能改掉中段页而不动第 1 页。
    """
    import os, hashlib
    if not os.path.exists(path):
        return None
    st = os.stat(path)
    if st.st_size == 0:
        return {'bytes': 0, 'hash': hashlib.sha256(b'').hexdigest(), 'samples': 0}
    h = hashlib.sha256()
    n = max(1, st.st_size // block)
    picks = {0, n - 1}
    for i in range(samples):
        picks.add(min(n - 1, int((i + 0.5) * n / samples)))
    with open(path, 'rb') as f:
        for pg in sorted(picks):
            f.seek(pg * block)
            h.update(f.read(block))
    return {'bytes': st.st_size, 'hash': h.hexdigest(), 'samples': len(picks)}


def file_sig(path, head=4096):
    """轻量身份：字节数 + mtime_ns + 头部哈希。比全库 sha256 便宜三个数量级。"""
    import os
    if not os.path.exists(path):
        return None
    st = os.stat(path)
    return {'bytes': st.st_size, 'mtime_ns': st.st_mtime_ns, 'head': sha256_file(path, head)}
