# -*- coding: utf-8 -*-
"""磁盘闸门：盘不够时必须在解密前退出，而不是写半个库再崩。"""
import os, sys, json
HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.dirname(HERE)
sys.path.insert(0, os.path.join(ROOT, 'impl'))
import run_sync as R, common as C

def main():
    db = 3_892_315_136
    low = R.check_disk(db, C.WS, free=1_000_000_000)     # 1 GB，明显不够
    ok = R.check_disk(db, C.WS, free=20_000_000_000)     # 20 GB，够
    print(json.dumps({'low': low['code'], 'low_need': low['need'], 'ok': ok['ok']}, ensure_ascii=False))
    return 0 if (low['code'] == 'DISK_FULL' and ok['ok'] and low['need'] == db * 2 + (512 << 20)) else 1

if __name__ == '__main__':
    raise SystemExit(main())
