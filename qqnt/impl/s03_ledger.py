# -*- coding: utf-8 -*-
"""S03 台账：schema v2（msgId 为主键，支持编辑/撤回追踪）。"""
from __future__ import annotations
import sqlite3, json
import common as C

SCHEMA = """
CREATE TABLE IF NOT EXISTS messages (
  conv        INTEGER NOT NULL,
  msg_id      INTEGER NOT NULL,
  ts          INTEGER NOT NULL,
  uin         INTEGER NOT NULL,
  uid         TEXT    NOT NULL DEFAULT '',
  len         INTEGER NOT NULL,
  sha256      TEXT    NOT NULL,
  text        TEXT,
  iso         TEXT,
  inserted_at TEXT,
  updated_at  TEXT,
  edited_at   TEXT,
  deleted     INTEGER NOT NULL DEFAULT 0,
  PRIMARY KEY (conv, msg_id)
);
CREATE INDEX IF NOT EXISTS ix_msg_ts ON messages(conv, ts DESC);
CREATE INDEX IF NOT EXISTS ix_msg_edit ON messages(edited_at);
CREATE TABLE IF NOT EXISTS bulletins (
  conv      INTEGER NOT NULL,
  sha256    TEXT NOT NULL,
  chars     INTEGER NOT NULL,
  path      TEXT,
  text      TEXT,
  captured_at TEXT,
  PRIMARY KEY (conv, sha256)
);
CREATE TABLE IF NOT EXISTS sync_runs (
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  started_at TEXT, finished_at TEXT, status TEXT,
  group_id INTEGER, mode TEXT,
  snapshot_json TEXT, stats_json TEXT, detail TEXT
);
CREATE TABLE IF NOT EXISTS failures (
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  at TEXT, stage TEXT, code TEXT, detail TEXT
);
"""

def connect(cfg, init=False):
    path = C.p_ledger(cfg)
    con = sqlite3.connect(path, timeout=30)
    con.row_factory = sqlite3.Row
    if init:
        # 先看列再建索引：v1 的 messages 缺 edited_at，直接 executescript 会在
        # CREATE INDEX ix_msg_edit 处报 "no such column"，连建表都过不去。
        cols = [r[1] for r in con.execute('pragma table_info(messages)')]
        need = {'msg_id', 'deleted', 'edited_at', 'updated_at', 'inserted_at', 'sha256', 'conv'}
        if cols and not need.issubset(set(cols)):
            # 旧表无法原地补齐（旧主键是 ts+uin+len），其行可由明文库重放 → 整表重建
            con.executescript('DROP TABLE IF EXISTS messages')
        con.executescript(SCHEMA)
        scols = [r[1] for r in con.execute('pragma table_info(sync_runs)')]
        if 'mode' not in scols:
            # v1 的 sync_runs 没有 mode 列；补列不需要重建（历史行 mode 留 NULL 即为「未标注」）
            con.execute('ALTER TABLE sync_runs ADD COLUMN mode TEXT')
        con.commit()
    return con

def main():
    cfg = C.load_cfg()
    con = connect(cfg, init=True)
    names = [r[0] for r in con.execute("select name from sqlite_master where type='table' order by name")]
    cols = [r[1] for r in con.execute('pragma table_info(messages)')]
    con.close()
    C.log('schema_ok', tables=names, messages_cols=cols)
    print(json.dumps({'ok': True, 'tables': names, 'messages_cols': cols}, ensure_ascii=False))
    return C.EXIT['OK']

if __name__ == '__main__':
    raise SystemExit(main())
