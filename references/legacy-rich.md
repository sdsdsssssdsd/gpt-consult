---
name: gpt-consult
description: >-
  Escalate a genuinely stuck problem to an external GPT session through the
  browser, with a structured evidence package, and land the answer as a
  falsifiable hypothesis in a local Q&A log. Use when reading the repo and
  running experiments has NOT resolved the question — typically external
  engine/API semantics ("what does this monitor/flag/field actually mean?"),
  "is this the normal behaviour?" sanity checks, or a second independent
  hypothesis on a root cause. Also use when the user says 问 GPT / 咨询 /
  卡住了 / escalate / get a second opinion. Do NOT use for anything answerable
  by reading the code or running one more experiment, and never let its output
  become a criterion, a gate, or a scientific conclusion. Never hand bulk review
  ("check these N items") to the human either — script the per-item checks and
  report only the script's verdict plus the misses.
---

# GPT Consult Skill

Turn "I am stuck" into a **bounded, evidence-backed question** and a **logged,
falsifiable answer** — not a chat.

The whole point is the order of operations:

```
STUCK -> prove it is not answerable locally -> freeze the evidence package
      -> ask ONE page of numbered questions
      -> recompute every number it returns
      -> write measured outcome back into the log
```

**A consultation is not evidence.** It supplies hypotheses; only `outputs/QA/`
supplies PASS/FAIL. If an answer would change a criterion, the criterion change
must be justified by a *local* measurement, and the consultation only cited as
where the idea came from.

## 2026-12-05 实测状态：Gemini 已恢复、账号池已补充（优先级最高的现状记录）

- **站点侧实测（本机探针，不是传闻）**：`scripts/probe_site_status.mjs` 用已登录 profile **无窗口**打开站点，页内 `fetch('/backend-api/models')` 返回 **HTTP 200、32 个模型**，Gemini 系列齐全：`gemini-4-hydrogen`、`gemini-3-pro-2`、`gemini-4-carbon`、`gemini-3-flash-2`；`login_ok=true`，账号默认模型仍是 `gpt-6-2-thinking`。→ **Gemini 通道恢复，可重新参与 A/B**。
- **2026-12-05 09:5x 复测（本次会话，真机）**：网页端选 `gemini-4-hydrogen` 后 **pill 文本显示 `gemini-4-carbon`**（站点把 Gemini 4 家族统一显示为 carbon，不随 hydrogen/carbon 变化）；**选择已生效**，发问即走 Gemini 4。不要再拿「pill 没变」当作没切成功的判据，判据改为「pill 变成 `gemini-4-…` 家族任一值」。
- **群侧公告（Share售后10群 236 人，管理员「有问题私聊我」LV93）**：2026-12-04 00:55「gemini模型已维护与更新」；2026-12-04 16:45「账号已经补充到位啦 ~ 由于每个账号都需要逐一前往官网购买……希望后续尽量不要再出现封号的情况」。→ 账号池已补，但**仍脆**：不要多路并发轰、不要高频切模型（切换是**账号级**持久化设置，见 §2.0b）。
- **恢复后的派活口径（覆盖 12-03 那条）**：方案类任务恢复「GPT-6.2 主 + Gemini 对照」双通道；但 **Gemini 每次派活前先跑 8–10 字符探针**（`用一句话回答：1+1 等于几？`），出现通道级 503 就立刻回落 GPT，**不拆问、不重试、不改 prompt**。中文去 AI 化仍以 GPT-6.2 为主，Gemini 作语体与公式对照。

### 2026-12-05 用户定规：Gemini 一律走网页端，API 通道只作应急

用户原话（2026-12-05）：「不走那个 API 太慢了。走的是网页端的 Gemini 4 最新的模型，因为他账号配额。补充了，现在稳定性好一些了。」

| 通道 | 地位 | 说明 |
| --- | --- | --- |
| 网页端 `share.zhangsan.cool` → Gemini 4 | **默认主通道** | 有账号配额，长文一次成稿；单轮可达 5–12 万字符（按 12-02 实测） |
| `api.zhangsan.shop` → `gemini-3-flash-preview`（DSH provider `zhangsan-gemini`；同站 GPT 系另有 `zhangsan-gpt`） | **初稿 / 批量预润色** | 2026-12-05 用户定规：API 留给润色（改词、压句、去 AI 味），**不用于生成方案**。同日三通道实测（`references/polish-channel-benchmark-20261205.md`）：质量 77–78 分，低于网页 Gemini 4（92）与 GPT-6.2（83）；只作批量初稿，正式终稿必须网页 Gemini 4 过一遍。网页通道整站不可用时也只降级到 GPT-6.2 |

**适用范围补充（2026-12-05 用户定规，与上表同源，改一处须同步另一处）**：

| 事项 | 要不要做 | 理由与边界 |
| --- | --- | --- |
| 内部方案稿去 AI 化 | **不做** | 方案是拿来执行的，文字风格不影响执行；去 AI 化只消耗算力、增加失真风险 |
| 正式对外报告去 AI 化 | **必做，且放在交付前最后一环** | 对外文件会被逐字审读；润色首选**网页 Gemini 4**（三通道实测 92 分），Gemini 故障切 GPT-6.2；API 只用于批量初稿且必须复核；不改数据、不改结论、只改语体 |
| 生成方案配图美化 | **不做** | 方案里的图是「生成痕迹」的一部分，保留原件（data-URI SVG / 站点渲染图）即可；美化会破坏可追溯性。只有对外报告才需要重绘为矢量终稿（走 plotfig / image-relay 流水线） |
| 生成痕迹留存 | **必做** | 会话 id、原始消息、合订前分段、校验记录全部落盘；不要为了「好看」删中间稿 |

**网页端切 Gemini 4 的可复现步骤（2026-12-05 09:5x 实测通过）**：

1. `page.goto('https://share.zhangsan.cool/')`，等 4 秒；
2. 先按 `Escape` 关掉可能已打开的侧栏/菜单；
3. **`page.keyboard.press('Control+Shift+M')`** 打开模型选择器（页面提示里写着「选择模型 Ctrl Shift M」；比点 pill 稳，点 pill 常把站点功能菜单一起弹出来）；
4. **真鼠标**移到 `.__menu-item` 中文本以 `Gemini` 开头的项（层级：Gemini 系列），停 2 秒让二级菜单渲染；
5. 对二级项 `gemini-4-hydrogen` 派发完整指针序列（pointerover/enter/move/down + mousedown + pointerup/up + click，`clientY = rect.y + 8`）；
6. **判据：pill 变成 `gemini-4-carbon`**（Gemini 4 家族统一显示值）；
7. 切换到新对话才彻底生效：点「创建新聊天」或重新 `goto` 后确认 pill 仍是 `gemini-4-…`。

失败形态与处置：点击二级项后 pill 仍是 `6.2 极高` → 说明点到了父项或菜单被销毁，重来第 3–5 步，不要改 prompt、不要连续重试超过 3 次。

### 网页端跑方案类任务的实测操作要点（2026-12-05 本轮七轮真机）

本轮用网页端 Gemini 4 从头重跑一份七部分方案，逐条实测出来的规矩（照做能省一半轮次）：

1. **不要带 zip 附件**。网页 Gemini 对「附件 + 长 prompt」几乎必中断：实测带 `pkg-r4.zip` 的 634 字符首发，秒断，错误条「本轮响应中断，已保留接收到的内容。可以重新生成一版。 gemini-4-carbon」，DOM 里 0 字符。**改法**：把证据要点内联成 9–12 条带编号的事实（E1–E9），纯文本投递，本轮 P0–P5 全部一次成稿。原因与用户判断一致：站点对压缩包的处理「麻的一批」，网页端吃文本远比吃 zip 稳。
2. **中断不等于通道挂**。同一会话里先跑 8 字符探针（`用一句话回答：1+1 等于几？`）——答出来就说明通道活着，中断是我们这一侧载荷的问题（附件、超长单块代码、超长 XML）。
3. **中断有两个高发形态**：① 代码块里塞整段计划任务 XML（`<Triggers>` 之后就断，实测两次都在 `MultipleInstancesPolicy` 附近）；② 一次要求「两部分一起写完」。对策：**一部分一轮**，代码块 ≤40 行，XML 改成「参数表 + 一行 `Register-ScheduledTask` 命令」，不内联整段 XML。
4. **取文以服务端为准**。DOM `innerText` 会少 2–15%（P1：服务端 17,958 vs DOM 15,711）。固定用 `page.evaluate` 内 `fetch('/backend-api/conversation/'+cid)`，沿 `current_node.parent` 回溯再 reverse，取 `message.content.parts.join('')`。
5. **单次 run_code 只做一件事**：发送 + 等 22 秒；然后每 28 秒采样一次（2×14s），读 `len` 与 stop 按钮；`stop=false` 且两次等长才判完。
6. **目录会自己重排**。批次归档脚本会把新写的稿子搬进 `<组>/<批次>/<模型slug>/answer/`，写文件前先 `ls` 目标目录，别对着旧相对路径硬写（本轮因此吃过一次 ENOENT）。
7. **prompt 里固定三句**：GFM 管道表、公式用 TeX、结论挂 [E1]–[E9] 或写「无证据」；再补「篇幅不限」。
8. **产出体量参考**（网页 Gemini 4，未带附件）：P0 总纲 15,832；P1 17,958；P2+P3 31,271；P4+P5 40,244 字符。单轮 3–4 万字符是常态，不必怀疑被截断——先看服务端是否有更长消息。

### 中断到底由什么触发：2026-12-05 12 轮真机对照（结论修正）

早期归因「附件 + 长 prompt 会中断」只对了一半。把 12 轮实测按「提示语长度 / 是否带附件 / 会话累计长度 / 结果」排出来后，规律是这样的：

| 轮次类型 | 提示语字符数 | 附件 | 同会话已累计 | 结果 |
| --- | --- | --- | --- | --- |
| P0–P5（首会话） | 879–2,293 | 无 | 0–12 万 | **全部成功**（15,832 / 17,958 / 31,271 / 40,244 字符） |
| 带 zip 首发 | 634 | pkg-r4.zip | 0 | 秒断，DOM 0 字符 |
| P6 首轮（含 XML） | ~1,100 | 无 | ~13 万 | 6,166 字符处断在 `<Triggers>` 附近 |
| P6 无 XML 版 | ~1,300 | 无 | ~14 万 | 12,881 字符，末尾标「中断」但内容完整 |
| P6 加厚版 | 2,128 | 无 | ~16 万 | 18,663 字符，完整 |
| P7 | 2,293 | 无 | ~18 万 | 21,110 字符，完整 |
| 审计轮 | 2,889 | 无 | ~20 万 | 21,221 字符，完整 |
| 门面层（旧会话） | 2,304 | 无 | ~22 万 | **秒断** |
| 门面层重试（旧会话） | 约 120 | 无 | ~22 万 | 秒断 |
| 门面层（**新会话**） | 879 | 无 | 0 | 2,738 字符，成功 |
| 门面层第二节（新会话） | 393 | 无 | 2.7k | 5,043 字符，成功 |

**修正后的结论（按可信度排序）**：

1. **长会话是最大诱因**。同一会话累计到约 20 万字符 / 11 条长回答后，无论提示语长短都会秒断；换一个**新对话**（pill 仍显示 `gemini-4-carbon`，无需重切模型）立刻恢复。这是可复现的第一处置动作。
2. **附件（zip）确实不能读**。带 zip 的首发 100% 秒断；换成把要点内联成 E1–E9 文本后正常。与用户判断一致：站点对压缩包的处理「麻的一批」，网页端吃文本不吃包。
3. **提示语长度不是独立变量**。2,304 字符在旧会话秒断、879 字符在新会话成功，同一长度在不同会话结果相反 ⇒ 不能把「≤N 字符」当安全线。可以写的上限大约在 **3,000 字符以内**（2,889 是实测成功最大值），但超过并不必然失败。
4. **单轮输出体量**：成功轮 2.7k–40k 字符都有；>2.5 万字符的轮次更容易在长表格 / 长代码块中间停住。稳妥做法是「一部分一轮，先表后文」。
5. **用户判断（记录为推测，非事实）**：2026-12-05 用户提出「估计是谷歌把算力调配给他更新的模型了」。据此把「同一账号在高峰时被降级」当作可能原因之一，处置上与新会话策略一致（换会话 + 降低单轮体量 + 间隔 60–90 秒再发），不改 prompt 内容。
6. **判据顺序**（照做）：① 看错误条有没有「本轮响应中断」；② 有就**先换新对话重发同一条**（带同一段内联摘要）；③ 仍断则把该轮拆成两半；④ 再断才缩短提示语；⑤ 全程不重切模型（新对话继承 pill）。

### 状态台账：先读状态，再决定用哪个模型

| 文件 | 谁写 | 内容 |
| --- | --- | --- |
| `state/site-status.json` | `scripts/probe_site_status.mjs`（计划任务 09:10 / 21:10） | `checked_at`、`login_ok`、`default_model_slug`、`gemini.present`、`gemini.slugs`、`models[]`、`verdict` |
| `state/accounts.json` | `scripts/ingest_group_status.py` + 人工 | 账号池状态、最近一条公告、来源说明 |
| `state/announcements.jsonl` | 同上（追加） | 每条公告一行，`sha1` 去重，带 `tags`（`account_restock` / `channel_maintenance` / `ban_seal` / `quota` …） |
| `state/probe-log.jsonl` | 探针（追加） | 每次探测一行，便于看「什么时候开始恢复/再次挂掉」 |

