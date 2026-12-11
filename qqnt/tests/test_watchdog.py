# -*- coding: utf-8 -*-
"""看门狗自测：到点必须写 watchdog_timeout 并以 24 退出。

不能只静态检查代码里有 threading.Timer —— 定时器线程没启动、os._exit 常量写错、
配置键名拼错，静态检查都看不见。这里真的起一个子进程，看退出码。
"""
import os, sys, json, subprocess, datetime
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
PY = sys.executable
LOG = os.path.join(ROOT, 'impl', 'logs', 'run-%s.jsonl' % datetime.datetime.now().strftime('%Y%m%d'))


def last_watchdog(limit):
    if not os.path.exists(LOG):
        return None
    for line in reversed(open(LOG, encoding='utf-8').read().splitlines()):
        try:
            r = json.loads(line)
        except ValueError:
            continue
        if r.get('event') == 'watchdog_timeout':
            return r if r.get('limit') == limit else None
    return None


def main():
    p = subprocess.run([PY, os.path.join(ROOT, 'impl', 'run_sync.py'),
                        '--watchdog-selftest', '2'],
                       capture_output=True, text=True, timeout=60)
    ok_rc = p.returncode == 24
    ev = last_watchdog(2)
    ok_log = ev is not None
    print(('PASS' if ok_rc and ok_log else 'FAIL') + ' rc=%s log=%s' % (p.returncode, bool(ev)))
    return 0 if (ok_rc and ok_log) else 1


if __name__ == '__main__':
    raise SystemExit(main())
