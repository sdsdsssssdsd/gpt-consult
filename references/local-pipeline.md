# 本地工程与 QQ 通道（项目参考）

> 这一份来自 QQ NT 取证项目，保留作可复用实现参考；通用咨询不必逐条照搬。

## 现场联调（2026-12-05）：六步闭环实跑与实测数据

方案落档只是纸面。这一节记录「按方案把工程跑起来」的实测口径，凡是复述方案里数字的地方，都以本机这一轮为准。

**代码位置**：`<工作区>/impl/`——`common.py`（退出码/锁/日志/哈希）、`s01_snapshot.py`（快照与稳定性证明）、`s02_decrypt.py`（内存取口令→page-1 验签→全库解密→抽样验签）、`s03_ledger.py`（台账 schema）、`s04_extract.py`（消息与公告解析入库）、`run_sync.py`（编排）、`register_task.ps1`（计划任务）。

**实测数据（本机，3.89 GB 库）**：快照稳定判定需要 2 次尝试（源库在复制期间被 QQ 写过一次）；解密 950,272 页耗时 10.53 秒；抽样 7 页（1、2、1/3、1/2、2/3、n-1、n）全部验签通过、零坏页；首轮入库 583 行中 582 行落账、1 行被去重键 `(conv,ts,uin,len)` 拦下；公告正文 559 字符按 sha256 去重，第二轮 `new=false`。

**两次运行的幂等证据**：第二轮 `decrypt_skipped=true`、`inserted=0`、`skipped=583`、`total=582` 不变——说明「快照身份不变即跳过解密」这条判定真的生效，而不是每次都重算一遍再宣称幂等。

**踩到的坑（复现时先看这三条）**：

1. **WAL 头字段是大端**。除 magic 外 `version / page_size / ckpt / salt` 都用 `>IIIIII` 解；用小端会把 3007000 读成 417475840、4096 读成 1048576，salt 变成另一组值，于是「身份比对」看起来永远不等，每轮都重解密。
2. **去重键要带 conv**。同一秒、同一发送者、同长度的两条不同群消息，如果键里没有 `conv` 会被误吞；本机这轮恰好群内重复 1 条，属预期。
3. **不要用 `.recover` 修 1 GiB 页洞**。实测 `.recover` 生成的 SQL 会被非法 UTF-8 文本打断（`unrecognized token`），产出 0 字节；正确处置是「承认单页空洞、表级查询照用」，证据写进 `PAGE_HOLE_DECISION.md`。

**自查脚本**：`impl/` 下四个阶段都可单独跑（`s01`→`s02`→`s03`→`s04`），`run_sync.py` 只做编排；排障时先单跑 `s02`，看 `plain/decrypt.json` 的 `verify.bad` 是否为空，再往下走。

## 现场联调 v2（2026-12-05 10:44）：增量回放跑通后补的五个坑

v1 只做到「全量解密 + 幂等跳过」，v2 才把方案里的 WAL 增量真正接上。十条验收判据全绿
（`impl/acceptance.py`，报告 `执行验收/acceptance-v2.json`），计划任务真触发过一次并留下
`sync_runs#19`。下面五条都是本轮踩出来的，不是从文档抄的。

1. **第 1 页的 HMAC 切片与非首页不同**。WAL 里 pgno=1 的密文从第 16 字节起——前 16 字节是
   SQLCipher 的 salt，明文存放、不参与 HMAC。照抄非首页的 `raw[:4048]` 会让 117/118 帧通过、
   恰好卡在第 1 帧，症状是 `stopped_bad=1, applied=0`，极像「整条 WAL 坏了」。
2. **盐有两套，别混用**：WAL 头盐判「世代」（每次 checkpoint 后 +1），页 1 盐才是
   `derive_hmac_key` 的输入；盐不匹配的帧是旧世代（内容已在主库），应「跳过继续」而不是中断。
   中断会白白丢掉后面真正的新帧。
3. **mtime 不是内容**。QQ 的 checkpoint 会周期性 touch 主库，按 `mtime_ns` 判「主库变了」
   会让每轮都全量重解（实测连续 6 轮 full，白烧 40 秒/轮）。改用采样内容签名（首末块 + 32 个分散块），
   相同内容的下一轮才落到 noop。
4. **schema 迁移要先判列再建索引**。旧 `messages` 缺 `edited_at`，先 `executescript(SCHEMA)`
   会在 `CREATE INDEX ... (edited_at)` 处报 "no such column"，连建表都过不去；
   顺序必须是「读列 → 缺列先 DROP → 再建表建索引」。
5. **`Path.exists` 与 `str`**：`plain_path()` 返回字符串，代码里写 `plain.exists()` 会抛
   `'str' object has no attribute 'exists'`，而它发生在读完 3.9 GB 之后——先跑单模块再跑编排。