**派活前判据**：`site-status.json` 的 `checked_at` 超过 12 小时 → 先手动跑 `node scripts/probe_site_status.mjs`；`gemini.present=false` 或 `login_ok=false` → 不要派 Gemini（改 GPT-6.2），并把结论写回 `accounts.json`。

### 群消息自动落库：怎么通电、怎么兜底

1. **首选·真自动（需一次授权）**：DSH 的 IM 通道只在「从该群发起的授权请求」期间给历史与归档，落库位置 `C:\Users\<you>\.dsh\integrations\dsh-im\group-history.sqlite`（表 `groups` / `messages` / `attachments`）。**在该群 @ 我一次并说「同步状态」**，该群即被登记；此后 `scripts/ingest_group_status.py`（计划任务每小时）会把命中「账号/通道/封号/额度」的行抽出来写进 `announcements.jsonl`，并更新 `accounts.json`。之后**不需要人工同步**，群里管理员再发公告会自动进台账。
2. **没有 IM 授权时的兜底**：把群消息或公告粘成文本 → `python scripts/ingest_group_status.py --from-text <file>`；或给 `--from-jsonl`。分类、去重、写台账与自动通道完全一致。
3. **明确不采用**：OCR 定时截屏盯群（窗口必须常开、滚动就漏、还抢焦点）；QQ 本地 `nt_msg.db` 是加密库，不碰。
4. **当前通电状态**：归档库里 `groups` 表 **0 行** ⇒ 真自动通道尚未启用；本次台账是用 2026-12-05 的群公告人工播种（`state/_seed-20261205-group.txt`）。

## 润色通道路由：三通道实测后的默认选择（2026-12-05，覆盖本文档所有旧口径）

**一句话**：正式对外文本走**网页 Gemini 4**；Gemini 故障切**网页 GPT-6.2**；**API `gemini-3-flash-preview` 只作批量初稿**，产出必须再过一遍网页 Gemini 4 才算终稿。完整报告与原始输出见 `references/polish-channel-benchmark-20261205.md`。

| 通道 | 实测速度（短 / 长样例） | 质量（短/长，100 分） | 定位 |
| --- | --- | --- | --- |
| 网页 Gemini 4（`gemini-3-pro-2`，pill `gemini-4-carbon`） | 约 34 s / 约 31 s | **92 / 92** | **正式终稿默认**；语体、分段、长句最自然，长文 0 套话 |
| 网页 GPT-6.2（`gpt-6-2-thinking`，pill `6.2 极高`） | 约 32 s / 约 44 s | 83 / 83 | **兜底**；事实保真，但短文本拆散因果长句（2 段、CV 0.425）、长文残留套话 |
| API `gemini-3-flash-preview` | 短：3.29–16.09 s / 长：**首次 >300 s 超时**、重试 6.56 s | 77–78 / 78 | **只作初稿 / 批量预润色**；延迟双峰、术语漂移、统计量归属漂移 |

**评分口径**：六维加权（事实保真 30%、去模板化 20%、语体节奏 20%、连贯结构 15%、克制 10%、交付规范 5%），0–5 分折算百分制；六维明细见报告 §3.3。API 三次运行为 3.83 / 3.91 / 3.89，折算 77 / 78 / 78，故区间 77–78。

**为什么不再「API 优先」**（本次实测证据，不是印象）：

1. **速度是双峰不是稳定快**：同一提示词 16.09 s vs 3.29 s（4.9 倍）；874 字长输入首次 300 s 超时，30 s 后重试才 6.56 s 成功。平均 8 秒没有意义，p95 是「无限期」。
2. **质量有三类硬伤**：① 把「退出率下降 9.2 个百分点，标准化均值差为 $d = 0.42$」压成「退出率下降 9.2 个百分点（$d = 0.42$）」，**d 的归属被改**；② 「人工智能技术」简写成「AI 技术」；③ 结尾新增「理论反思 / 提供了实证参考」这类原文没有的推断。
3. **网页 Gemini 4 的长文更干净**：766 字、2 段、0 个禁用套话、CV 0.444，且保留「先……再……」的工序顺序；GPT 长文 5 段、2 个套话，把「先……再……」压成「后」。
4. **成本不构成理由**：网页两通道走已付年订阅，边际成本≈0；质量优先选网页没有额外代价，只多等 30–45 s。

**执行规则**：

| 场景 | 走哪条 | 附加动作 |
| --- | --- | --- |
| 论文 / 开题 / 投稿 / 评审 / 给导师（正式对外） | **网页 Gemini 4** | 一次成稿；本地跑锚点检查（数字、术语、限定语、`d`/`\alpha` 等统计量前后 12 字）；Gemini 503/连续中断 → 切 GPT-6.2 |
| 内部初稿、≥3 段或 ≥3000 字的批量预润色 | **API gemini-3-flash** | 按 800–1200 字分片；连发 ≤3 次、间隔 ≥90 s；超时重试 1 次；合并后再交网页 Gemini 4 过一遍 |
| 只要快且可返工（会议记录、内部邮件、草稿） | **API 单次 ≤1200 字** | 仍要跑禁用词与数字检查；不得标「终稿」 |

**禁止**：把 API 产出直接当终稿；单次向 API 发送 >1500 字还指望按时返回；在网页会话里中途切模型（切换只对新对话生效）。

## 2026-12-03 实测状态：Gemini 通道 503，去 AI 化改用 GPT-6.2（已被 2026-12-05 取代，仅作历史）
- **Gemini 网页通道当前不可用**：`Gemini 3.8 Flash` 连发两次 503（traceId `{9eca870c…}`、`{e83a215e…}`），`gemini-4-carbon` 一次 503（`{81e50101…}`），报错原文「[503] 当前访问的 API 模型繁忙，请稍后刷新页面、重新发起请求，或使用其他模型」。**这是服务端故障，换 BSK 通道同样打不通**，不要据此判定「入口点不开」。
- **同站 `GPT-6.2`（pill 显示 `6.2 极高`）稳定可用**：同一份 90 KB 级压缩包、同一轮长文本改写，流式返回 11.7k 字符无中断。**因此中文学术文本的去 AI 化/润色默认走 GPT-6.2**；Gemini 只在它恢复后作为 A/B 对照，不再作为主通道。
- **API 兜底通道**：`https://api.zhangsan.shop/v1/chat/completions`，key 在 `~/.dsh/.credentials.yaml` 的 `refs`（Gemini 用 `ZHANGSAN_GEMINI_API_KEY`，旧名 `ZHANGSAN_SHOP_API_KEY` 保留兼容；GPT 系另用 `ZHANGSAN_GPT_API_KEY`），Gemini key 的可用模型实测只有 `gemini-3-flash-preview`（`/v1/models` 只返回 1 个），GPT key 有 `gpt-6.2-sol` / `gpt-6.2-astra` / `gpt-6.1-sol` / `gpt-6-sol` / `gpt-6-astra` / `gpt-5.6-sol` 六个；DSH 内 provider 已拆成 `zhangsan-gpt` 与 `zhangsan-gemini`，两把 key 混用会 403（`This token has no access to model …`）。它**快但语体飘**：5–6k 字符/批耗时 6–31 s，但会写出「刷出 91.17%」「mAP 飙升」「休想真正接入」这类新闻腔，需要事后规则清洗；单 key 连发 3 请求后会挂起 60–90 s。
- **模型切换的正确手法（2026-12-03 更正旧说法）**：pill **可以**用真鼠标点开（`page.locator('button.__composer-pill').click()`），弹层里 `Gemini 系列` 是悬浮二级菜单——**真实鼠标移向二级项会因父项 hover 丢失而销毁菜单**（`elementFromPoint` 会落回 pill）。可行做法：鼠标停在父项坐标不动，对该 `div.__menu-item` 元素派发 pointerover/enter/move/down + mousedown + pointerup/up + click 的完整序列；点完读 pill 文本确认（`Gemini 3.8 Flash` / `gemini-4-carbon` / `6.2 极高`）。切换只对新对话生效，必须 `page.goto` 新建。

## 归档体系（完整）：组 × 批次 × 部分 × 分支 × 模型（2026-12-05 定规）

多轮、多模型咨询会同时长出四条容易混淆的轴：谁写的、哪一次战役、写到哪、用哪个型号写的。只靠 `R1/R2/R3` 命名，四件事会糊成一组；只按组分目录，又会把「同组换了模型」写成同一份稿。归档一律五轴分离，每轴只回答一个问题：

| 轴 | 回答 | 落点 |
|---|---|---|
| 组 | 谁写的 | `consult/GPT/`、`consult/Gemini/`；文件名前缀 `GPT-` / `Gemini-` |
| 批次 | 哪一次完整方案、何时起意 | `consult/<组>/YYYY-MM-DD_Bnn_<短名>/`，批内 `batch.json` + `BATCH.md` |
| 部分 | 这一批写到第几部分 | `P<n>_<主题>/`，正文 H1 写「第 n 部分」 |
| 模型 | 这一份是哪个型号写的 | `<部分>/<模型slug>/answer/`；型号同时登记进 `batch.json` → `groups.<组>.models` |
| 分支 | 同一部分里的并列路线 | 不进目录，占二级标题与章号（P2 的五/六/七 = 三条密钥路线） |

```text
consult/
├─ INDEX.md                              组 × 批次 × 部分 × 分支总表
├─ scripts/check_batches.py              批次对照校验器
├─ GPT/
│  ├─ INDEX.md                           组内：批次台帐 + 部分表 + 分支定位
│  └─ 2026-12-05_B01_初版全案/
│     ├─ batch.json                      机器判据：batchId / topicKey / 分包哈希 / models
│     ├─ BATCH.md                        人读台账：起止、会话、形态、状态、对照键
│     ├─ P0-P1_总纲与现场勘查/
│     │  ├─ gpt-6.2-thinking/            模型轴：一个 slug 一份稿
│     │  │  └─ answer/
│     │  │     ├─ GPT-P01_原文.md         正文（图用 assets/ 相对路径引用）
│     │  │     ├─ index.json              单轮索引：chars/bytes/sha256/modelSlug/refs
│     │  │     └─ assets/diagram_0N.svg   图原件 + 2× PNG + README.md
│     │  ├─ raw/                          该轮随包材料快照
│     │  └─ src/                          该轮随包源码
│     ├─ P2_密钥获取/gpt-6.2-thinking/answer/GPT-P2_原文.md
│     └─ P3_解密与校验/gpt-6.2-thinking/answer/GPT-P3_原文.md
└─ Gemini/
   ├─ INDEX.md
   └─ 2026-12-05_B01_初版全案/            同批次号、同题面、独立上下文
      ├─ batch.json                       组内镜像台账（mirrorOf 指向主台账）
      ├─ gemini-3-flash-preview/answer/   API 通道七卷
      ├─ gemini-4-carbon/answer/          网页通道三份
      └─ _work/                           提示词、证据、原始响应、扩写稿
```

### 1. 批次号与生命周期

- 格式 `YYYY-MM-DD_Bnn_<短名>`：日期取该批首轮发出当天，`Bnn` 当日内递增，短名 4–8 字点题。
- **一次起意算一批**。换题面、换材料包、用户要求重开完整方案，三者任一成立就新建批次；**禁止在旧批次里追加 P8 冒充后续**，也禁止跨批次复用 P 序号（新批次从 P0 重起）。
- 同一批次号在 GPT / Gemini 两组下各存一份：题面与 zip 相同、对话上下文互不可见，逐部分可直接对照。
- 一轮中途断流续写不新建批次；断点稿留在原部分，状态标 `partial` 并写清断在第几节。

### 2. 三个键判定「同一大轮次」（不靠记忆）

`batch.json` 是机器判据，三个键必须同时相等：

```json
{
  "batchId": "2026-12-05_B01_初版全案",
  "startedAt": "2026-12-05T01:30:08+08:00",
  "topicKey": "sha256:cb79fc785d82d4ed…",
  "topicFile": "01_QUESTION.md",
  "modelsLegend": {
    "note": "同一批次可并存多模型；换模型=新增 slug 子目录，不覆盖旧稿",
    "slugRule": "vendor-version[-channel]，小写，点号保留",
    "pathRule": "<组>/<批次>/<部分>/<模型slug>/answer/"
  },
  "groups": {
    "GPT": {
      "models": {
        "gpt-6.2-thinking": {
          "label": "GPT-6.2 思考更充分", "pill": "6.2极高",
          "channel": "网页 share.zhangsan.cool",
          "conversationId": "6b12f8a3-…", "firstSeenAt": "2026-12-05T01:30:08+08:00",
          "note": "全程单一模型，未切换"
        }
      },
      "packages": {
        "P0-P1": {"path": "…/pkg-r1.zip", "sha256": "fd33927b9dd20c8f…"},
        "P2":    {"path": "…/pkg-r2.zip", "sha256": "c875594cb9e749c4…"}
      },
      "parts": {
        "P0-P1": {"gpt-6.2-thinking": {"status": "done", "chars": 53672, "sha256": "90a58fabcd9e…"}},
        "P3":    {"gpt-6.2-thinking": {"status": "done", "chars": 130165, "sha256": "186a383bb203…"}}
      },
      "status": "done"
    }
  }
}
```

