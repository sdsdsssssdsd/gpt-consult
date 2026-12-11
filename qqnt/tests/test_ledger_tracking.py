# -*- coding: utf-8 -*-
"""台账追踪的夹具测试：编辑与撤回是代码里最容易「看着写了、其实没跑过」的两条分支。

真库是只读的，不能为了测试去改 QQ 消息；所以造一个同 schema 的小库
(group_msg_table 的数字列名原样保留)，只验「读 → 比对 → 写回」这条逻辑。
"""
import os, sys, sqlite3, shutil, tempfile, struct
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, 'impl'))
sys.path.insert(0, os.path.join(ROOT, 'tools', 'ntqq-db-toolkit'))
import common as C
import s03_ledger
import s04_extract

GID = 491059981

def pb_text(s):
    """最小 protobuf：field 1, wiretype 2（length-delimited）。"""
    b = s.encode('utf-8')
    return b'\x0a' + bytes([len(b)]) + b

def build_fixture(path, rows):
    if os.path.exists(path):
        os.remove(path)
    con = sqlite3.connect(path)
    con.execute('create table group_msg_table("40001" integer, "40027" integer, "40033" integer, '
                '"40050" integer, "40020" text, "40800" blob)')
    for msg_id, text, ts in rows:
        con.execute('insert into group_msg_table values(?,?,?,?,?,?)',
                    (msg_id, GID, 1159217956, ts, 'u_test', pb_text(text)))
    con.commit(); con.close()

def counts(con):
    r = con.execute('select count(*), sum(deleted), sum(case when edited_at is not null then 1 else 0 end) '
                    'from messages where conv=?', (GID,)).fetchone()
    return int(r[0]), int(r[1] or 0), int(r[2] or 0)

def main():
    tmp = tempfile.mkdtemp(prefix='ledger_track_')
    try:
        plain = os.path.join(tmp, 'plain.db')
        cfg = {'ledger': '_local/_tmp_track/ledger.db', 'work': '_local/_tmp_track',
               'live': {'db': 'plain.db', 'group_info': 'group_info.db'}, 'group_id': GID}
        led = os.path.join(C.WS, cfg['ledger'])
        os.makedirs(os.path.dirname(led), exist_ok=True)
        if os.path.exists(led):
            os.remove(led)
        con = s03_ledger.connect(cfg, init=True)

        # 1) 首轮：三条入库
        build_fixture(plain, [(101, '甲', 1700000000), (102, '乙', 1700000060), (103, '丙', 1700000120)])
        m1 = s04_extract.extract_messages(cfg, plain, GID, con)
        c1 = counts(con)

        # 2) 改一条文本 → 应判 edited，且 edited_at 落值
        build_fixture(plain, [(101, '甲（已编辑）', 1700000000), (102, '乙', 1700000060), (103, '丙', 1700000120)])
        m2 = s04_extract.extract_messages(cfg, plain, GID, con)
        c2 = counts(con)
        t2 = con.execute('select text from messages where conv=? and msg_id=101', (GID,)).fetchone()[0]

        # 3) 抽掉一条 → 应判 deleted，行不消失
        build_fixture(plain, [(101, '甲（已编辑）', 1700000000), (102, '乙', 1700000060)])
        m3 = s04_extract.extract_messages(cfg, plain, GID, con)
        c3 = counts(con)

        # 4) 再跑一次不变 → 应全 unchanged、不再新增 edited
        m4 = s04_extract.extract_messages(cfg, plain, GID, con)
        c4 = counts(con)

        ok = (m1['inserted'] == 3 and c1 == (3, 0, 0)
              and m2['edited'] == 1 and c2[2] == 1 and '已编辑' in t2
              and m3['deleted'] == 1 and c3 == (3, 1, 1)
              and m4['inserted'] == 0 and m4['edited'] == 0 and c4 == (3, 1, 1))
        print(('PASS' if ok else 'FAIL') +
              ' first=%s/%s edit=%s/%s text_ok=%s del=%s/%s stable=%s/%s'
              % (m1, c1, m2['edited'], c2, '已编辑' in t2, m3['deleted'], c3, m4, c4))
        con.close()
        return 0 if ok else 1
    finally:
        shutil.rmtree(tmp, ignore_errors=True)
        shutil.rmtree(os.path.join(C.WS, '_local', '_tmp_track'), ignore_errors=True)

if __name__ == '__main__':
    raise SystemExit(main())
