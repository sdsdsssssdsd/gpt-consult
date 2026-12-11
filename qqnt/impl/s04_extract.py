# -*- coding: utf-8 -*-
"""S04 提取：群消息 + 群公告，幂等写入台账。"""
from __future__ import annotations
import os, re, json, sqlite3, hashlib
import common as C

def read_varint(b, i):
    r = 0; s = 0
    while i < len(b):
        x = b[i]; i += 1
        r |= (x & 0x7f) << s; s += 7
        if not x & 0x80:
            break
    return r, i

def walk_strings(b, out, depth=0):
    """消息体递归取可读串（与 _local/dump_msgs.py 同源）。"""
    i = 0
    while i < len(b) and depth < 8:
        try:
            key, i = read_varint(b, i)
        except Exception:
            return
        wt = key & 7
        if wt == 0:
            try: _, i = read_varint(b, i)
            except Exception: return
        elif wt == 1: i += 8
        elif wt == 5: i += 4
        elif wt == 2:
            try:
                ln, i = read_varint(b, i)
            except Exception:
                return
            seg = b[i:i + ln]; i += ln
            try:
                s = seg.decode('utf-8')
                if len(s) >= 2 and sum(1 for c in s if c.isprintable() or c in '\n\t') > 0.92 * len(s):
                    out.append(s); continue
            except UnicodeDecodeError:
                pass
            walk_strings(seg, out, depth + 1)
        else:
            return

def walk_announce(b, out, path='', depth=0):
    """公告体递归取含中文的可读段（与 _local/parse_bulletin.py 同源）。"""
    i = 0
    while i < len(b):
        try:
            key, i = read_varint(b, i)
        except Exception:
            return out
        fn = key >> 3; wt = key & 7
        if wt == 0:
            _, i = read_varint(b, i)
        elif wt == 1: i += 8
        elif wt == 5: i += 4
        elif wt == 2:
            ln, i = read_varint(b, i)
            seg = b[i:i + ln]; i += ln
            try:
                s = seg.decode('utf-8')
                printable = sum(1 for ch in s if ch.isprintable() or ch in '\n\r\t')
                if len(s) >= 4 and printable / max(1, len(s)) > 0.9 and re.search(r'[\u4e00-\u9fff]', s):
                    out.append((path + '/' + str(fn), s))
                else:
                    walk_announce(seg, out, path + '/' + str(fn), depth + 1)
            except UnicodeDecodeError:
                walk_announce(seg, out, path + '/' + str(fn), depth + 1)
        else:
            return out
    return out

def extract_messages(cfg, plain_db, gid, con):
    import datetime, hashlib
    src = sqlite3.connect('file:' + plain_db + '?mode=ro', uri=True)
    rows = src.execute(
        'select [40001],[40050],[40033],[40800],[40020] from group_msg_table where [40027]=? order by [40050]',
        (gid,)).fetchall()
    src.close()
    inserted = edited = unchanged = 0
    cur = con.cursor()
    seen = set()
    for msg_id, ts, uin, body, uid in rows:
        out = []
        walk_strings(body or b'', out)
        text = ' | '.join(dict.fromkeys([s for s in out if s.strip()]))
        iso = datetime.datetime.fromtimestamp(ts or 0).isoformat()
        sha = hashlib.sha256(text.encode('utf-8')).hexdigest()
        seen.add(msg_id)
        old = cur.execute('select sha256 from messages where conv=? and msg_id=?',
                          (gid, msg_id)).fetchone()
        now = C.now()
        if old is None:
            cur.execute('insert into messages(conv,msg_id,ts,uin,uid,len,sha256,text,iso,inserted_at,updated_at,deleted) '
                        'values(?,?,?,?,?,?,?,?,?,?,?,0)',
                        (gid, msg_id, ts or 0, uin or 0, uid or '', len(text), sha, text, iso, now, now))
            inserted += 1
        elif old['sha256'] != sha:
            cur.execute('update messages set text=?, sha256=?, len=?, updated_at=?, edited_at=? where conv=? and msg_id=?',
                        (text, sha, len(text), now, now, gid, msg_id))
            edited += 1
        else:
            unchanged += 1
    # 源头消失的 msgId 标记撤回（只在本群范围内判定）
    deleted = 0
    ids = [r['msg_id'] for r in cur.execute('select msg_id from messages where conv=? and deleted=0', (gid,))]
    for mid in ids:
        if mid not in seen:
            cur.execute('update messages set deleted=1, updated_at=? where conv=? and msg_id=?',
                        (C.now(), gid, mid))
            deleted += 1
    con.commit()
    return {'rows': len(rows), 'inserted': inserted, 'edited': edited,
            'unchanged': unchanged, 'deleted': deleted}

def extract_bulletin(cfg, gi_plain, gid, con):
    if not gi_plain or not os.path.exists(gi_plain):
        return {'ok': False, 'why': 'no_group_info'}
    src = sqlite3.connect('file:' + gi_plain + '?mode=ro', uri=True)
    row = src.execute('select [64205] from group_bulletin where [60001]=?', (gid,)).fetchone()
    src.close()
    if not row or not row[0]:
        return {'ok': False, 'why': 'no_bulletin'}
    fields = walk_announce(row[0], [])
    seen = set(); parts = []
    for p, s in fields:
        if s not in seen:
            seen.add(s); parts.append((p, s))
    text = '\n\n'.join('### ' + p + '\n' + s for p, s in parts)
    h = hashlib.sha256(text.encode('utf-8')).hexdigest()
    cur = con.execute('insert or ignore into bulletins(conv,sha256,chars,path,text,captured_at) values(?,?,?,?,?,?)',
                      (gid, h, len(text), '|'.join(p for p, _ in parts), text, C.now()))
    con.commit()
    return {'ok': True, 'new': cur.rowcount == 1, 'chars': len(text), 'sha256': h[:12]}

def main():
    cfg = C.load_cfg()
    gid = cfg['group_id']
    plain = C.p_work(cfg, 'plain', cfg['live']['db'])
    gi = C.p_work(cfg, 'plain', cfg['live']['group_info'])
    import s03_ledger
    con = s03_ledger.connect(cfg, init=True)
    m = extract_messages(cfg, plain, gid, con)
    b = extract_bulletin(cfg, gi, gid, con)
    total = con.execute('select count(*) from messages where conv=?', (gid,)).fetchone()[0]
    con.close()
    res = {'messages': m, 'bulletin': b, 'total': total}
    C.log('extract', **res)
    print(json.dumps(res, ensure_ascii=False))
    return C.EXIT['OK']

if __name__ == '__main__':
    raise SystemExit(main())