- `topicKey` = 题面文件（`01_QUESTION.md`）的 sha256，题面一改键就变。
- `packages` 逐部分记咨询包 sha256：两组若发的是同一份 zip，哈希必然相等；不等即材料被改。
- Gemini 入批三动作：用同一 `batchId` 建目录 → 在 `groups.Gemini` 登记同 topicKey 与同分包哈希 → 跑校验器 exit 0。缺一条即视为另一批，禁止对照。
- 校验器最小实现（项目内 `consult/scripts/check_batches.py` 为扩展版：额外打印 `startedAt` 与模型 label/channel；逻辑同源，以项目文件为准）：

```python
import json, sys, pathlib


def model_list(group):
    ms = group.get("models") or {}
    if not ms and group.get("model"):
        ms = {group.get("modelSlug", "default"): {"label": group["model"]}}
    return ms


def main(root):
    root = pathlib.Path(root)
    fails = []
    for bj in sorted(root.glob("*/*/batch.json")):
        b = json.loads(bj.read_text(encoding="utf-8"))
        if b.get("mirrorOf"):          # 组内镜像台账，只校验主台账
            continue
        bid, tk, groups = b["batchId"], b.get("topicKey"), b.get("groups", {})
        names = sorted(groups)
        print(bid + ": groups=" + ",".join(names))
        for g in names:
            print("  " + g + " models=" + ",".join(sorted(model_list(groups[g]))))
        if len(names) < 2:
            continue
        base = groups[names[0]]
        for g in names[1:]:
            if groups[g].get("topicKey", tk) != tk:
                fails.append(bid + "/" + g + " topicKey 不一致")
            for part, pkg in (groups[g].get("packages") or {}).items():
                ref = (base.get("packages") or {}).get(part, {})
                if ref and pkg.get("sha256") != ref.get("sha256"):
                    fails.append(bid + "/" + g + "/" + part + " 包哈希不一致")
            for part, per_model in (groups[g].get("parts") or {}).items():
                for slug in per_model:
                    if slug not in model_list(groups[g]):
                        fails.append(bid + "/" + g + "/" + part + " 引用了未登记模型 " + slug)
    if fails:
        print("FAIL:\n  " + "\n  ".join(fails))
        return 1
    print("OK: 题面与分包一致，模型轴已登记")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1] if len(sys.argv) > 1 else "consult"))

```

### 2.1 模型轴：同批换模型怎么落盘（2026-12-05 补）

同一批里换模型是常态：网页 Gemini 从前只有 `gemini-4-carbon`，API 通道是 `gemini-3-flash-preview`；GPT 侧也可能从 6.1 升到 6.2。规则四条：

1. **模型 slug 进目录名**：`<部分>/<模型slug>/answer/`。slug 用 `vendor-version[-channel]`，小写、点号保留：`gpt-6.2-thinking`、`gemini-3-flash-preview`、`gemini-4-carbon`。
2. **换模型 = 新增子目录，绝不覆盖旧稿**。旧 slug 原样留着，作为同题不同模型的对照样本；覆盖等于毁掉实验组。
3. **型号同时登记进 `batch.json`**：`groups.<组>.models.<slug>` 记 label / pill / channel / conversationId / firstSeenAt / note（为什么换、换到哪一轮）。只写目录名不写台账，三个月后没人知道 `gpt-6.2` 是网页还是 API。
4. **换模型不新建批次**。批次只由题面与材料定义；模型的增减记在 `parts.<部分>.<slug>` 里，同一部分出现两个 slug 是正常形态。

Gemini 双模型并存的最小片段：

```json
"Gemini": {
  "models": {
    "gemini-3-flash-preview": {"label": "gemini-3-flash-preview（API）", "channel": "api.zhangsan.shop/v1",
                               "conversationId": "api:gemini-3-flash-preview",
                               "note": "网页二级菜单点不开，改走 API；P2–P7 各两轮取较长版"},
    "gemini-4-carbon": {"label": "gemini-4-carbon（网页）", "channel": "share.zhangsan.cool",
                        "conversationId": "c704ca23-…", "note": "网页早期尝试，仅 P0/P1/P2–P3"}
  },
  "packages": {},
  "packageNote": "直投提示词与证据文件，未使用 zip，故无包哈希可比",
  "parts": {"P2": {"gemini-3-flash-preview": {"status": "done"}, "gemini-4-carbon": {"status": "done"}}}
}
```

没有 zip 的通道必须写 `packageNote` 说明为何不可比，不许留空装作通过；组内镜像台账加 `mirrorOf`，校验器据此跳过，避免同一 batchId 打印两行。

### 3. 正文头五行与哈希口径

```text
<!-- conversation id: … -->
<!-- 取回时间: 2026-12-05T02:12:00+08:00 (Asia/Shanghai) -->
<!-- 字符数: 53672（正文，不含本头五行） / sha256: 90a58fabcd9e… -->
<!-- 方案组: GPT · 模型: GPT-6.2 思考更充分（gpt-6.2-thinking） · 部分: P0–P1 总纲与现场勘查 -->
<!-- 批次: 2026-12-05_B01_初版全案 · 起于 2026-12-05T01:30:08+08:00 -->
```

- **哈希只算正文**（去掉注释头）。把头部算进哈希，写一次头就改一次哈希，永远追不上。
- API 通道没有网页会话 id 时，`conversation id` 写 `api:<模型slug>`，不伪造 UUID。
- `chars` 与 `sha256` 同口径；`index.json` 另记 `bytes`（整文件字节）、`headerLines`、`hashScope`。

### 4. index.json 字段

```json
{"group":"GPT","model":"GPT-6.2 思考更充分",
 "modelSlug":"gpt-6.2-thinking","modelLabel":"GPT-6.2 思考更充分",
 "batch":"2026-12-05_B01_初版全案",
 "batchStartedAt":"2026-12-05T01:30:08+08:00","part":"P2","partLabel":"密钥获取",
 "file":"GPT-P2_原文.md","path":"P2_密钥获取/gpt-6.2-thinking/answer/GPT-P2_原文.md",
 "chars":55632,"bytes":83212,"sha256":"8705155e…",
 "headerLines":5,"hashScope":"body（去掉前 5 行注释头）",
 "refs":["assets/diagram_06.svg"],"figures":[7,8,9],"svgSourceBlocks":3,
 "refsResolve":true,"absolutePath":false}
```

### 5. 索引三层

- `consult/INDEX.md`：组 × 批次台帐 + 同轮判定规则 + 目录契约；只看这一页就能掌握全貌。
- `consult/<组>/INDEX.md`：组内批次表、**部分 × 模型矩阵**（字符、图号、状态）、分支表（部分 → 分支 → 行号）。
- 三层都要写模型 slug；只写「GPT」「Gemini」等于没写——同组换模型时分不清哪份是哪个型号。
- `consult/<组>/<批次>/BATCH.md`：本批起止、会话 id、形态、状态、对照键三行。

### 6. 图件与编号

- 图原件存 `answer/assets/diagram_0N.svg`，**同名 2× PNG 必须同时存在**（`diagram_0N.png`），另放 `README.md`（viewBox、正文位置、来源、复现步骤）。
- 正文在对应段落后插入 `![图 N](assets/diagram_0N.png)`——**只引用 PNG，不引用 SVG**；其下保留原 `<svg>` 源码块；**先引用、后源码，源码零改动**（导出与展开细节见下一节「图件归档」）。
- **图号只在批次内连续**：跨批次各自从 1 重编，避免两份「图 7」并存。

### 7. 落盘验收（每次归档后跑一遍）

```bash
python consult/scripts/check_batches.py consult     # 同轮判定，exit 0
grep -c "^```" <每份正文>                            # 必须为偶数（围栏成对）
grep -c "^!\[" <每份正文>                            # 引用数 == 图数
# 引用目标逐条 exists，且不得是 http 或绝对路径
```

五条判据缺一不算完成：① 围栏成对；② 图引用数 == 图数且全部可解析；③ 无绝对路径与外链；④ `index.json` 的 `sha256` 与正文复算一致；⑤ `check_batches.py` exit 0 且输出里每个部分引用的模型都已登记。

图件路径随模型走：`<部分>/<模型slug>/answer/assets/`；合订稿若跨模型引用图，链接必须写全相对路径（`P3_解密与校验/gpt-6.2-thinking/answer/assets/diagram_09.svg`），不能只写 `assets/…`。

### 8. 已踩过的坑

- **删重复块要按「逐字包含」判，不按前缀**：R1 旧档把总纲+部分一存了两遍，第二份是 36,925 字符的完整子串（`sha256 96d6e92b…` 相等），删的是副本不是内容；删前先证 `a === b.slice(-len)`。
- **未闭合围栏会吞正文**：截断稿末尾的 ``` 若不补闭合，渲染时后面的状态说明全被并进代码块；归档后必须数围栏。
- **两套「一、二、三」同处一文件**（总纲 + 部分一）时，引述写「P0 二」「P1 二」，不写裸「第二章」；索引表必须能定位到行号。
- **改头即改哈希**：先定哈希口径（正文），再写头，最后写 `index.json`，顺序反了就永远对不上。
- **换模型覆盖旧 slug = 毁样本**：新模型必须开新 slug 子目录，旧稿原地保留；这是同题对照的唯一凭据。
- **只写组名不写型号 = 没写**：网页 Gemini 默认落 `gemini-4-carbon`，API 是 `gemini-3-flash-preview`，两者稿子差异很大，不能都记成「Gemini」。
- **合订稿的图路径要重写**：分卷移进模型子目录后，合订稿里的 `assets/diagram_0N.svg` 会全部失效；合订时逐条改写成含模型 slug 的相对路径，并跑链接检查。
### 取文即取图：SVG 与 PNG 必须同一次从对话页面拿到（2026-12-06 用户定规，硬约束）

用户原话（2026-12-06）："这次是你给他补上的 PNG，下次一定要遵守规范，从浏览器对话中获取 PNG 和 SVG。"

**含义**：PNG 不是我事后用本地脚本"补"出来的，而是取文环节就要从**对话页面本身**取回的第二份产物。取文只取 SVG、PNG 靠离线转换 = 不合规。

每张图三件套，一次拿全：

| 产物 | 来源 | 方法 |
|---|---|---|
| `diagram_0N.svg` | 页面内联 `<svg>` 源码，或 `img[src^="data:image/svg+xml"]` 的 data URI 解码 | `page.evaluate` 取 `outerHTML` / `atob` 解码，字节级落盘 |
| `diagram_0N.png` | **同一元素在页面上的渲染结果** | Playwright 元素级截图（`locator('svg').nth(k).screenshot()`，或元素设 `width=vbW*2` 后 `browser_take_screenshot` 带 element ref） |
| `README.md` | 记录 `viewBox` / 正文位置 / `svg_source` / `png_source` | 每图一行，`png_source` 只允许 `browser-element-screenshot` 或 `local-rasterize(fallback)` |

- **顺序**：先取 SVG（原件）→ 再截 PNG（渲染件）→ 立即写 README 标注来源。页面一旦折叠或重排就截不到了，与断点续写"先落档"同理。
- **PNG 尺寸**：`viewBox * 2`；不放大到 2× 会得到模糊的 1× 图。
- **兜底**：元素已不在 DOM、或 SVG 是模板源码（见下节）必须展开时，才用 `scripts/svg2png.cjs` 本地栅格化，并在 README 写明 `png_source: local-rasterize(fallback)` 与原因。**兜底不是默认路径。**
- **验收**：每张 `.svg` 都有同名 `.png`；`.png` 尺寸 = viewBox*2；非全白（抽样非白像素 > 1%）；正文 `![...](...png)` 数 == 图数且逐个 exists。

## 图件归档：站点把图渲染成 data-URI SVG，抓原件而不是本地重绘（2026-12-05 实测）

回复里的流程图/判定树，在页面上不是 mermaid 运行时 DOM，也不是位图，而是：

    <img src="data:image/svg+xml;charset=utf-8,..." width="743" height="1267">

即前端已把图渲染成**带固定 viewBox 与绝对坐标的矢量 SVG**，再以 data URI 当图片显示。

### 为什么本地会“七歪八扭”

1. **视口截图**：图高 1,267–1,435 px，超过可视区，整页截图只能截到一段，看着像错位或截断。
2. **拿 mermaid 源码本地重绘**：mermaid 版本、主题、字体（站点 SVG 用 -apple-system / Segoe UI / Segoe UI Emoji）、dagre 间距、容器宽度任一不同都会重排；中文标签量宽差异会放大节点尺寸差，连线随之交叉。这是再创作，不是还原。
3. **字体缺失**：SVG 转 PNG 时若无 CJK 字体，文字回退会溢出或空白。

### 正确做法（三件套，缺一不算取全）

1. **正文源**：走 /backend-api/conversation 取 markdown（公式与表格不乱）。
2. **图原件**：取每个 img[src^="data:image/svg+xml"] 的 data URI，base64 或 decodeURIComponent 解码后原样写 .svg。这是字节级等于页面所见的唯一权威。
3. **预览/证据**：需要 PNG 时用浏览器按 viewBox×2 渲染后做**元素级**截图；截图只作备份，不能当图的唯一来源。

