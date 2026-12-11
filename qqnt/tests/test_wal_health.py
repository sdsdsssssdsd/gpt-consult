# -*- coding: utf-8 -*-
"""增量可信闸门：没密钥 / 有坏帧都必须回落全量。"""
import os, sys, json
HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.dirname(HERE)
sys.path.insert(0, os.path.join(ROOT, 'impl'))
import run_sync as R

def main():
    cases = [
        (None, {'stopped_bad': 0}, False, 'key_missing'),
        (b'k', {'stopped_bad': 2}, False, 'frame_hmac_mismatch'),
        (b'k', {'stopped_bad': 0}, True, ''),
        (b'k', {}, True, ''),
    ]
    bad = []
    for key, res, want_ok, want_why in cases:
        ok, why = R.wal_health(key, res)
        if (ok, why) != (want_ok, want_why):
            bad.append({'key': bool(key), 'res': res, 'got': [ok, why], 'want': [want_ok, want_why]})
    print(json.dumps({'cases': len(cases), 'bad': bad}, ensure_ascii=False))
    return 0 if not bad else 1

if __name__ == '__main__':
    raise SystemExit(main())
