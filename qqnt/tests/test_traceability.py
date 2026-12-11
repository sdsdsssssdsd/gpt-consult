# -*- coding: utf-8 -*-
"""对照表自检：文件引用必须存在，acceptance 里的每个 A 编号必须在表里出现。

文档最容易烂的地方是"引用了不存在的文件"。这里把 TRACEABILITY.md 当成契约，
逐条解析、逐条核对；新增验收项忘了写进表，也会在这里红。
"""
import os, re, sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DOC = os.path.join(ROOT, 'consult', 'GPT', '2026-12-05_B01_初版全案', '执行验收', 'TRACEABILITY.md')
ACC = os.path.join(ROOT, 'impl', 'acceptance.py')


def main():
    text = open(DOC, encoding='utf-8').read()
    acc = open(ACC, encoding='utf-8').read()
    acc_ids = set(re.findall(r"add\('(A[0-9]+b?)'", acc))
    doc_ids = set(re.findall(r'\bA[0-9]+b?\b', text))
    missing_ids = sorted(acc_ids - doc_ids)
    extra_ids = sorted(doc_ids - acc_ids)

    refs = sorted(set(re.findall(r'(?:impl|tests|tools)/[A-Za-z0-9_\-./]+\.(?:py|ps1|json|md)', text)))
    missing_files = [r for r in refs if not os.path.exists(os.path.join(ROOT, r))]

    ok = not missing_ids and not extra_ids and not missing_files and len(acc_ids) >= 25
    print(('PASS' if ok else 'FAIL') + ' ' + str({
        'acc_ids': len(acc_ids), 'doc_ids': len(doc_ids), 'refs': len(refs),
        'missing_ids': missing_ids, 'extra_ids': extra_ids, 'missing_files': missing_files[:5]}))
    return 0 if ok else 1


if __name__ == '__main__':
    raise SystemExit(main())