### 可直接抄的导出代码（Playwright，Node 侧触发下载，绕开无 fs 限制）

    const list = await page.evaluate(() => [...document.querySelectorAll('img')]
      .filter(i => i.src.startsWith('data:image/svg+xml'))
      .map((i, idx) => ({ idx })));
    for (const o of list) {
      const [dl] = await Promise.all([
        page.waitForEvent('download'),
        page.evaluate((idx) => {
          const img = [...document.querySelectorAll('img')].filter(i => i.src.startsWith('data:image/svg+xml'))[idx];
          const c = img.src.indexOf(','), m = img.src.slice(0, c), b = img.src.slice(c + 1);
          const svg = /base64/i.test(m) ? atob(b) : decodeURIComponent(b);
          const a = document.createElement('a');
          a.href = URL.createObjectURL(new Blob([svg], { type: 'image/svg+xml' }));
          a.download = 'diagram_' + idx + '.svg';
          document.body.appendChild(a); a.click(); a.remove();
        }, o.idx)
      ]);
      await dl.saveAs(dir + '/diagram_' + String(o.idx).padStart(2, '0') + '.svg');
    }

转 PNG：file:// 打开 SVG，documentElement 设 width=vbW×2、height=vbH×2（**SVG 文档没有 body，别去改 body.style**），再对 svg 元素 screenshot。

### 验收判据

- 每张图 .svg 字节数 > 1,500，且含 viewBox；
- .svg 数与页面 img[data:image/svg+xml] 数一致；
- 每张 .svg 都有同名 .png，且 .png 宽高 = viewBox × 2（误差 0）、非全白（抽样非白像素 > 1%）、无截断与文字溢出；
- 正文里 `![...](...png)` 的条数 == 图数，且每个目标 exists、非 http、非绝对路径；
- 归档目录同时有 README 说明来源与复现步骤。

历史样例（旧 R 目录，仅作迁移参照）：`E:\qq邮箱dsh-mcp\gpt consult qq\consult\R1..R3\answer\assets`（R1 6 张、R2 3 张、R3 2 张；编号全案连续 diagram_00–10）。新批次一律落 `consult/<组>/<批次>/<部分>/<模型slug>/answer/assets/`，不再新增 `consult/R{N}`。

#### 抓回来的 SVG 可能只是「模板源码」，必须先展开再栅格化（2026-12-06 实测）

站点吐出的 `<svg>` 里常混着前端模板语法。直接丢给 sharp / cairosvg 会报 `Opening and ending tag mismatch: svg line 1 and text`，或者"渲染成功"但图是空的：

- `{#each [{x:4,w:100,t:"DSH Captain"},…] as a}` / `{#each … as a,i}`（带索引）/ 块内 `{a.x+a.w/2}`、`{n.t==="lost"?"#d97706":"#64748b"}`；
- **属性无引号**：展开成 `x=4 y="5"` —— XML 要求属性值带引号，不补引号就解析失败；
- **模板字符串**：`d={\`M${a.x1} ${a.y} H${a.x2}\`}` —— 反引号里的 `${}` 会把朴素正则切碎；表现是**箭头、连线整段消失**，图看着"出来了"其实缺内容（时序图只剩竖线就是这个症状）。

处置（脚本已随技能分发，花括号配对扫描 + each 展开 + 属性补引号 + 模板串求值）：

    node "<skill>/scripts/svg2png.cjs" <目录或文件…> --scale 2

- 产物：同名 `.png` + `.render.svg`（展开后的中间件，只用于排查，不进正文、不进引用）；
- 报 `[RESIDUAL TEMPLATE]` 说明还有 `{#each}`/`{#if}` 没展开 —— 图不完整，不算通过；
- 依赖 `sharp`（脚本优先用 DSH 内置 `node_modules`，再回落全局安装）；
- 自检三件：① 尺寸 = viewBox×2；② 抽样非白像素 > 1%（全白=没渲染出来）；③ 目视检查——**时序图必须看得见箭头**，只有竖线就是模板串没求值。

### 正文引用图：用相对路径，且**图源码必须留在原地**（2026-12-05 用户定规，硬约束）

归档正文（`<组>-<部分>_原文.md`，如 `GPT-P2_原文.md`）里每张图写成**指向 PNG** 的相对链接，**紧贴该图源码块之前**，源码原样跟在下面：

    ![图 5　文件格式判定树](assets/diagram_04.png)

    <box border radius="lg" padding={2}>
      <svg viewBox="0 0 340 650" ...>
      ...（原样保留，含占位符 {n.t} 与缩进）
    </box>

三条不许：

1. **不许用图片替换 `<box>/<svg>` 源码。** 图是渲染产物，源码是唯一可复现、可修改的原件；删掉源码等于把可编辑资产降级成截图（用户 2026-12-05 明确要求保留）。
2. **不许留绝对路径**，也不许写 `../../R1/...`；基准是正文目录，统一 `assets/diagram_0N.svg` + `assets/diagram_0N.png`，跨轮共用时复制副本到本轮 `assets/`。
3. **不许重排源码**：插入只在块前加一行引用，源码零改动。
4. **不许只交 SVG 不交 PNG**（2026-12-06 用户定规）：SVG 是原件，PNG 是阅读件；很多编辑器/预览器不渲染内联 SVG，只给 `.svg` 等于给了个打不开的链接。每张图必须成对产出，正文引用 PNG，验收数的是 PNG。

对齐与编号：

- 映射按 **viewBox + 图内文字 + 最近标题** 三重对齐，不按出现顺序盲配；一个 `<box>` 内含两个 `<svg>` 时产出两张图（如 320×53 的 format / header 字样）。
- 编号全案连续：R1 图 1–6（diagram_00–05）、R2 图 7–9（06–08）、R3 图 10–11（09–10）；新轮从上一轮末号续。

回填（插入而非替换）：

    import re
    p = r"...\consult\GPT\<批次>\<部分>\<模型slug>\answer\GPT-P2_原文.md"
    lines = open(p, encoding="utf-8").read().split("\n")
    out, gi, in_f = [], -1, False
    for i, l in enumerate(lines):
        if l.startswith("```"): in_f = not in_f
        if not in_f and re.match(r"^<box\b", l):
            svgs = 0
            for k in range(i, min(i + 40, len(lines))):
                if k > i and re.match(r"^<box\b", lines[k]): break
                if "<svg" in lines[k] and "viewBox=" in lines[k]: svgs += 1
            if svgs:
                gi += 1
                out.append("")
                out += ["![%s](assets/%s.svg)" % (c, f) for c, f in PLAN[gi]]
                out.append("")
        out.append(l)
    open(p, "w", encoding="utf-8").write("\n".join(out))

### 验收判据（图片相对引用 + 源码留存）

1. `grep -c '!\[' 正文.md` == 该轮页面 `img[src^=data:image/svg+xml]` 数；
2. `grep -c '<svg' 正文.md` **回填前后相等**（源码零删除）；
3. 每个 `![](...)` 指向的文件 `os.path.exists` 为真；
4. 编号连续、无重号；重复整段必须删（去重按整条消息身份，不按前缀长度猜）；
5. 每轮 `assets/README.md` 写明来源（data URI 解码）、viewBox、对应正文标题。

> 2026-12-05 的教训：早先把 `<svg>…</svg>` 直接替换成图片并断言 `<svg` 数为 0，源码被删；同一次回填还把重复段当正文插了两份（R1 出现两份第 1 部分、图注"重出"）。改为「从 conversation JSON 原始消息拼装 + 只在块前插图 + 核对源码数不变」后，两个问题同时消失。

## 渠道分工：默认 GPT-6.2，文本与公式密集任务多切 Gemini（用户 2026-12-02 定规，当日二次修订）

站点 `https://share.zhangsan.cool/` 的模型选择器是 composer 里的 `button.__composer-pill`。
**它是展示控件，不能靠真鼠标点开**：真鼠标点会同时弹「站点功能菜单」（Back Home / Upgrade /
Notice / Refresh / Theme / Custom Instructions / Export Chat）与模型 popover，`element.click()`
只弹站点菜单；`GPT-6.2 Instant` / `GPT-6.2 思考更充分` 也不是 button，而是 `div.__menu-item`
（`class=""`、无 `data-testid`，按 button / `[role=menuitem]` / `data-testid` 查一律 `n=0`）。
唯一可行的点法是第 5 条的 JS 指针序列；省略这一步就会「以为切了、其实还在原模型」。
可选档位：`GPT-6.2 Instant` / `GPT-6.2 思考更充分` / `极高` / `更多模型` / `Work` /
`画图系列` / `Gemini 系列` / `降AI智能体` / `国产模型系列`。

**两个渠道不是等价物，选错渠道会白烧一轮：**

| 维度 | GPT-6.2 | Gemini |
| --- | --- | --- |
| 长附件（zip / 多文件包） | 稳定接收，39 KB 的咨询包无压力 | 实测三次全被「本轮响应中断」终止 |
| 长 prompt（> 5 K 字符） | 稳定 | 同样易中断 |
| 纯文本理解与中文长文写作 | 强 | **更长于此项**，同长度文本的文风与语感常更好 |
| 综合推理 / 代码 / 结构化输出 | **更强** | 较弱 |
| **长文本公式 / LaTeX 保真** | 可用；长稿后半段偶有半截定界符 | **明显更好**：`$$` 成对、编号连续、`cases` / `aligned` 结构不飘 |
| 会话稳定性 | 高 | 低（本站 gemini 后端频繁断流，症状与兜底见下节「稳定性权衡」） |

**硬性纪律：**

1. **默认走 `GPT-6.2`；纯文本任务不必回避 Gemini，该切就切**（用户 2026-12-02 二次定规：
   「可以多使用 Gemini 模型，虽然不太稳定，但是好用，长文本下公式特别齐整，而且标准」）。
   不再要求「≤ 3 K 字符」这个前提——长文本恰恰是它的强项。三类任务主动切 `Gemini 系列`：
   - **公式 / LaTeX 密集的长稿**：推导、分节编号、`cases` / `aligned` 成串 —— 长文本下
     Gemini 的公式**特别齐整、标准**（定界符成对、编号连续、宏结构不飘），这是它相对
     GPT-6.2 最稳的优势项，也是新增这条纪律的直接原因；
   - **长文语感**：综述、章节成稿、中英润色，同长度下文风更接近人写；
   - **一轮试错**：只要快，走 `gemini37`（`gemini-3-flash-2`）。
   仍然**留 GPT 的三处**：带 zip 附件、> 5 K 字符的超长 prompt、硬推理 / 代码 / 严格
   结构化输出（中断率见上表）。用 Gemini 的代价与兜底见下节「Gemini 稳定性权衡」。
2. **同一渠道连续失败 2 次就换渠道**，禁止在同一渠道反复重传同一份包。
   2026-12-02 实测：zip 重传 2 次 + 纯文本直贴 1 次，三次全部是 Gemini 后端中断
   （`len=0` + 页面「本轮响应中断，已保留接收到的内容。可以重新生成一版。」），
   **与附件大小、提示词长度都无关** —— 那是渠道问题，不是打包问题。
3. **换渠道等于换会话**：模型切完会弹「上下文确认」挡板，点 `a.context-confirm-ok`
   （文本「确认，开启新对话」）后会跳到一个**新 conversation id**，此前的上下文与附件
   **全部不延续** ⇒ 必须按下一节「每问必附整包」重新上传，并在 `DELTA.md` 里写明
   「本轮换渠道重问，问题与前次相同」。
4. 需要交叉验证时，同一问题两渠道各问一次：**以 GPT 的回答为准，Gemini 作对照**，
   两者的差异写进 `DELTA.md` 的「渠道差异」小节，不要混成一份结论。