**验收口径（照抄即可）**：十项判据 = schema/消息数/公告/页账/baseline/复用/互斥/计划任务/日志/真库回放夹具；
计划任务必须「真点一次」并核对台账新行与 `Last Result: 0`，注册成功不算验收。

**已知限制**：QQ 前台时几乎每轮都有 checkpoint，全量重解仍会发生（约 40 秒）；
明文库 `quick_check` 仍报尾部 `never used` 页与 1 GiB 单页空洞，属源库特征，
以「表级可查 + 页级 HMAC」为口径，不以 `integrity_check` 全绿为门槛。

**补验（12 项，v2.1）**：`acceptance.py` 现含 A1–A11 加 A6b。两条新经验：
① **基线签名要取快照副本的签名**，不能取复制开始前的 live 签名——3.9 GB 复制期间 live 被 checkpoint 写过，
下一轮又会判 full（实测连跑两轮全 full 的真因）；
② **不可复现的输入不能当验收判据**。原先用"连续两次运行应出现 noop"验快路径，
但 QQ 前台每十几秒写一次主库，真实轮次必然 full；正确做法是把模式判定抽成纯函数
（`decide_mode(base, sig_db, sig_wal, wal, plain_exists)`）用构造签名单测，真实轮次只记录不判分。
增量回放也别依赖字节偏移：WAL 内容变就整条重扫，帧回放幂等，重扫几百帧远比漏帧便宜。

**运维加固（v2.2，13 项验收）**：调度改「登录后 + 每 2 小时」——增量回放已把单次成本压到秒级，
日更等于主动接受 24 小时延迟。两个坑：
① **同名任务重注册会被拒**：`Register-ScheduledTask -Force` 对已存在的名字可能报 `0x80070005 Access is denied`，
先 `Unregister-ScheduledTask` 也无用，换新名字却能成功；正解是 `schtasks /Create /XML /F`，
XML 里写死 SID、`LogonType=InteractiveToken`、文件存 UTF-16 LE + BOM。
② **QQ 没开不是失败**：高频调度下必然遇到，先探进程再决定，没有就写 `status='skipped'` 退出 0，
不要往 failures 表里塞噪声。告警出口默认只落盘（`alerts/*.txt` + `alerts.jsonl`），
只有配置了 webhook 才外发——没配通道时不要声称"已通知"。

**增量回落（密钥轮换是常态，v2.5，18 项验收）**：QQ 重新登录后口令会换，拿旧 key 回放新 WAL 会得到
"全是坏帧、一条没进"的静默陈旧——比报错更危险。判据抽成 `wal_health(key,res)`：`key` 空或 `stopped_bad>0` 即不可信，
回落 `full_rebuild()`（重新快照 → 在**新快照**上重新扫口令/读 salt → 全量解密 → 回放快照 WAL）。
别沿用增量分支的 key/salt 去回放新快照——密钥一换就再错一次（旧实现正是这样）。`sync_runs` 记 `fallback_reason` 便于复盘。

**负面路径与前置闸门（v2.4，17 项验收）**：正向全绿不等于可信，补两条。① 错口令必须判否：
拿空串 / 任意 16 字节 / `bytes(range(16))` 喂 `verify_passphrase`，全 `ok=false`，再用真实口令做正对照——
只测错口令会掉进"永远判否"的坑；**判定只能看 `ok`，不能看 `key is None`**（失败时它照样返回派生密钥）。
② 全量解密前设磁盘闸门 `2 × 库大小 + 512 MB`，不够就退出 22，别写半个库再崩；判据抽成纯函数
`check_disk(db_bytes, work_dir, free=None)` 才可单测。

**导出可读性（kind 列）**：CSV 别只给 `text`——加一列粗分类（`text/card/attachment/system/empty`），
否则 36 条卡片 JSON 与附件路径会被当成聊天正文。判据：各类型计数之和必须等于总行数（本群实测 2+544+36+1=583）。

**可交付的一层（v2.3.x，15 项验收）**：台账只有 SQL 能看等于没交付——加一个 `export.py`，读台账写
`exports/<conv>/{messages.csv,bulletins.md,summary.json}`，只读、不改状态。三条判据：① CSV 行数必须用 `csv.reader` 逐记录数，
**不能数换行**（消息正文含空行，实测 2,544 vs 583）；② 首三字节 `\xef\xbb\xbf`（Excel 直开不乱码）；
③ 与台账同 msg_id 的文本逐字相等。**乱码陷阱**：Windows 控制台 GBK，打印中文必乱，判定"文件坏了"前先用
`t.encode('utf-8')[:30].hex()` 对照（"账号" = `e8b4a6e58fb7`）。`ts=0` 的系统占位行如实保留，不猜时间、不删除。

