# -*- coding: utf-8 -*-
"""导出：把台账变成能直接给人用的文件，而不是只有 SQL 能看。

产物（默认 exports/<conv>/）：
  messages.csv   全量消息（UTF-8 BOM，Excel 直接打开不乱码）
  bulletins.md   群公告（按抓到时间倒序）
  summary.json   行数、时间跨度、发言人数、编辑/撤回数
只读台账，不改任何状态；重复导出覆盖同名文件。
"""
from __future__ import annotations
import csv, json, os, re, sqlite3, sys
import common as C

IMG_RE = re.compile(r'\.(png|jpg|jpeg|gif|webp|bmp|mp4|amr|silk|pdf)\b', re.I)

def classify(ts, text):
    """给每条消息一个粗类型，读的人不用逐行猜。

    system     ts=0 的系统占位（QQ 自己的"拍了拍"之类）
    card       整条是 JSON（com.tencent.mannounce 等卡片消息）
    attachment 文本基本只剩文件名/路径（图片、语音、文件）
    empty      正文为空
    text       其余，即真正的聊天文本
    """
    t = (text or '').strip()
    if not ts:
        return 'system'
    if t.startswith('{') and t.endswith('}'):
        return 'card'
    if not t:
        return 'empty'
    head = t[:200]
    if len(t) < 300 and IMG_RE.search(head):
        return 'attachment'
    return 'text'

def export(cfg, conv=None):
    conv = int(conv or cfg['group_id'])
    con = sqlite3.connect(C.p_ledger(cfg), timeout=15)
    con.row_factory = sqlite3.Row
    outdir = os.path.join(C.WS, 'exports', str(conv))
    os.makedirs(outdir, exist_ok=True)

    rows = [dict(r) for r in con.execute(
        'select msg_id,ts,iso,uin,uid,len,deleted,edited_at,text from messages '
        'where conv=? order by ts asc, msg_id asc', (conv,))]
    csv_path = os.path.join(outdir, 'messages.csv')
    with open(csv_path, 'w', encoding='utf-8-sig', newline='') as f:
        w = csv.writer(f)
        w.writerow(['msg_id', 'ts', 'iso', 'uin', 'uid', 'len', 'kind', 'deleted', 'edited_at', 'text'])
        for r in rows:
            r['kind'] = classify(r['ts'], r['text'])
            w.writerow([r['msg_id'], r['ts'], r['iso'], r['uin'], r['uid'],
                        r['len'], r['kind'], r['deleted'], r['edited_at'] or '', r['text'] or ''])

    buls = [dict(r) for r in con.execute(
        'select sha256,chars,captured_at,text from bulletins where conv=? order by captured_at desc', (conv,))]
    bmd = os.path.join(outdir, 'bulletins.md')
    with open(bmd, 'w', encoding='utf-8') as f:
        f.write('# 群公告（conv=%d）\n\n' % conv)
        for b in buls:
            f.write('- 抓取于 %s · %d 字符 · sha256 %s\n\n' % (b['captured_at'], b['chars'], b['sha256'][:12]))
            f.write((b['text'] or '') + '\n\n---\n\n')

    uins = {}
    for r in rows:
        uins[r['uin']] = uins.get(r['uin'], 0) + 1
    iso = [r['iso'] for r in rows if r['iso']]
    kinds = {}
    for r in rows:
        kinds[r['kind']] = kinds.get(r['kind'], 0) + 1
    summary = {
        'conv': conv,
        'messages': len(rows),
        'kinds': kinds,
        'deleted': sum(1 for r in rows if r['deleted']),
        'edited': sum(1 for r in rows if r['edited_at']),
        'senders': len(uins),
        'first_iso': min(iso) if iso else None,
        'last_iso': max(iso) if iso else None,
        'bulletins': len(buls),
        'top_senders': sorted(({'uin': k, 'count': v} for k, v in uins.items()),
                              key=lambda x: -x['count'])[:5],
        'files': {'messages_csv': csv_path, 'bulletins_md': bmd},
        'bytes': {'messages_csv': os.path.getsize(csv_path), 'bulletins_md': os.path.getsize(bmd)},
    }
    con.close()
    with open(os.path.join(outdir, 'summary.json'), 'w', encoding='utf-8') as f:
        json.dump(summary, f, ensure_ascii=False, indent=1)
    C.log('export', conv=conv, messages=len(rows), bulletins=len(buls), bytes=summary['bytes'])
    return summary

def main(argv):
    conv = None
    for i, a in enumerate(argv):
        if a == '--conv' and i + 1 < len(argv):
            conv = argv[i + 1]
    cfg = C.load_cfg()
    s = export(cfg, conv)
    print(json.dumps({k: s[k] for k in ('conv', 'messages', 'bulletins', 'bytes', 'first_iso', 'last_iso')},
                     ensure_ascii=False))
    return C.EXIT['OK']

if __name__ == '__main__':
    raise SystemExit(main(sys.argv[1:]))