5. **切模型分三步，第三步不能省：开菜单 → JS 派发指针序列 → 创建新对话（用户 2026-12-02 纠正）。**

   **第一步 开菜单**：真鼠标点 `button.__composer-pill`（它是真按钮，鼠标点有效），
   弹出 `z-50 popover`，里面有 `GPT-6.2 Instant` / `GPT-6.2 思考更充分` / `极高` /
   `更多模型` / `Work` / `画图系列` / `Gemini 系列` / `降AI智能体` / `国产模型系列`。

   **第二步 选模型 —— 必须用 JS 派发完整指针序列，真鼠标点击一定失败**：

   ```js
   const el = [...document.querySelectorAll('.__menu-item')]
     .find(n => ((n.innerText || '').replace(/\s+/g, ' ').trim()).indexOf('GPT-6.2 思考') === 0);
   const b = el.getBoundingClientRect();
   const opt = { bubbles: true, cancelable: true, clientX: b.x + b.width / 2, clientY: b.y + 8, button: 0 };
   el.dispatchEvent(new PointerEvent('pointerover', opt));
   el.dispatchEvent(new PointerEvent('pointerenter', opt));
   el.dispatchEvent(new PointerEvent('pointerdown', opt));
   el.dispatchEvent(new MouseEvent('mousedown', opt));
   el.dispatchEvent(new PointerEvent('pointerup', opt));
   el.dispatchEvent(new MouseEvent('mouseup', opt));
   el.dispatchEvent(new MouseEvent('click', opt));
   ```

   为什么真鼠标点不动：菜单里 `更多模型` 的矩形 `[891,555,241,36]` 与 `GPT-6.2 思考更充分`
   的 `[891,487,152,51]` **在 y=555…538 处互相打架**，`elementFromPoint(967,560)` 命中
   `更多模型`、`(967,550)` 命中外层 `div.flex.flex-col`；即使点上四分之一 `(967,542)`
   pill 也不变。**坐标点击靠不住，只认元素派发。**

   **`更多模型` 二级页走不通（实测，别再试）**：`更多模型` / `Work` / `画图系列` /
   `Gemini 系列` / `国产模型系列` 都是子菜单入口，点进去要选具体版本；本项目自动化在
   二级页里**点不动子项**（与本文件 L318 的旧记录一致，`oai-last-model-config` 也不反映
   选择结果）。**能脚本化切换的只有一级页直接可见的两项**：`GPT-6.2 Instant`（快速回复）
   与 `GPT-6.2 思考更充分`（要写的 code 选后者）。要换到别的系列，先手动在浏览器里切一次，
   切完确认 pill 变了再把对话交给自动化。

   **第三步 创建新对话**：`page.goto('https://share.zhangsan.cool/')`（首页即新对话），
   等 5 s 再读 pill。模型是**新对话级**设置：`page.reload()` 刷新旧对话无效、不新建对话
   也不显示新值 —— 都不是"没选中"，只是当前对话不采用。

   **发送**：发送键用 `aria-label` 或 `data-testid` 匹配 `/send|发送/i` 后取**最后一项**，
   再轮询 `aria-disabled === "false"` 才点（附件 chip 挂号前它一直是 `"true"`，读一次就判
   会把"还没传完"误判成"发不出去"）。本会话实测 `(1208,404)`、`aria-disabled="false"`。
   负对照：`pre` 里 `aria-label="复制"` 的按钮是**代码块复制**，不是消息复制。

6. **成功判据只看 pill 文本变化，不看弹层关没关。** 实测从
   `gemini-4-carbon`（一整串）变成 **`6.2极高`**（`innerText` 为 `"6.2\n极高"`，
   `textContent` 为 `"6.2极高"`，**没有 `GPT-` 前缀**，前缀是站点的省略显示，不是切换失败）。
   派发成功后 `popover` 计数从 1 变 0；若仍是 `gemini-4-carbon` 且 popover 仍开着，才是没选中。

### Gemini 稳定性权衡：具体表现 → 判据 → 兜底阶梯（2026-12-02 实测，用户当日二次定规）

**为什么值得忍。** 用户的判断是「虽然不太稳定，但是好用，长文本下公式特别齐整，而且标准」。
这不是偏好问题，是可核对的强项：同一份公式密集的长稿（推导 + 分节编号 + `cases` / `aligned`），
Gemini 交回的 `$$` 成对率、编号连续性与宏结构完整度都高于 GPT-6.2；代价是它随时可能断。
所以正确姿势是**「拿它的强项 + 自带兜底」，不是「赌它这轮不挂」**。

**不稳定的具体表现（每条都带可观测判据，别凭感觉）**

| # | 症状 | 现场判据 | 是否算失败 |
| --- | --- | --- | --- |
| 1 | 发送即断 | 轮次文本 `len=0`，页面出现「本轮响应中断，已保留接收到的内容。可以重新生成一版。」 | 是，原样重发 1 次 |
| 2 | 带附件 / 超长 prompt 高概率断 | 39 KB zip 实测 3/3 全断；> 5 K 字符纯文本同样；与提示词内容无关 | 是，换渠道或拆问 |
| 3 | **半截截断（最危险）** | `stop` 按钮已消失、文本不再增长，但最后一个 `$$` 没闭合、`\begin{cases}` 无 `\end{cases}`、或编号停在「（3）」中间 | 是，**假完成**，不许当答案落盘 |
| 4 | 切换没生效 | pill 仍是 `gemini-4-carbon`；或「更多模型 → Gemini 系列」二级页点不动 | 是，按第 5 条重切 |
| 5 | 长会话漂移 | 同一 conversation 多轮后开始混语言 / 丢前文 / 复述旧结论 | 是，新建对话重问 |

**判据（收到就先验结构，再谈内容）**

- 公式：`strip_code()` 之后 `$$` 计数为偶、`\(` 与 `\)` 成对、`\begin{X}` 与 `\end{X}` 每个 X 计数相等；
- 结构：该有的编号连续（1…n 不缺号），末段是收束句而不是半个公式；
- 全文：字符数 > 同轮 `innerText`（DOM 复制通路），且 pipe 表行数 > 0（表格没散架）。

这三条已含在 `Phase 3` 的四判据里，**Gemini 这轮必须逐条跑**，不能只跑「长度两次不变」就收工。

**兜底阶梯（按序，别跳级）**

1. **原样重发 1 次**：提示词与附件都不动，先排除瞬时断流（症状 1 大多这一下就好）。
2. **拆问**：把长 prompt 按 `Q1…Qn` 拆成 ≤ 3 K 字符的多轮，逐轮取文；公式题单独成轮，
   不要和长文混在一条里。
3. **降档**：`--model gemini37`（Gemini 3.8 Flash）跑短问与试错；`pro` 只留给确实需要长稿的那一轮。
4. **换渠道**：同题 ≥ 2 次失败 → `gpt-6-2-thinking`，并在 `DELTA.md` 写「Gemini 失败 n 次 +
   已拿到哪些片段 + 换渠道原因」；不许静默降级，也不许把换模型说成「优化」。
5. **公式必须齐但 Gemini 起不来**：用 GPT-6.2，提示词显式要求「公式给到可复算程度、
   每个 `$$` 自成块、编号连续」，回来后本地跑一遍公式配对校验再采用。

**取文兜底不变**：Gemini 的回复同样走 DOM 原生复制（单轮）或 `/backend-api/conversation`
（全量）；但要**先判截断、再判失败**——半截稿在结构判据上一定挂，别等写进正文才发现公式少半个。
机械判据（五种断法各自的可观测信号、结构校验清单）见 `references/browser-chain.md` **Trap 14**。

### Gemini 通道（⛔ **2026-12-02 起暂停使用，不再派活**）：先探针判活，再谈 prompt 与附件（保留作恢复后的操作手册）

> **用户决定（2026-12-02）：Google Gemini 通道目前太不稳定，暂停使用，不要再把任务派给它，避免浪费时间。**
>
> - **默认动作**：方案类任务只跑 GPT 一轮（`GPT-6.2 思考更充分`，pill `6.2极高`），在 `COMPARE.md` 位置写明「单通道交付：Gemini 通道暂停（用户 2026-12-02 决定），未做双稿对比」，不要因为少一稿就拖住交付，也不要自己补一份「假对比」。
> - **不要重试**：不再做探针、不再拆短问、不再分包投递；看到别处文档写「先探针判活」也不代表可以开工——本行为准。
> - **恢复条件**：只有用户明确说「恢复 Gemini / 可以用谷歌了」才重新启用；恢复后先跑 8 字符探针（下文），过了才派活。
> - **本节其余内容全部保留**：仅作恢复后的操作手册与故障判据，不是当前可执行流程。
> - 同步约束：`C:\Users\<you>\.dsh\AGENTS.md` 的「Gemini 通道」节与本处同源，改一处须同步另一处。

**这条最重要：开工第一件事是探针，不是读规则。** Gemini 通道会整体性失效（上游侧挂掉），
此时任何 prompt、任何附件、任何轮次都断，且报错长得跟「内容超限」一模一样。
不做探针就会把「通道挂了」误判成「prompt 太长」，然后白烧几十轮。

**探针（8–10 字符，新对话，不带附件）**

```
用一句话回答：1+1 等于几？
```

| 结果 | 判定 | 下一步 |
| --- | --- | --- |
| 正常答出 | 通道活着 | 按下面的经验投递，仍要每轮判 err |
| `len=0` + 错误条「本轮响应中断…gemini-4-carbon」 | **通道当前不可用** | 停止重试，换 GPT 或告知用户等恢复；不要拆问、不要改 prompt |

2026-12-02 17:0x 实测：连续 10+ 轮全断（长 prompt、短 prompt、带附件、不带附件各若干），
最后用 8 字符无附件问题对照，**同样断** ⇒ 当轮失败原因是通道不可用，与内容无关。

**一次被推翻的归因（记住它，防重犯）**

先前把连续中断归因为三条「硬上限」（zip 单文件截断 / prompt ≥600 字符 / 同会话第 3 问），
并按此改写了提示词策略。随后 8 字符对照把三条全部推翻——它们**都不是充分原因**。
真实关系是概率性的、且被通道可用性淹没：

| 观测 | 现象 | 能否作为规律 |
| --- | --- | --- |
| 8 字符、无附件 | 断（通道不可用时） | 不能 |
| 45–90 字符短问 | 有成功（2,000–3,000 字符回答），也有失败 | 不能 |
| 571 / 610 字符 | 断，`len` 停在 500–600 后归 0 | 弱 |
| 674 / 1,169 字符 | 3/3 断 | 弱（同期通道也不稳） |
| 带 39 KB / 16 KB zip | 3/3 断 | 弱 |

**唯一能确证保留的两条**

1. **zip 内单个文件约 2,500 字符处被截断**（作用在解压后的单文件，不是 zip 总量）。
   证据是 Gemini 自述只看得到 `QUESTION.md` 前 ~2,500 字符，且换成 5–8 个小文件后能报出全部文件名与关键数字。
   对策：按节切多文件，每份 ≤2,400 字符，`00_README.md` 排第一写阅读顺序。
   纪律：**不要用压缩率取胜**，压到 1 KB 也没用，上限作用在单文件长度。
2. **中断判定顺序：先读 err，再读长度**。中断的特征是「`stop` 消失 + 长度不再增长 + 出现错误条」，
   只看 stop 与长度会把中断误判成完成。

```js
const err = [...document.querySelectorAll('[class*="error"], [role="alert"]')]
  .map(e => e.innerText || '').filter(t => t.includes('中断') || t.includes('失败'))[0];
if (err) break;   // 立刻落盘已收到部分，别等
```

中断原文固定：`本轮响应中断，已保留接收到的内容。可以重新生成一版。`（尾随 `gemini-4-carbon`）。

**投递策略（通道活着时的经验值，不是硬阈值）**

- 短问优于长问：一句话一个交付物（「写 X.Y 的正文：①…②…③…」），长问失败率明显高；
- 每问后都判 err；连续 2 问失败即触发探针，探针失败就走换渠道；
- 附件走小文件包（见上），上传后先确认 chip 文本含文件名，再发送；
- 读全验证：问「附件共几份文件？把 k3 与 k6 的值报出来」，答对份数 + `k3=0.322521` + `k6=0.447513` 才算读到。

**两通道不是同一个模板改几个字**

| | GPT-6.2 思考 | Gemini（活着时） |
| --- | --- | --- |
| 单轮 prompt | 500–1,200 字符，单部分一次成文 | 短问，一问一交付物 |
| 附件 | 16 KB zip 整包可读 | 单文件 ≤2,400 字符，必须拆包 |
| 实测产量 | 单部分 5–12 万字符 | 单问 1–3 千字符 |

**教训**：把给 GPT 的长 prompt 直接丢给 Gemini、断流后按「内容超限」反复改 prompt，是本轮最大的时间浪费。
**先探针、再归因；探针不过就换渠道**，这条比任何阈值都值钱。

### 方案类任务必走双通道：GPT 跑满一轮 → 再开新对话切 Gemini 跑满一轮 → 两稿对比取用（用户 2026-12-02 定规；**Gemini 暂停期间降级为单通道，见下方例外**）

> **⛔ 例外（2026-12-02 用户决定，优先于本节其余条款）**：Gemini 通道太不稳定，已暂停使用。
> 暂停期间**只跑 GPT 一轮**，不要再为凑双稿去开 Gemini；在 `COMPARE.md`（或方案末尾「交付说明」）写一句
> 「单通道交付：Gemini 通道暂停（用户 2026-12-02 决定），未做双稿对比，结论仅经本轮结构与证据自检」。
> 缺一稿不构成延期理由，也不许自己伪造一份「另一稿」。恢复条件见「Gemini 通道（⛔ 暂停使用…）」节。

**适用范围**：一切「生成方案 / 写正文 / 出技术路线 / 设计评价口径」的咨询（R2 及以后的每一部分都算），
不只本项目的 GPS 选城。纯查证、单点语义确认不必双跑。

**顺序是硬的，不许并发、不许中途切**：

1. **先 GPT，跑满一整轮**：`GPT-6.2 思考更充分`（pill 显示 `6.2极高`）投完整包 + 完整 prompt，
   一直轮询到「`stop` 消失 **且** 末条 assistant 文本长度连续 2 次 ≥60 s 不变」，取全文落盘、跑完
   四判据，才算这一轮结束。
2. **再 Gemini，另起新对话**：`page.goto('https://share.zhangsan.cool/')` 新建对话 → 切模型 →
   重新上传同一份 zip → 投同一议题（提示词开头加一句「同一份材料已同时发给另一个模型做独立作答，
   两稿会逐条对比后取用，请独立判断、不要猜测或迎合另一稿」）→ 同样跑满、同样取文落盘。