**可观测性（v2.3，14 项验收）**：状态命令必须同时报"健康位"和"耗时"（last/avg10/max10），
只有 ok 没有耗时的体检等于把性能退化留给下一次事故。慢运行告警阈值从实测分布取（全量轮 50 s 上限 → 900 s 触发），
不要拍一个"看起来合理"的数。交付文档写"日常命令 + 判据 + 退出码 + 已知限制"，不要把六步法散文当 README。


**自动触发与卡死兜底（v2.6，2026-12-05 11:14）**：`schtasks /Run` 只证明"任务能跑"，不证明"到点自己跑"。
补一个一次性探针任务（`StartBoundary` 设当前 +20 秒，注册后不碰）即可实测：本次 11:14:53 注册、
11:14:53 自动触发、11:17:07 落 `sync_runs #38`、`Last Result: 0`。判据看 `Last Run Time`（不是手工执行）
与台账新行同时成立，缺一不算。

无人值守最怕的不是报错而是**卡住**：进程活着、CPU 不动、日志不写、退出码永不产生。实测过一次
（PID 47936，4 分钟无进展，`taskkill` 与 `Stop-Process` 都杀不掉，最后随 `schtasks /End` 退出）。
两道兜底：

- **阶段日志**：`stage` 事件按序写 `locked → full_start/incremental_start → snapshot_start →
  key_scan_start → key_scan_done → decrypt_start → decrypt → run_ok`。卡住时最后一条 `stage` 就是现场；
  没有它只能看"日志零新增"，无法区分卡在复制、扫内存还是解密。
- **进程级看门狗**：`threading.Timer(watchdog_seconds)` 到点写 `watchdog_timeout` 并 `os._exit(24)`。
  和 `alert.max_run_seconds` 分工不同：后者评估"跑完了但太慢"，前者负责"根本没跑完"——
  只在跑完后评估的阈值，遇到卡死永远不会触发。

探针任务的 XML 要 UTF-16 LE + BOM、Principal 显式写 SID + `InteractiveToken`，否则 `schtasks /Create`
会以「拒绝访问」这种误导性错误失败。


**告警活性（v2.7）**：`skipped` 必须算活性。QQ 关闭时 `run_sync` 写 `status='skipped'`——这是常态，
不是故障；若 `stale` 只认 `status='ok'`，把 `max_stale_hours` 收紧到可用值（两小时调度取 6 小时）之后
就会天天误报。正确判据：活性取 `status in ('ok','skipped')` 的最近一次运行，只有连调度都没动静才算断线；
失败判定仍独立看 `last_fail > last_ok`，不被活性掩盖。同理，`config.json` 里不要留代码不读的配置项
（`keep_snapshots` 就是这样被删掉的）——不生效的开关比没有更坏，会误导下一个人。


**看门狗要能被验证（v2.8）**：`threading.Timer` 写进代码不等于它会退出——定时器没 start、`os._exit` 常量拼错、
配置键名不一致，静态 grep 都看不出来。给一个 `--watchdog-selftest N` 开关（不取锁、不碰库），
用子进程断言 `RC=24` 与 `watchdog_timeout.limit=N`，才算这条链通了。同理，长耗时循环要留"正在处理哪一项"
的日志（如逐进程 `scan_pid`）：卡住时最后一条就是现场，比"开始扫"三个字有用得多。


**状态命令要能回答两个问题（v2.9）**：`status` 只查数据一致性，回答不了"现在还能不能跑"——库被移走、
计划任务被卸载、磁盘不够、锁被占，这四种情况台账都看着正常而调度已静默失效。把环境四项并进同一份输出，
给一个 `ready` 与 `blockers` 列表；"QQ 没开"不算阻塞（那是待机），"任务不在册"才算。


**早退不留痕 = 告警瞎（v2.10）**：告警若只读失败表，那么"打印一行然后 return"的分支等于没有告警——
故障当时表里干净，只能等 stale 阈值兜底。所有早退分支（无库、磁盘不足、快照不稳、解密失败）与看门狗
都要写一行 failures；自测产生的行用独立 stage 并在告警口径里排除，否则一次自测就把告警永久点亮。


**外送通道用回环验证，不要等真 webhook（v2.11）**：起一个 127.0.0.1 临时 HTTP 服务收 POST，
断言状态码与 body 内容；再打一个必定被拒的端口，验证"投递失败只记 error、不影响落盘"。
注意 `json.dumps` 默认把中文转义成 \uXXXX，比对 body 必须先解析再比，否则会假失败。


