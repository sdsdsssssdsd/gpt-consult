# -*- coding: utf-8 -*-
"""占锁若干秒，用于验证 run_sync 的单实例互斥。"""
import sys, time
import common as C
cfg = C.load_cfg()
secs = float(sys.argv[1]) if len(sys.argv) > 1 else 10
lock = C.p_work(cfg, 'run.lock')
with C.Lock(lock):
    print('HELD', secs, flush=True)
    time.sleep(secs)
print('RELEASED', flush=True)