3. **两稿对比采用**：逐条对照（结论 / 数字 / 口径 / 反驳点 / 可借鉴项目），分歧处回到仓库证据裁定，
   写进 `consult/COMPARE.md`（单批次）或 `consult/<批次>/COMPARE.md`（多批次）：一致的直接采用；不一致的给出「采谁、依据哪条证据、
   另一稿错在哪」；两稿都缺的列为下一轮问题。**不许把两稿揉成一份无出处的合稿。**

**为什么不能中途切**：站点模型是**新对话级**设置（第 5 条第三步），切换必然产生新 conversation id，
旧对话的上下文与附件全部不延续；中途切 = GPT 写一半被丢掉 + Gemini 从零重来，等于烧两轮拿半份答案。
用户原话（2026-12-02）：「不要 GPT 方案还没有出完，中途就切谷歌了，这不行因为它这个切换模型有要求，
要创建新对话。」

**两渠道各自的交付物分开存放**，便于回放与追责：

```
consult/GPT/<批次>/<部分>/<模型slug>/answer/GPT-<部分>_原文.md
consult/Gemini/<批次>/<部分>/<模型slug>/answer/GEM-<部分>_原文.md
consult/COMPARE.md          # 单批次；多批次放 consult/<批次>/COMPARE.md
```

**已知分工**（同「渠道分工」表，双跑时按此预期差异）：GPT 强在附附件、超长 prompt、硬推理与结构化输出；
Gemini 强在长文语感与公式 / LaTeX 齐整。所以「方案骨架与可行性」多采 GPT，「正文成稿与公式排版」
多采 Gemini，但**每一条都要有对比记录，不许默认**。

### R2 阶段目标与交付判定（用户 2026-12-02 定规，覆盖所有工作区）

**目标一句话**：在 R1 结果基础上完善「建设标准体系」；**R2 落成之后要能据此选定一个试点城市并直接开工**，不是再产出一份分析。

- 用户原话：「等到谷歌生成方案的时候，要明确目标，目前是在 R1结果的基础上,完善建设标准体系，然后我希望，到 R2落实之后 就能选出一个标准城市来了。然后就可以开始做了。所以 R2 的交付判定要加一条：能据此选定试点城市并直接开工。」
- **新增交付判定（缺此条 R2 不算完成）**：
  1. **可执行的选城结论**：选哪个城市（候选 340100 合肥 / 340200 芜湖 / 340300 蚌埠或新筛城）、依据哪几维与哪条硬约束、是否满足 `p_rank1 ≥ 0.80` 的排序稳健性；不满足时给降级结论「按现有证据只能排除哪些城市」。
  2. **开工最小闭环清单**：责任主体、首批设施点位与容量、车辆与班次、数据补采项（缺源图层及补采方式）、验收指标与阈值、里程碑与回滚点。
  3. **阻塞项显式化**：缺数据 / 缺审批 / 缺预算 / 缺口径逐条列出，给补齐路径与前置时间，不许藏在正文里。
- **投喂要求**：问 GPT 第 6、7 部分时要求与本条对齐，合成时单列一节「R2 选城与开工判定」；问 Gemini 时 prompt 开头必须写清目标与三条判定，并注明「所有结论服务于选城与开工，不写与决策无关的泛化论述」。

### R2 第二目标：把文献体系打牢，产出彻底（可核查）的文献综述报告（2026-12-02 用户定规，覆盖所有工作区）

**目标一句话**：R2 不只要出选城与开工方案，还要**按方案步骤把文献体系彻底打牢**，最终产出「彻底的文献综述报告」——不是十几篇随手引用，而是能支撑每条断言、能反查、能交接给评审的完整文献底座。

- 用户原话（2026-12-02）：「谷歌生成方案的时候还要确定另外一个目标，能够把文献体系彻底打牢，根据方案步骤，能够产出彻底的文献综述报告。」
- **交付判定（与「选城开工」并列，缺此条 R2 不算完成）**：
  1. **检索协议可复现**：数据库与检索式（Web of Science / Scopus / CNKI / Semantic Scholar / arXiv / Google Scholar）、时间窗、语言、去重规则、纳入/排除标准、PRISMA 式流程计数（检索命中 → 去重 → 题摘筛选 → 全文筛选 → 纳入）。
  2. **断言—文献映射表**：方案里每条关键断言（口径、参数、指标阈值、方法选择）都要挂 1–3 条文献，标注「支持 / 部分支持 / 冲突 / 无文献」，冲突的要写清分歧点与采信理由。
  3. **分类框架**：按方案自己的步骤分层（问题定义与口径 → 网络与可达性 → 选点与容量 → 不确定性与鲁棒 → 工程实现与验收 → 政策与标准），每层给代表性文献、演进脉络、尚未解决的空白。
  4. **缺口与二手证据清单**：明确哪些断言只有本仓证据、哪些只有行业报告/标准（非同行评议）、哪些完全无证据；二手来源给权威级别（Tier A/B/C）。
  5. **可交接的产物**：`references.bib`（或 `.ris`）+ 综述正文（分节、带引用编号）+ 映射表 CSV + 检索日志；每条给可访问标识（DOI / 报告号），拿不到全文的标「摘要级」并给本校可及路径（`ahnu-library-access`）。
- 对 Gemini 那一轮的提示词要求：开头同时写清**两个目标**（选城开工 + 文献体系），并要求「综述部分按方案步骤组织，不许写成泛泛的研究现状罗列；每条文献说明它支撑了方案的哪一步」。
- 对 GPT 那一轮的要求：第 7 部分的文献综述合龙要与本条对齐；合成完整方案时附「断言—文献映射表」与「检索协议」两节。
- **纪律**：不许编造 DOI、作者、年份、期刊；不确定就写「无证据」；引用格式统一（默认 GB/T 7714，可切 IEEE/APA）。

### 断点续写：先落档，再粘最后一小节原文当锚点（用户 2026-12-02 定规）

- 见到 `网络传输中断` 的同一刻就导出该条 `innerText` 落盘（`browser_evaluate(..., filename=...)`），
  文件头写 conversation id / 取回时间 / 字符数+sha256。**晚一点就取不到**：页面重排后旧气泡从 DOM 消失，
  服务端又没入库（实测 34,626 字符残稿在 API 里查不到）。
- 续写 prompt 只发「锚点 + 下一个标题 + 硬要求」，明确「不要重写已完成小节」；
  锚点必须是**最后一个小节的原文整段**，不是摘要、不是标题列表。
- 续写同样要重发完整 zip 并做三校验；回来先与断点文件拼装，再扫小节号连续性（重复删旧、跳号补问）。

### 每轮追问也必须重发同一份 zip，并在发送前校验字节数（用户 2026-12-02 定规）

- 「继续第 N 部分」「按上一条改」「再补一节」都属于新一轮，**必须重新 `setInputFiles` 上传完整 zip**；
  不许沿用上一轮已上传的附件，也不许只发文字追问。
- 发送前三条校验，缺一不进轮询：① composer 内出现附件 chip 且文件名与本地一致；② 本地 `stat` 字节数
  与上传前记录相等；③ 发送键 `aria-disabled` 轮询到 `false`。
- prompt 固定加一句「全部材料以附件为准；附件未覆盖处请显式标注『无证据』，不得自行假设或补造数据」。
- 完成判据：`stop` 消失 **且** 本轮 assistant 文本长度连续 2 次（间隔 ≥60 s）不变。新轮 bubble 挂载前，
  `[data-message-author-role="assistant"]` 末项是上一轮，会出现长度假稳定 —— 只按长度判会提前收工。

## 强制：每轮都必须附**完整压缩包**（用户 2026-10-16 明确要求）

**每一轮咨询都必须附带一个完整的压缩包** —— 不是可选项，也不接受"事实内联就够了"。

- 包必须**自洽完整**：回答该轮问题所需的全部材料都在包里，对方不必再向你要东西；
- 项目类咨询应把**交付包/相关产物**一并装入，让对方能自己读，而不是只看到转述；
- **包里必须有 `DELTA.md`（每次现写）**：自**上一轮咨询**以来的增量与更正 —— 新量测、新反例、
  新产物，以及**你上次告诉它的结论后来被你自己推翻**这件事（那是最该让它知道的一条）；
  确实没有增量 ⇒ **显式写一句「本次相对上一版无增量」**（**「没有」与「忘了」必须分得开**）。
- 上传根：`E:\py\浏览器MCP`（或其下级目录）—— 文件不在这些根下**传不上去**；
- 附上之后必须在 **DOM** 里确认附件 chip 存在
  （`[...document.querySelectorAll('button')].map(b=>b.getAttribute('aria-label')||'').filter(l=>/移除文件/.test(l))`），
  **快照不算数**（Trap 3）；
- 附件在场时**发送键会先保持禁用**（文件还在后端处理）⇒ 必须**轮询**等
  `aria-disabled === "false"`；读一次就判会误判成"发不出去"而白白放弃（R10 实测踩过）；
- ⚠️ **每一次询问都重新附上完整包 —— 包括同一轮内的追问与 re-ask。**
  （原话「同一轮内的追问不必重新附件」**已作废**：**re-ask 不保证还在同一个对话里** ——
  站点会丢上下文、会把旧会话重定向回 `/home`，也可能被人在**别处新开一个对话**重问；
  一旦落在新对话里，那份「它应该记得」的上下文**等于不存在**。即便真在同一对话里，
  附件记忆也不可靠：它可能记得「有这个包」，却记不住里面的字段表与阈值。）
- ⚠️ **包里必须带上「新的东西」** —— 见下一项 `DELTA.md`。

⚠️ **与 Trap 9c 的张力，及用户的裁定**：`references/browser-chain.md` 记录过
「大请求 × 附件 ⇒ 空答案」（两例复现）。**用户已裁定附件是强制项**，
所以控制空答案的手段改为**收窄请求**（一轮一项 + 显式声明本轮不写什么 + 给篇幅上限），
而**不是**去掉附件。若某一轮仍是空答案：先按 Trap 9b 的判据确认（`.markdown` 正文只有开场白），
再**拆得更窄后重发，并重新附上完整的包**。

## 强制：每轮 prompt 必须带**固定上下文前缀**（用户 2026-12-01 明确要求）

附件解决「它能不能读到材料」，前缀解决「它还记不记得前面说了什么」。**两者都要，缺一不可。**

- 每轮（含追问、re-ask、换对话重问）在**正文最前面**贴四段前缀：**A 锚点声明 → B 完整方案原文 → C 关键进度 → D 本轮问题**；
- **B 段是完整原文，不是摘要**：来源 `docs/plan/R1-方案原文.md`（跳过三行元信息头），逐字贴，末尾附正文 sha256 前 16 位供下轮核对；
  若通道长度不够，先报「原文 N 字符 / 通道上限 M」，由用户决定拆轮或换通道，**不得自行摘要**；
- **C 段必须可复查**：最近 12 条 `progress.md` 记录 + `git log -1 --format=%h` + 方案总览「仍待执行」清单；取不到写「未取到」，不写推测；
- **D 段禁止篇幅限制**：不出现「不超过 N 字 / 简明扼要 / 只给结论」，改为要求「完整推导、可复算、逐条给证据级别、篇幅不限」（限字数会降智，全局规则）；
- 生成方式（唯一入口，别手搓）：

```powershell
cd 'E:\py\GPS cycle'
C:\python\python3-12.3\python.exe -X utf8 `
  'C:\Users\<you>\.dsh\skills\gpt-consult\scripts\build_consult_prompt.py' `
  --question question.md --round 8 --out prompt.txt
```

  脚本打印 `anchor_ok / plan_chars / plan_sha16 / declared_sha16 / progress_entries / pending_items / prompt_chars / sha_match`，
  **`anchor_ok=True` 且 `sha_match=True` 且退出码 0** 才允许发送；`--dry-run` 只核对不落文件；
- 规范正文：`docs/standards/consult-context-prefix.md`（四段表、六条硬规则、五项断言）。与本节冲突时以本节为准。

## When to use

- The question is about **external semantics** you cannot read out of this repo:
  an engine monitor's meaning, a flag's real effect, a library's contract.
- You have **measurements that contradict each other** and cannot explain why.
- You have **ruled out** your own hypotheses with experiments and need a
  genuinely independent one.
- A design trade-off where a survey of standard practice is worth more than
  another experiment (e.g. "what is the idiomatic way to do X in <engine>").

## When NOT to use

- The answer is in the repo → **read it**. Grep first.
- One more controlled experiment would settle it → **run it**. This skill is
  for *after* that, not instead of it.
- The question is really "please decide for me" → the project's own rules
  decide; a consultation must not.
- Anything that would end up inside `runtime/`, a schema, a gate, or a claim.

## 人类负担上限（硬约束 — 用户 2026-11-08 裁定）

**人类不做批量审核。** 用户没有时间、也没有预算去逐条看数据、逐行核对结果、人工比对清单。

⇒ 「请你确认这 30 条」「帮我核一下这版对不对」「把这些结果过一遍」**一律不许出现**。
凡是要**逐条**判定的事，必须写成脚本由 agent 自己跑（断言、diff、覆盖率统计、schema 校验、
一致性扫描），报告的是**脚本的结论 + 未命中/异常清单**，而不是一份交给人类的问卷。

人类只保留三种角色（仅此三种）：

