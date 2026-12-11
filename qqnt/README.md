# QQ NT 群消息同步（可复用模板）

这是一套在真库上跑通的参考实现：**只读**读取 QQ NT 的 `nt_msg.db`，同步进本地台账，
提供 MCP 工具给 DSH 直接调用（读群、读消息、触发同步、导出、告警自测）。

- 实测环境：Windows 11、QQ NT（2024 后新格式）、Python 3.12、3.7 GB 主库、583 条消息
- 验收：28 项，见 `impl/acceptance.py`（模板内保留，路径按新项目调整）
- 完整设计与踩坑记录：`consult/GPT/2026-12-05_B01_初版全案/`（在执行它的项目里）

## 目录

```
qqnt/
├─ config.example.json      # 配置模板（把 <...> 换成真值）
├─ mcp_server.py            # MCP stdio 服务器（8 个工具）
├─ impl/                    # 采集链：快照→取密钥→解密→WAL 回放→台账→导出→告警
└─ tests/                   # 15 个夹具（协议、邮件、看门狗、可重建、对照表…）
```

## 30 分钟复用路径

1. **拷模板**到一个新工作区，保留 `impl/` `tests/` `mcp_server.py` 的相对结构。
2. **找库**：`%USERPROFILE%\Documents\Tencent Files\<QQ号>\nt_qq\nt_db\nt_msg.db`
   （新版也可能在 `D:\qq文件\...`；先确认 `nt_msg.db` + `-wal` + `group_info.db` 三件都在）。
3. **改配置**：复制 `config.example.json` 为 `impl/config.json`，填 `live.dir`、`live.uin`、
   `group_id`（目标群号）、`work`/`ledger`；SMTP 只填 `credentials_path`，授权码单独放工作区外。
4. **建凭据文件**：`~/.qqsync/smtp.json` 内容 `{"auth": "QQ邮箱授权码"}`，ACL 收紧到本人。
5. **首次全量**：`python impl/run_sync.py --force`（3.7 GB 约 35–90 秒；先看退出码再动别的）。
6. **验收**：`python impl/acceptance.py`，必须 `SUMMARY OK`；不 OK 先修，不要接调度。
7. **注册计划任务**：`powershell -File impl/register_task.ps1`（XML 必须 UTF-16 LE+BOM；
   同名任务用 `Register-ScheduledTask -Force` 可能报 0x80070005，改用 `schtasks /Create /XML /F`）。
8. **接 MCP**：把 `mcp_server.py` 注册进 DSH（见下），重连一次让宿主重新枚举工具。
9. **验通道**：MCP 调 `qq_alert_test`，去收件箱确认真收到（同主题会并会话，自测用唯一主题）。
10. **验触发**：MCP 调 `qq_sync` → 轮询 `qq_sync_status` → 台账 `sync_runs` 出现新行且 `status=ok`。

## MCP 注册

```json
{
  "name": "qq-nt",
  "transport": "stdio",
  "command": "C:/python/python3-12.3/python.exe",
  "args": ["<工作区绝对路径>/mcp_server.py"],
  "cwd": "<工作区绝对路径>"
}
```

DSH 里对应 `mcp_connector_configure`；注册后 `mcp_connector_reconnect` 一次。
**改了 `impl/*.py` 必须重连**：MCP 服务器是长驻进程，不重连就还在跑旧代码
（本轮就踩过：`sync_status` 的旧 bug 一直报"在跑"，重连才消失）。

## 八个工具

| 工具 | 用途 |
| --- | --- |
| `qq_status` | 台账条数、最近一次运行、明文库/源库是否存在、锁是否被占 |
| `qq_groups` | 群号→群名（110 个，源自 `group_info.db` 的 `group_list`） |
| `qq_messages` | 按群/时间/关键词/类型读消息，默认 20 条 |
| `qq_announcement` | 最新群公告（protobuf 路径 `/64205/64202/64227/64242/64452`） |
| `qq_export` | 导出 CSV/Markdown/JSON 到 `exports/<群号>/` |
| `qq_sync` | 触发同步（非 force 走计划任务，force 直接 spawn） |
| `qq_sync_status` | 是否在跑 + 上次 MCP 触发的 pid/日志 |
| `qq_alert_test` | 发一封告警测试邮件 |

## 数据流

```
nt_msg.db(+wal) --快照(签名稳定判据)--> snapshot/
   --> 内存扫口令(只读) --> SQLCipher 页解密(补零到 4096) --> plain/nt_msg.db
   --> WAL 帧回放(世代盐、旧帧跳过、页 HMAC 闸门) --> group_msg_table
   --> 台账 messages(conv,msg_id,ts,uin,uid,sha256,text,edited_at,deleted)
   --> 导出 CSV / 告警(SMTP) / MCP 查询
```

## 必须知道的坑（都是实测撞出来的）

- **密钥按设备**：口令只在登录态内存里，换设备/重登会变；`full_rebuild` 每次在新快照上重取。
  增量分支若沿用旧密钥，会"回放成功但一条没进"，所以用 `wal_health` 判 `stopped_bad`。
- **WAL 两套盐**：头里的 salt 判世代（checkpoint 后变），页 1 的 salt 才是 HMAC 派生输入。
- **页 1 特殊**：密文从第 16 字节起，前 16 字节是 SQLCipher 明文盐；照抄非首页会卡在第一帧。
- **完整性**：1 GiB 处有单页空洞属源库特征，整库 `integrity_check` 不会全绿；
  验收口径是**表级可查 + 页级 HMAC 抽样**，不是 `PRAGMA integrity_check`。
- **CSV 行数**不能用换行数：正文有空行；用 `csv.reader` 计数，`utf-8-sig` 带 BOM。
- **控制台 GBK**：中文乱码只是显示；判定文件好坏看字节，或设 `PYTHONIOENCODING=utf-8`。
- **MCP 输出固定 UTF-8**：Windows 默认 cp936 会把 JSON 写坏，服务器里要 `reconfigure`。
- **台账没有 kind 列**：`kind` 是导出层按 `ts/text` 算的分类；按类型筛要先多取再过滤。
- **计划任务优先**：MCP 直接 spawn 子进程实测出现过 75 秒未进临界区；非 force 改走
  `schtasks /Run /TN <任务名>`，由 Task Scheduler 拉起，秒级进入 `locked`。
- **授权码不进工作区**：config 只留 `credentials_path`；验收断言 config 里没有 `auth` 字段。

## 边界（如实交接）

单账号、单群；媒体不下载（`kind=attachment` 只标类型）；卡片是原始 JSON 文本；
明文库默认未加密（3.7 GB，落盘位置要自己评估）；整库完整性不承诺，只承诺表级与页级证据。
