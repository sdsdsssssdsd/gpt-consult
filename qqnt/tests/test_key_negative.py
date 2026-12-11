# -*- coding: utf-8 -*-
"""负面路径：错口令必须"判否"，而不是抛异常或误判通过。

为什么单独测：解密器默认信任调用方给的口令，一旦 verify 变成"总能过"，
全量解密会把整库写成垃圾页而验收仍然全绿——这类失效最难发现。
"""
import os, sys, json

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, os.path.join(ROOT, 'impl'))
sys.path.insert(0, os.path.join(ROOT, 'tools', 'ntqq-db-toolkit'))

import s02_decrypt as D
S = D.S   # ntqq_sqlcipher，Params / verify_passphrase / read_page1 都在这里
import common as C

def main():
    cfg = C.load_cfg()
    db = os.path.join(cfg['live']['dir'], 'group_info.db')   # 28 MB，读一页就够
    p = S.Params('sha1')
    p1 = S.read_page1(db, p)
    bad = [b'', b'x' * 16, b'not-the-key-1234', bytes(range(16))]
    results = []
    for cand in bad:
        ok, ek = S.verify_passphrase(p1, cand, p)
        results.append({'cand_len': len(cand), 'ok': bool(ok), 'key': ek is not None})
        if ok:
            print('FAIL 错口令被判通过:', cand[:8])
            return 1
    # 正确口令仍须通过（证明上面对的是"判否"而不是"永远判否"）
    pp, key, meta = D.find_passphrase(cfg, db, p)
    if not pp or not key:
        print('FAIL 取不到真实口令，负面测试无法对照', json.dumps(meta, ensure_ascii=False)[:200])
        return 1
    ok_real, _ = S.verify_passphrase(p1, pp, p)
    print(json.dumps({'bad': results, 'real_ok': bool(ok_real), 'key_prefix': key[:6].hex()}, ensure_ascii=False))
    return 0 if ok_real else 1

if __name__ == '__main__':
    raise SystemExit(main())