1. **二值/单选决策**——一次只问一句，给推荐项（「上 A 还是 B」）；
2. **agent 物理上拿不到的东西**——路径、账号、授权、重启一次应用；
3. **交付前的整体观感确认**——最多一屏或一图，不是一叠清单。

需要第四种（例如「帮我把这 200 条人工过一遍」）⇒ **说明这个方案不合格**，改设计：
拆成可自动判定的子集，或承认该部分无法验证、写进日志的 open question，**交给人不做**。
宁可让 agent 自行判定并在日志里写明依据，也不要停下来等人类逐条确认。

## Phase 0 — Prove you are actually stuck (mandatory)

Before opening the browser, write down (in your own scratch notes, not the log):

| field | required content |
| --- | --- |
| the question | one sentence, no "maybe"/"should we" |
| what you already ruled out | **each with the measurement that ruled it out** |
| what you measured | the numbers, as a table, with n and the exact command |
| why the repo can't answer it | which file you read, and what was missing |

If any row is thin, **stop** — you are not stuck, you are early. Most "I'm
stuck" moments in practice were one grep away.

> Worked example: `physics_ms` looked like "physics is slow". One A/B (only
> `--fixed-fps` toggled) proved it was the *tick period*. That was not a GPT
> question — it was a 40-second experiment. The GPT question came **after**,
> about a *second* quantity whose semantics stayed unknown even after
> measuring: it was bit-identical across 120 samples in four separate runs.

## Phase 1 — Build the evidence package

A good package makes the question **checkable** by the reader. Contents:

```
QUESTION.md          the question, the data table, what is ruled out, numbered asks
DELTA.md             what is NEW since the last consultation: new measurements,
                     corrections to what you last told it, new artefacts, new
                     counter-examples. If genuinely nothing, write that sentence —
                     never omit the file (nothing vs forgot must differ).
raw/*.json           the raw measurements (SLIM them — strip replays/logs)
src/…                the exact files that PRODUCE the quantities in question
contract/…           whatever defines the thresholds (so they can see the intent)
```

Rules learned the hard way:

- **Slim the raw data.** A full run report can be 3 MB of replay; the
  `diagnostics` + `streaming` sub-objects were 15 KB and carried everything.
  Strip and re-save, then say in `QUESTION.md` what was stripped.
- **Include the code that produces each number**, not just the numbers. Half
  the value of the answer comes from the reader spotting a wrong call site.
- **State what you already ruled out and *how***. Without it you get your own
  discarded hypotheses back.
- **Say that you recomputed every number you cite**, and ask them to mark
  their conclusions as hypotheses to be re-verified locally.
- **Number the questions.** Unnumbered prose gets a partial answer.

Template: `references/question-template.md`.

Zip it **into the browser tool's allowed upload root** (see
`references/browser-chain.md`) — files outside it cannot be uploaded.

## Phase 2 — Ask through the browser chain

**每一轮咨询都从新对话开始**（`https://share.zhangsan.cool/`，或侧边栏的"创建新聊天"）——
不要翻上一次的 `/c/<uuid>` 会话 URL：旧会话丢上下文、历史串味，而且站点的 SPA 会把
它重定向回 `/home`，表现为"找不到输入框"。同一轮内的追问留在同一对话；换轮才开新对话。
会话 URL 只写进留档，不作为下次入口。

**硬要求：每一次询问都附上完整压缩包 —— 没有例外。**

「每一次」= 新一轮咨询、同一对话里的追问、**以及 re-ask**（质疑已有答案时的 bounded polling）。
这里此前写过一条例外（「re-ask 不必重新附件」）—— **已作废**：外部模型对附件的记忆性不可靠，
它可能"记得有这个包"，却记不住里面的字段表、阈值与文件清单，然后凭印象作答
（产出看着对，实际脱节）。重新附件是一次点击，成本远低于整部分方案跑偏。

「**完整**」的定义（与开头那一节同一条）：**`QUESTION.md` + `DELTA.md` + `raw/` + `src/` + `contract/`，一件不许少** —— 
压成**一个** zip。**不许**为了"这次只问一个小问题"就把包裁成那一两个文件。
若这次确实只用到其中一部分 ⇒ **把它放进完整包，并在 `QUESTION.md` 里点名该看哪里**
（例如"这次只需要看 `src/foo.py:120-180`"）——放宽的是**注意力**，不是**包**。

打包与附件的六步（**每次询问前都重做**，不许跳）：

1. **现打现附**：zip 必须反映**当前**状态（`src/` 里的文件可能刚被改过）⇒ **不许复用**上一轮那个文件。
2. **落在上传根里**：`E:\py\浏览器MCP\` 或 `E:\py\浏览器MCP\output\`（见 `references/browser-chain.md`）；
   根外的文件**传不上去**（Trap：上传是静默失败的高发处）。
3. **文件名带轮次/时间戳**（如 `consult-247-1.zip`）——同名复用会让"传的是不是最新那份"**不可判定**。
4. **传完先核**：列一遍 zip 的成员，与 `QUESTION.md` 里引用的路径**逐条对上**，再点发送；
   清单对不上就**重打**，不许猜。
5. **核路径用解析器，不靠眼睛**：一个 `_verify_zipN.py` 做四件事 —— `testzip()`；把提问里所有反引号 token
   按 **exact → 目录 → 已知前缀（`repo/` `lean-src/` …）→ basename/glob** 四级解析；把**未命中**逐条归类；
   再对关键成员做**内容探针**（例如 `n_ax==17`、`lean_source` 全 null）—— 「成员在包里」不等于「内容对」。
   三类未命中是**合法的**：schema id（`lean_policy/v1`）、占位符/交付物（`p4/lean/<Name>.lean`）、
   仓内相对路径（`urdn-formal/...`）。**第四类不存在** —— 凡点名的仓内文件，要么真装进包，
   要么在提问里改写成包内路径。本次教训：`PLAN-t2a1-spec.md` 在提问里被引三次、却不在包内，
   GPT 只能看到「17 条」这个断言，看不到出处的两张原表。
6. **反引号 token 抽取前先剥 ``` 围栏**（整块置空），否则围栏的 3 个反引号会让顺序配对错位，
   把散文当路径。

The exact, verified chain (selectors, sequencing and the three traps) is in
`references/browser-chain.md`. The traps, in short:

1. The accessibility snapshot reports the composer textbox and the send button
   as `[disabled]` **even when both are usable**. Do not conclude the session is
   read-only from a snapshot — verify in the DOM.
2. Type with `locator.fill()`, **never** `browser_type` — a `\n` in
   `browser_type` is an Enter keypress and will send the message half-written.
3. Attaching is a two-click sequence (`添加文件等` → `从电脑上传`) that ends in a
   Playwright `[File chooser]` modal state; only then call the upload tool.
4. **The composer is `form .ProseMirror[contenteditable="true"]`** — the page
   also renders a *writing-block editor* for assistant replies, so an unqualified
   `.ProseMirror` + `.first()` fills that one instead, and the send button stays
   `aria-disabled="true"` forever. Trap 7.
5. **A mid-session login expiry looks like a broken editor**: send does nothing,
   console shows `401 @ /backend-api/...` and "用户登录态异常". Trap 8.
6. **「静默」有两种：还在思考 vs 会话已死**（Trap 12）。驱动同时采三维——正文
   `.markdown` 长度／思考块长度／整回合 `innerHTML` 长度；三者同时冻结超过
   `--noact`（默认 240 s）就判死：**不点 stop**、`exit 42`。外层重试壳会重开新对话、
   把**同一份完整 zip** 重发（最多 `--attempts` 次，attempt≥2 的 tag 自动加 `-a2/-a3`，
   证据互不覆盖）。默认就用重试壳调：

   ```text
   node gpt_consult_retry.js --prompt <txt> --tag T --attach <zip> --attempts 3
   ```

   别用「冻结 6 分钟就点 stop」当判据：那是把半截答案掐掉（实测只捞到 120 字思考摘要），
   而且会把真在长思考的答案误杀。判死之后也**不要**在原会话里追问「继续输出」。

Verify it actually sent (user turn present + `stop-button` streaming) before
walking away, and expect the answer to take a while — do other work and come
back rather than polling.

### 2.0b 选模型（`--model` / `--effort`）——不同模型强项不同，别默认吃一个

站点的模型是**账号级「上次使用」设置**：脚本直接 PATCH 设置接口，不点 UI（菜单里
「更多模型 / Gemini 系列 / 国产模型系列」的子项在自动化里点不动；`oai-last-model-config`
cookie 只是回写缓存，手改无效）。

```text
node gpt_consult_retry.js --prompt <txt> --tag T --attach <zip> \
     --model gemini --restore-model          # 本轮用 Gemini，跑完还原账号默认
node gpt_consult.js --list-models            # 列站点真实模型目录（27 个 slug）
node gpt_consult.js --prompt <txt> --model gemini --dry-run   # 只验证切换+登录态，不发消息
```

- **不加 `--restore-model` 就会把账号"上次使用"改成本次的模型**（站点就是"记住上次使用"）。
  但默认运行（不传 `--model`）本来就会拉回站点默认模型，所以只有**显式换模型**的那次才需要
  `--restore-model` 把账号还原。
- 别名：`default`=**站点默认模型（运行时解析 `default_model_slug`，不写死）**、
  `thinking`=gpt-6-thinking、`instant|fast|gpt6`=gpt-6、`pro`=gpt-6-pro、
  `gemini|gemini38`=gemini-3-pro-2、`gemini37`=gemini-3-flash-2、
  `deepseek|ds`=DeepSeek-R1-0528、`dsflash`=deepSeek-v3-0324、`o3`=o3-pro、`o4`=o4-mini、
  `research`=Deep Research、`sol56|sol61|gpt6sol|luna|terra`=Work 组、`image|banana|clearai` 等；
  也给原始 slug（见 `--list-models`）。
- **默认 = 站点默认模型 + 它的最高档，两件事都是用户 2026-11-11 裁定的原则**：
  - 不传 `--effort` → 自动取**该模型自己的最高档**（不用吝惜，使劲用）；
  - 不传 `--model` → 用**站点默认模型**（`/backend-api/models` 的 `default_model_slug`，
    现=gpt-6-2-thinking），**不是"账号上次用的那个"**——账号可能被上次实验留在别的模型上，
    所以没指定模型时脚本会把账号拉回默认模型并满档；
  - 已经是目标模型+最高档时 `already` 跳过，不 PATCH 不 reload。
  结论：正常咨询什么都不用加，默认就是站点默认模型（现 gpt-6-2-thinking）+ 极高。
- 档位按每个模型自己的目录解析，**不写死**（`/backend-api/models` 的
  `configurable_thinking_effort` + `thinking_efforts`）：
  - GPT-6 / GPT-5.6 thinking：中=`standard` 高=`extended` 极高=`max`
  - Work 系列（`*-wm`）五档：轻度=`min` 中=`standard` 高=`extended` **极高=`xhigh`** 最高=`max`
  - Gemini / DeepSeek / 画图 / 降AI / o3 / research：不可调；传了 `--effort` 会记
    `MODEL_EFFORT_IGNORED` 并照常切模型，不算失败
- `--effort` 写标签（`极高`）或 slug（`max`/`xhigh`）都行；档位与该模型对不上 → `exit 7`，
  `MODEL_EFFORT_UNSUPPORTED` 里会列出该模型可用的档位。
- **站点不会告诉你"现在哪个模型最好用"**（已核实）：模型目录里没有评分/推荐/时效字段，
  `internal_groups` 为空数组，菜单 DOM 也没有"推荐/新/热门"角标；只有
  `default_model_slug`（现=gpt-6-2-thinking）和每个模型写死的营销描述（一堆都写着"最新、最高级"）。
  所以选型只能靠经验与自测：默认基线是 **站点默认模型 + 极高**（2026-12-01 现为 gpt-6-2-thinking；经验上它最稳，
  用户 2026-11-11 确认）；长文 / 中文行文 / 公式密集换 Gemini（2026-12-02 起：公式是它的强项）；
  硬推理换 o3-pro；要外部资料深挖换 research。
- 选型经验（用户 2026-11-10 的动机：按能力分工）：长文写作/中英行文/公式密集长稿 → Gemini；
  硬推理/代码 → o3-pro 或 GPT-6 thinking；要外部资料深挖 → research；
  中文"像人写的"成稿 → Gemini 或 DeepSeek；只想快速对齐口径 → instant。
- **Gemini 系列 2026-12-01 起恢复可用，且用户 2026-12-02 定规「可以多使用」**（`--list-models`
  现探确认两个 slug 都在目录里）：`gemini-3-pro-2`（显示名 **Gemini 4 Carbon**，
  别名 `gemini|gemini38`）、`gemini-3-flash-2`（显示名 **Gemini 3.8 Flash**，别名 `gemini37`）。
  两者都 `no-effort`，站点描述都写着"不稳定" ⇒ **它是能力项、不是基线**：文本与公式场景主动用，
  但每一轮都要按 §渠道分工「Gemini 稳定性权衡」自带兜底。
