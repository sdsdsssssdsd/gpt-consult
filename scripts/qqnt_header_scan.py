#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""看清 QQNT nt_msg.db 的 1024 字节自定义头：找标记、rand、key_meta 等 ASCII 线索。"""
import os
import re
import sys

sys.stdout.reconfigure(encoding="utf-8", errors="replace")

PATHS = [
    r"D:\qq文件\Tencent Files\2790805903\nt_qq\nt_db\nt_msg.db",
    r"D:\qq文件\Tencent Files\2790805903\nt_qq\nt_db\group_info.db",
]


def scan(path: str) -> None:
    with open(path, "rb") as f:
        head = f.read(1024)
    print(f"\n=== {os.path.basename(path)}  {os.path.getsize(path)/1024/1024:.1f} MB ===")
    print("bytes[0:16] :", head[:16])
    # 可打印 ASCII 段
    runs = [(m.start(), m.group().decode("ascii")) for m in re.finditer(rb"[\x20-\x7e]{4,}", head)]
    print(f"ASCII runs  : {len(runs)}")
    for off, s in runs[:40]:
        print(f"  @{off:4d}  {s[:120]}")
    # SQLCipher 头里的 salt 候选：offset 1024 起是 salt(16)
    with open(path, "rb") as f:
        f.seek(1024)
        salt = f.read(16)
    print("salt@1024  :", salt.hex())
    # 常见标记
    for marker in (b"QQ_NT DB", b"QQ_NT", b"key_meta", b"cipher_hmac_algorithm"):
        idx = head.find(marker)
        print(f"marker {marker!r:26} @ {idx}")


def main() -> int:
    for p in PATHS:
        if os.path.exists(p):
            scan(p)
        else:
            print("missing", p)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