**派生物要真删真建（v2.12）**：台账这类"累积物"最容易变成单点——写得久了就没人敢删，也没人知道能否重建。
验证方式是：临时路径建空库、从原始数据重新提取、与生产逐条比对（这里是 583 条 (msg_id,sha256) 全等）。
只有做过一次真删真建，才能说它"可重建"。


**方案要能反查（v2.13）**：交付一个方案→实现→验收的对照表，逐卷给出"要求 / 实现文件 / 验收编号"，
并单列已知偏差。对照表本身也要被校验（引用文件是否存在、每个验收编号是否都在表里）——
第一次跑它就会抓到"表里漏了自己新增的那条验收"，说明这种自检不是形式。


**邮件外送：授权码不进工作区（v2.14）**：`smtp` 配置里只写 `credentials_path`，授权码放工作区外、
ACL 收紧到本人；验收要断言 `config.json` 里没有 `auth` 字段。真实验证不能只看 `smtp:ok`——
用 IMAP/邮箱客户端独立核对收件箱；同主题邮件会被并入同一会话，自测要用唯一主题。
MIMEText 对中文正文默认 base64，夹具断言正文前必须 `get_payload(decode=True)`。


## QQ 群消息与告警通道（MCP 入口，2026-12-05）

读 QQ NT 群消息不必现写 Python。本机已注册 MCP 服务器 `qq-nt`（stdio），
工具名 `mcp__qq-nt__*`，源码与模板在 `E:\DSH_Skills\gpt-consult\qqnt\`。

| 工具 | 用法 |
| --- | --- |
| `mcp__qq-nt__qq_status` | 体检：台账条数、最近一次同步、源库/明文库、锁 |
| `mcp__qq-nt__qq_groups` | 群号→群名（默认 110 个） |
| `mcp__qq-nt__qq_messages` | `{limit, since, q, kind, conv}` 读消息，倒序 |
| `mcp__qq-nt__qq_announcement` | 最新群公告 |
| `mcp__qq-nt__qq_export` | 导出 CSV/Markdown/JSON 到 `exports/<群号>/` |
| `mcp__qq-nt__qq_sync` | 触发同步；默认走计划任务，异步返回 |
| `mcp__qq-nt__qq_sync_status` | 轮询是否在跑、上次 pid/日志 |
| `mcp__qq-nt__qq_alert_test` | 发告警测试邮件 |

三条常用配方：

1. **读最新消息**：`qq_messages {"limit": 20}`；按关键词：`{"q": "公告", "limit": 50}`；
   按类型：`{"kind": "card"}`。返回里有 `msg_id/iso/uin/text/kind`。
2. **手动同步并确认**：`qq_sync {}` → 返回 `via=schtasks` 与任务名 → 每隔 10–20 秒
   `qq_sync_status` → `running=false` 后查 `qq_status.last_run`，或直接看 `sync_runs` 新行。
   **不要连发同一轮询超过 3 次**（会被宿主判重复调用），可交替 `qq_status` / `qq_sync_status`。
3. **群消息通知**：`alert.notify_new=true` 时，同步每有新消息（`inserted>0`）就发一封摘要邮件，
   主题 `[QQ群] <群名> · N 条新消息`，正文最多 10 条（每条 120 字）。告警（积压/陈旧/失败）
   另走 `[QQ同步告警]`；两者共用同一 SMTP 通道。

**接 MCP**：`mcp_connector_configure`，`transport=stdio`，`command=C:/python/python3-12.3/python.exe`，
`args=["<工作区>/mcp_server.py"]`，`cwd=<工作区>`；注册后 `mcp_connector_reconnect` 一次。
改了 `impl/*.py` 必须重连——长驻进程不会自动加载新代码（踩过：旧 `sync_status` 永远报"在跑"）。

**复用整套能力**：拷 `E:\DSH_Skills\gpt-consult\qqnt\`，按 README 十步走：找库 → 填配置 →
建 `~/.qqsync/smtp.json` → `--force` 首跑 → `acceptance.py` 全绿 → 注册任务 → 接 MCP →
`qq_alert_test` 真收信 → `qq_sync` 真触发。**没有 `SUMMARY OK` 就不要接调度**。

**六个必须知道的坑**（详见模板 README）：
密钥按设备、WAL 两套盐、页 1 前 16 字节是明文盐、1 GiB 单页空洞使整库 integrity 永不绿、
CSV 行数不能数换行、MCP 输出必须强制 UTF-8。另有两条运维坑：非 force 走
`schtasks /Run` 比 MCP 直接 spawn 稳（后者实测 75 秒未进临界区）；邮件自测要用唯一主题，
同主题会被 QQ 邮箱并进同一会话。
