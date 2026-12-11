# -*- coding: utf-8 -*-
"""台账可重建：删掉 ledger，能否仅凭明文库恢复出一模一样的 583 行。

这条是灾难恢复的底线。台账不是原始数据，是派生物；如果它只能靠历史累积，
那么一次误删就得重解 3.9 GB。这里在临时路径建一份空台账，从明文库重新提取，
再与生产台账逐条比 (msg_id, sha256) 集合。
"""
import os, sys, json, hashlib, sqlite3

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, 'impl'))
import common as C
import s03_ledger, s04_extract


def pairs(path, conv):
    con = sqlite3.connect(path)
    rows = con.execute('select msg_id, sha256 from messages where conv=? order by msg_id', (conv,)).fetchall()
    n = con.execute('select count(*) from bulletins where conv=?', (conv,)).fetchone()[0]
    con.close()
    return rows, n


def main():
    cfg = C.load_cfg()
    conv = cfg['group_id']
    prod = C.p_ledger(cfg)
    tmp_rel = '_local/impl_work/ledger_rebuild_test.db'
    tmp = os.path.join(C.WS, tmp_rel)
    if os.path.exists(tmp):
        os.remove(tmp)
    cfg2 = json.loads(json.dumps(cfg))
    cfg2['ledger'] = tmp_rel
    plain = C.p_work(cfg, 'plain', cfg['live']['db'])
    gi = C.p_work(cfg, 'plain', cfg['live']['group_info'])
    con = s03_ledger.connect(cfg2, init=True)
    m = s04_extract.extract_messages(cfg2, plain, conv, con)
    b = s04_extract.extract_bulletin(cfg2, gi, conv, con)
    rebuilt_total = con.execute('select count(*) from messages where conv=?', (conv,)).fetchone()[0]
    con.commit(); con.close()

    a, na = pairs(prod, conv)
    c, nc = pairs(tmp, conv)
    same = a == c
    digest = hashlib.sha256(json.dumps(c, ensure_ascii=False).encode('utf-8')).hexdigest()[:16]
    ok = (m.get('inserted') == 583 and rebuilt_total == 583 and b.get('chars') == 559
          and len(c) == len(a) == 583 and same and na == nc == 1)
    print(('PASS' if ok else 'FAIL') + ' ' + json.dumps(
        {'inserted': m.get('inserted'), 'rebuilt': rebuilt_total, 'prod': len(a),
         'same_pairs': same, 'bulletins': [na, nc], 'bul_chars': b.get('chars'),
         'digest': digest}, ensure_ascii=False))
    os.remove(tmp)
    return 0 if ok else 1


if __name__ == '__main__':
    raise SystemExit(main())