- **分派原则：只在谷歌明显更强的地方用它**，其余仍走默认的 GPT-6.2 thinking：
  - **公式 / LaTeX 密集的长稿**（推导、分节编号、`cases` / `aligned` 成串）→
    `gemini-3-pro-2` 优先：长文本下公式齐整、定界符与编号对得上，是它最稳的优势项；
    代价是稳定性，按 §渠道分工「Gemini 稳定性权衡」的五级阶梯兜底；
  - **文字 / 长文**：长文本综述、章节成稿、中英行文与润色 → `gemini-3-pro-2`。
    它与 GPT-6 的差异主要在语感与绵长结构，要求"读起来像人写的长文"时优先；
  - **多模态视觉 / 可视化**：看图说话（截图、版式、图表、公式截图）、图文一体的可视化方案、
    视觉设计点评、把结构讲成图 → Gemini 系列优先于 GPT-6；
  - **便宜快速的一轮**：试错、快速对齐口径 → `gemini-3-flash-2`。
- **调用与验收**：`--model gemini --restore-model`（pro）/ `--model gemini37 --restore-model`（flash），
  跑完还原账号默认；失败语义同其它模型（`exit 7`）。走多模态时必须先确认图片真的挂上了：
  `browser_file_upload` 之后在 DOM 里看到附件 chip 才算，快照里没有 chip 就是没传上去——
  模型名里带不带"多模态"不构成能力证明，按当次实测为准。
- **失败处置**：站点标注"不稳定"，同一问题在 Gemini 上连续失败 **2 次**就换 `gpt-6-2-thinking`，
  不要在它身上死磕；日志里写明"是它失败才换的"，不要静默降级成别的模型。
  **半截截断也算失败**：`stop` 消失后若 `$$` 不配对、`\begin{X}` 没有对应 `\end{X}`、编号断在
  中间，就是假完成——保留已拿到片段，按「稳定性权衡」第 2/3 级兜底，别把半截稿当答案落盘。
- 失败语义：`exit 7` = 模型设置/复核失败（日志里 `MODEL_UNKNOWN` 或 `verify mismatch`）；
  启动报 "已在运行的浏览器会话中打开" = `E:\py\浏览器MCP\profile` 被别的 Chrome 占着，
  先关掉那个窗口/进程再跑。日志里 `MODEL result`/`MODEL restored` 就是"用了哪个模型"的凭证。

### 2.1 When the answer is vague — poll again, but only against a Criterion

A vague answer is **not** the end of the consultation, and it is **not** an
excuse to go back to guessing. Re-ask — but only after checking *whose* fault
the vagueness is. Sort it first, then act:

| symptom | whose fault | action |
| --- | --- | --- |
| answers things you already knew — because you asked things the repo already answers | **yours** | stop; go grep. Do not re-ask "more clearly" |
| says "资料不足" / "insufficient material" and names **what is missing** | nobody's — it is honest | supply that artefact, or accept the gap and log it |
| gives a wall of prose, no numbered answers to your numbered asks | **its** | re-ask **one question at a time** |
| restates your own question / your own §2 back at you | **its** (degraded) | re-ask with the §2 table removed and the ask made concrete |
| contradicts itself between two turns with no acknowledgement | **its** (degraded) | quote both turns and ask it to reconcile |
| "无法确认" on something **derivable from the attached files** | **its** (degraded) | point at the exact file + line and ask again |

**Polling protocol (bounded):**

1. **Re-ask up to 3 times.** Each re-ask must be *narrower* than the last —
   one question, one artefact, one expected shape of answer.
2. **Vary the lever between attempts**, never repeat the same wording louder:
   * narrow to a single numbered question;
   * **照上面那条硬要求附完整包**（不许裁小）——但在 `QUESTION.md` 里点名这次该看哪一段;
   * ask for a **falsifiable prediction** ("what would you expect to see if X
     were true — give the number and the direction") rather than an explanation;
   * ask it to **state its own disproof condition** and refuse the answer if it
     cannot.
3. **Stop at 3.** If it is still vague, the honest conclusion is
   **"this source cannot answer this question"** — write that in the log and
   close the round. A fourth attempt has never converted vagueness into
   evidence; it only burns the session.
4. **Never let "it was vague" become the reason to skip the local experiment.**
   If you can settle it locally, the vague answer has already told you what to
   do: go measure. That is a successful consultation, not a failed one.

⚠️ **The distinction that matters**: *degraded* means it **had** what it needed
and did not use it. *Honest gap* means the material genuinely was not there.
Do not poll a model for an artefact you never attached — attach it, or accept
the gap. And do not poll to escape Phase 0: if you cannot state the question in
one sentence, the problem is upstream of the browser.

## Phase 3 — Land the answer locally

0. **取文首选：DOM 原生复制（`copy-turn-action-button`）**。不要用 `innerText`
   当正文——`innerText` 是**渲染结果**：公式会变成「渲染文本 + TeX 源码」两份、
   GFM 表格被压成每格一行，长度也短得多。

   实测（2026-12-01，`share.zhangsan.cool` 的 `ChatGPT` 镜像站，一条 408 行回复）：
   `innerText` **24,352 字符**；点消息级复制按钮后剪贴板 **45,150 字符**（1.85×），
   内容是 **Markdown 源码**：21 个 `#` 标题、115 行 GFM 表格、行内公式 `\(...\)`
   64 对、行间公式 `$$...$$` 2 块，`\frac` / `\begin{cases}` 等 TeX 原样保留。
   同一会话另一条（`conversation-turn-12`）复测：`innerText` **22,577** →
   剪贴板 **38,723 字符 / 54,272 字节**（1.72×），31 个 `#` 标题、54 行 GFM 表格、
   193 对 `\(`、8 块 `$$`。两条独立样本同一结论：原生复制是 Markdown 源文本。

   步骤（Playwright MCP）：
   1. 定位**最后一条 turn**：`[data-testid^="conversation-turn-"]` 的最后一个。
      消息级按钮在 turn 的**动作栏**里，**不在**
      `[data-message-author-role="assistant"]` 子树内——只在消息体里查会漏。
   2. 点 `[data-testid="copy-turn-action-button"]`（本镜像站同时给
      `aria-label="复制回复"`；点完标签变「回复已复制」即为成功）。若 click 报
      `intercepts pointer events`，先 `browser_hover` 该 turn 的 `.markdown`
      让操作条浮现；选择器必须带 `conversation-turn-N` 前缀，否则 strict mode
      violation（用户回合是 `aria-label="复制消息"`）。完整取法见
      `references/browser-chain.md` 的「原生复制的完整取法（三步）」。
   3. `Get-Clipboard -Raw` 落盘；不要先清空剪贴板再点，也不要用
      `Set-Clipboard` 覆盖。
   4. 验收：`$$` 成对、`\(` 与 `\)` 数量相等、`^\s*\|` 行数 > 0、字符数
      显著大于 `innerText`；任一不满足就走 0b。

   ⚠ 别把**代码块复制**当成消息复制：`pre` 内的
   `aria-label="复制"` 只复制那一段代码（实测拿到 4,329 字符的
   Python）。判据：落盘首行是 `#` 标题或正文、不是代码，
   且长度 ≥ `innerText`。

0b. **要「整条会话的全部轮次」时：`/backend-api/conversation/<id>` 才是主通道。**
   DOM 复制只覆盖**已挂载**的轮次——虚拟化列表里离屏轮次的 `innerText` 是 0。
   实测（2026-12-01，同一会话）：DOM 只有 6 个 `[data-testid^="conversation-turn-"]`
   节点（滚动容器 `div.@w-sm/main:[scrollbar-gutter:…]` 的 `scrollHeight` 却是
   105,772），而接口返回 `mapping` 16 节点、其中 **7 条 assistant**。所以「只取最后
   一条」用 0 的 DOM 复制就够了；「取全部原文 / 逐部分落档」必须走接口。

   取法（`browser_evaluate`，注意要 `credentials: 'include'`）：

   ```js
   const r = await fetch(`/backend-api/conversation/${id}`, {
     headers: { accept: 'application/json' }, credentials: 'include'
   });
   const j = await r.json();
   // mapping 是树，不是链：沿 current_node 的 parent 回溯再 reverse
   let n = j.current_node, chain = [];
   while (n && j.mapping[n]) { chain.push(j.mapping[n]); n = j.mapping[n].parent; }
   chain.reverse();
   const texts = chain
     .filter(x => (x.message?.author?.role) === 'assistant')
     .map(x => (x.message?.content?.parts || []).join(''))
     .filter(s => s.trim());
   return { cid: j.conversation_id, n: texts.length, chars: texts.map(s => s.length) };
   ```

   ⚠ **不要按 `create_time` 排序**：实测 `create_time` 与显示顺序不一致（按它排会把
   最后一条排到第 1 位）。唯一可靠的顺序是 `current_node → parent` 链再 reverse。

   ⚠ **不要按「消息数」或「首行标题」推断部分数**：一条消息里可能塞进两个部分。
   实测该会话的 7 条 assistant 中，`fd16db83…`（31,879 字符）内含**第 4+5 部分**，
   `1efe1aef…`（28,738 字符）内含**第 6+7 部分**；按消息切会得出「只有 5 部分」。
   正确做法是扫全文的标题行（`^\s*(?:#{1,3}\s*|\*\*\s*)?第\s*(\d{1,2})\s*部分\s*[：:]`）。

   落盘：`browser_evaluate(..., filename: "tmp/chain-all.json")` —— 18 万字符级别
   只回一行链接，正文不进上下文；文件落在 MCP 的 cwd（实测
   `E:\py\浏览器MCP\tmp\`），需要 `Copy-Item` 到工作区。该 JSON 是**双层编码**，
   读取要 `while isinstance(data, str): data = json.loads(data)`。

   切分用本技能自带脚本（输入 `mapping` 原始响应或 `{items:[{i,role,text}]}` 清单均可）：

   ```powershell
   python <skill>\scripts\split_parts.py tmp\chain-all.json --out docs/consult/<slug> --prefix GPT-20261201
   ```

   产物：`<prefix>-P0-总纲与第1部分.md`、`-P1-第1部分.md` … `-P7-第7部分.md`、
   `-全文.md`、`-manifest.json`，每个文件头三行 = conversation id / 取回时间（含时区）/
   字符数与 sha256。**验收四条**：① 七个「第 N 部分」标题齐全（`seven_parts_present`）；
   ② 每段 `^\s*\|` 行数 > 0（表格没散架）；③ 每段 `\(` 与 `\)` 成对，或 `$$` 块 > 0，
   或 `$` 成对且 ≥2（先 `strip_code()` 再数，代码里的锚点 `$` 会污染计数）；
   ④ 全文 `\(` 与 `\)` 全局成对。落 `校验记录.json` + `校验记录.md` 一并入库。

   两条通路不是等价物，别合并成一个数：DOM turn-14 **45,150 字符** vs 接口取到的
   第 6+7 部分 **28,739 字符**（差 16,411，首 8k 相似度 **0.7731**）——同一会话里
   模型对同一问题给了两次不同详略的回答。并列存档，不要断言「DOM 是 API 的子集」。

   **兜底**：复制按钮不可用（镜像站改版、turn 未渲染完）且接口也取不到时才退回
   `innerText` + 事后整形。整形必须发生在**落档前的正文文件**上（Trap 11），判据是
   「TeX 逐字出现在原行里」，而不是「这行像不像公式」。

   复核工具自身（改过 `split_parts.py` 之后必做）：把它跑出的文件与已入库的
   `校验记录.json` 逐段比对。**归一化后应完全相等**（去掉消息分隔注释行、压缩连续
   空行后 sha256 相同）；字节数允许 ±1~2 的尾随换行差异，正文语义不得有任何差异。
   2026-12-01 实测：8 段 + 全文 `norm_equal=True`（段体字符差 0~2，全文差 35，
   全部来自分隔符字面）。

1. **Recompute every number** it returns — **by script**, never by asking the
   user to eyeball a table (see 「人类负担上限」). Do not transcribe.
2. Convert every **prediction** into a falsifiable hypothesis, with the
   condition that would disprove it.
3. Run those checks; write the **measured outcome** back next to the prediction,
   including the ones that failed. A log that only records hits is marketing.
4. Append to the project log (`docs/GPT-CONSULT-LOG.md`) with the round number,
   the question, the answer's core, your verification, and the
   prediction/falsification table.

Format: `references/log-format.md`.

## Hard rules

```
咨询不是证据        consultation is not evidence
先量后判            measure before you judge — never change a criterion to fit
不理解就撤          if you don't understand a quantity, WITHDRAW the criterion
                    built on it and record it as an open question
本地重算            every number recomputed locally before it is cited
被证伪也要写        falsified predictions go in the log too
不进 runtime        nothing from a consultation lands in code/gates/claims
人类不做批审        never hand bulk review to the human: no "check these N items",
                    no row-by-row confirmation, no manual diff pass. N > 3 ⇒
                    script it and report the script's output + the misses
模糊可再问          a vague answer may be re-asked — up to 3 times, each one
                    NARROWER, and only after sorting "degraded" from
                    "you never attached what it needed"
每问必附整包        EVERY ask carries the COMPLETE zip — new round, follow-up
                    and re-ask alike (a re-ask may land in a NEW conversation);
                    never trimmed to fit the question, and it always carries
                    DELTA.md — the new or corrected material since last time
```

The third rule is the one that is easy to violate. Adding a criterion on top of
a semi-understood quantity feels like progress and produces a gate that flaps
with machine load. Withdrawing it — and saying *why* in the log — is the correct
move.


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
