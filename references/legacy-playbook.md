# 历史详细手册（旧版 SKILL 原文）

> 这是可读性重构前的完整正文，保留 Trap、旧脚本与逐条经验。
> 当前操作以主 SKILL.md 为准；本文件只作追溯与深挖。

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

**无论发不发布，工作标准都按照最高标准来。** 内部预览、留档不发布、业主已同意豁免，都不降低证据包完整度、数字复算、日志留痕与边界写明的标准；发布与否只改变交付口径，不改变工作口径。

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

### 2.0 Playwright lane（pw，首选通道，2026-11-22 实测跑通）

> 站点只有一个入口：**https://share.zhangsan.cool/**（ChatAI Plus 镜像站，账号 Darling）。
> **不要访问 chatgpt.com** —— 本机到 Google 全域是 000/超时，技能里也从来没有 chatgpt.com 依赖。
> 上一轮把"打不开"归因成"技能包被污染"，其实是自己 curl 了 chatgpt.com 去验网。
> 判断依据永远是脚本第 26 行 `SITE="https://share.zhangsan.cool/"`，不是猜。

**常驻组件（已就位，别重复造）**

| 文件 | 作用 |
|---|---|
| `E:/py/浏览器MCP/ask-pw-daemon.mjs` | 常驻可见 Chrome（profile `E:/py/浏览器MCP/profile`，已登录），轮询 `E:/py/浏览器MCP/output/pwq/` 里的 job-*.json |
| `E:/py/浏览器MCP/ask-pw.mjs` | 客户端：写 job → 等 result → 打印答案路径 / 会话 URL / 耗时 |
| `E:/py/浏览器MCP/output/pwq/_daemon_status.json` | daemon 状态（idle / working / 错误） |
| `E:/py/浏览器MCP/output/_pw_daemon.log` | 逐行日志：BOOT / CHAT_OPEN / UPLOAD / FILLED / SENT / DONE |

**一条命令（推荐）**

```bash
cd "E:/py/浏览器MCP" && node ask-pw.mjs \
  --prompt "E:/py/书籍知识库建设/design/consult-20261122/QUESTION.md" \
  --attach "E:/py/书籍知识库建设/design/consult-20261122/consult-v2.zip" \
  --out    "E:/py/书籍知识库建设/design/consult-20261122/R1" \
  --timeout 900
# → 打印 R1.md / https://share.zhangsan.cool/c/<uuid> / 耗时
```

**这条通道的六个硬坑（都踩过，别再踩）**

1. **窗口必须可见、位置正常**。用 `--window-position=-2400,0` 藏窗口时，人点不到、也没法扫码/登录；实测同一 profile 在隐藏窗口里 `/backend-api/me` 还会 401，正常窗口下是 200（账号 Darling）。要"后台"就最小化，不要移出屏幕。
2. **同一个 profile 只能有一个 Chrome**。起 daemon 前先关掉旧窗口（`MainWindowTitle -match 'Chat|zhangsan'` 的 chrome 进程），否则 `launchPersistentContext` 直接报 profile in use。
3. **发送成功判据**：pathname 变成 `/c/*` **且不等于**起始路径。刚发出时是 `/c/WEB:<uuid>`，SPA 稍后规范化成 `/c/<uuid>`；只测 `/c/` 会在"停在上一个旧会话"时假成功。
4. **取答案**走页面内 `fetch('/backend-api/conversation/<id>')`，拼 assistant 的 `content.parts`。404 = 会话还没规范化（等一下），401 = 登录态异常（把窗口亮出来让用户重新登录，不要反复重试）。
5. **附件**用 `input[type=file].setInputFiles(paths)`，隐藏 input 也能传；传完等 4s 再填正文，否则正文先发、附件后到。
6. **一轮一个输出**：`--out` 给到 `R1` / `R2` / `R3`，答案原文落 `<out>.md`，会话 URL 只留档、不当下一轮入口。

**备用：bsk 通道**（daemon 走计划任务 `bsk-daemon`，`BSK_AUTO_START=0`）见下一节。

### 2.0a Chrome lane（BrowserSkill / bsk）——备用通道

Playwright MCP 那条链（`references/browser-chain.md`）继续保留作备选；但**只要 Chrome 里
已经登录着同一个账号，就走这条**：它借用 Chrome 的真实登录态，账号不必反复"一登一退"。

入口是一个 bash 驱动，全部步骤都封装在里面：

```text
bash C:\Users\<you>\.dsh\skills\gpt-consult\scripts\ask-chrome.sh \
  --prompt <题干.md> --zip <完整包.zip> --tag <轮次> --out <输出目录> [--dry-run]
```

- 环境变量：`BSK_BROWSER`（浏览器实例 id，缺省取当前连接的 Chrome）、`BSK_SESSION`、
  `BSK_SCOPE`（caller scope，缺省 `gptconsult`）、`BSK_TIMEOUT`（流式上限秒，缺省 900）。
- `--dry-run`：发到"composer 已填好"就停，用来验证附件链路而不惊动模型。
- **实测基线**：2026-11-19 Edge 上 FID30/FID31 `EXIT=0`（约 45 s/轮，围栏+表格+TeX 原样）；2026-11-22 起改在 **Chrome** 上验证：CH2（纯文本）与 CHZ1（带 zip 附件）均 `EXIT=0`，约 6 s 完成、答案 `OK` / `1` 与服务端一致（chrome 158.0.0.0，instance 66cc9db8，ext 0.5.0）。

**前置（Chrome 侧，一次性配好，之后不用再动）**

- 专用 profile `E:/bsk-profile2`（从已登录的 pw profile 复制：cookies / Local State 全带走，`share.zhangsan.cool` 登录态在内），启动参数只有 `--user-data-dir=E:/bsk-profile2 --no-first-run --no-default-browser-check`。
- 扩展用**开发者模式 → 加载未打包的扩展程序**装在 `C:/Users/<you>/bsk-ext-chrome`（manifest v3，0.5.0）。Chrome 158 已屏蔽命令行 `--load-extension`，只能走 UI 装一次；装好后写进 profile，重启仍在。
- 启动必须经**计划任务**（Interactive principal，如 `bsk-chrome-once` 跑 `launch-bsk-chrome.cmd`），在 DSH shell 里直接 Start-Process 会被 Windows Job Object 连坐杀掉。
- 自检：`bsk doctor` 应 9/9，`bsk browsers` 出现 `chrome 158.0.0.0 0.5.0`。
- **不要**用 Playwright 起的 Chrome：其命令行被注入 `--disable-extensions`，扩展永远加载不上，bsk 连不到它。

它按顺序做：

1. `open` 站根新对话，取 `context_id`；
2. `upload --mode drop --selector 'form .ProseMirror[contenteditable="true"]'` 拖入 zip；
3. `observe` 确认文件名 chip 在场（不在就终止，不盲发）；
4. `fill` 题干（**必须** form 限定的那个 ProseMirror，页面里有两个）；
5. 轮询 send 按钮的 `aria-disabled` 变 `false`（**附件处理完之前按 Enter 会被 composer 吞掉**）；
6. 记下发送前的 `location.pathname` 作 `START_PATH`；
7. `focus` composer → **每次 press 前立刻 fresh sync** → `press Enter`（最多 5 次，被拒的无副作用）；
8. 轮询 `location.pathname` 变成新的 `/c/...` 且 **!= START_PATH**（只测 `/c/` 会在停留旧会话时假成功）；
9. 轮询 `/backend-api/conversation/<id>`：assistant 消息出现、`status=finished_successfully`
   （或 `?`）且文本长度连续两次不变 → 完成（实测约 6 s）；
10. `extract-answer.js` 取服务端原文 → `save-answer.py` 写 md。

**取文为什么不点复制按钮（实测结论）**：这个 build 的 `copy-turn-action-button` handler
**根本不调用剪贴板 API** —— 把 `navigator.clipboard.writeText` / `navigator.clipboard.write` /
`document.execCommand('copy')` 全部 patch 记录后，点击一次调用都没有发生，OS 剪贴板纹丝不动
（焦点不是原因：`document.hasFocus()===true`，直接 `writeText` 也能成功）。改为在页面上下文
fetch `/backend-api/conversation/<id>`，取 `mapping[].message.author.role==='assistant'` 的
`content.parts` 拼接 —— 那是**服务端原文**（围栏、表格、TeX 原样保留），比从 DOM 重建更保真。

**bsk CLI 的坑（每条都踩过，脚本里已绕开）**：

1. `--session` 是**子命令级**选项（`bsk <cmd> --session <id>`），写在子命令前报
   `unexpected argument '--session'`；`--scope` 是全局选项（子命令之前）。两者混用还可能
   静默拿到空输出。
2. `--json` 把结果包成 `{"ok":true,"value":"false"}`：纯读取**不要加 `--json`**，否则
   `case "$A" in false)` 永不匹配（曾因此死等两分钟）。
3. 读取走 `evaluate --unverified`：它不比较页面、不消耗 observation、页面在动也不会被拒；
   **不要**再给它 `--observation`。
4. 路由跳到 `/c/<id>` 会换 document：带旧 context 的 evaluate 报
   `the control context no longer belongs to the current document`。读取失败要 `sync` 一次拿新
   `context_id` 再重试（脚本的 `page_raw` 已内置这个回退）。
5. `press Enter` 前必须 fresh sync：`focus` 本身会改动页面（编辑器长出工具栏），刚取的
   observation 立刻失效 —— `permission_denied: The strict observation changed before this action`。
6. `set -o pipefail` 下 `| head -1 |` 会因 SIGPIPE(141) 直接杀掉脚本 → 用 `sed -n '1p'`。
7. `sync` 返回的 `url` 字段不可靠（实测恒为 `""`）；要 URL 用
   `evaluate --unverified 'location.pathname'`，不要用 `tab list`（一样有 SIGPIPE 问题）。

**发送后地址里的 `WEB:` 别名**：刚发出时地址是 `/c/WEB:<uuid>`，拿它去
`/backend-api/conversation/` 是 **404**；SPA 稍后把地址规范化成 `/c/<uuid>` 才 200。
所以轮询时要么每轮重读 pathname，要么把 404 当作"还没好"，不能当失败终判。

**为什么不看 stop-button**：快答时它只存在几百毫秒，且 `aria-disabled` 不可靠；直接读会话记录
里的 `status` + 文本长度稳定更稳，也顺便证明"答案真的来了"（"没有 stop 按钮"同样是一个
从未发出的页面）。

**前置条件**：daemon 必须已在独立进程里跑起来。DSH 的子进程在 Windows Job Object 内，
`bsk` 无法从中拉起独立 daemon（`os error 5`），所以用计划任务 `bsk-daemon`
（Interactive principal，`bsk daemon start --foreground`）常驻；客户端一律
`BSK_AUTO_START=0`。当前浏览器实例：Chrome 157 / 扩展 0.5.0 / instance `1fcaa852`。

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
    现=gpt-6-thinking），**不是"账号上次用的那个"**——账号可能被上次实验留在别的模型上，
    所以没指定模型时脚本会把账号拉回默认模型并满档；
  - 已经是目标模型+最高档时 `already` 跳过，不 PATCH 不 reload。
  结论：正常咨询什么都不用加，默认就是 gpt-6-thinking + 极高。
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
  `default_model_slug`（现=gpt-6-thinking）和每个模型写死的营销描述（一堆都写着"最新、最高级"）。
  所以选型只能靠经验与自测：默认基线是 **站点默认的 GPT-6 thinking + 极高**（经验上它就是最稳的，
  用户 2026-11-11 确认）；长文/中文行文换 Gemini；
  硬推理换 o3-pro；要外部资料深挖换 research。
- 选型经验（用户 2026-11-10 的动机：按能力分工）：长文写作/中英行文 → Gemini；
  硬推理/代码 → o3-pro 或 GPT-6 thinking；要外部资料深挖 → research；
  中文"像人写的"成稿 → Gemini 或 DeepSeek；只想快速对齐口径 → instant。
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

0. **先整形，再落档**（Trap 11）：`innerText` 抓回来的答案天生脏——数学是
   「渲染文本 + TeX 源码」两份、GFM 表格被压成每格一行。整形必须发生在
   **落档前的正文文件**上（落档后再洗，行数/字节数/sha16 的账全要重算），
   判据是「TeX 逐字出现在原行里」而不是「这行像不像公式」。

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
## 通道选型（2026-11-20 实测）

两条浏览器通道的分工与实测数字见 `references/channel-bench.md`：

- **读大段文本 / 抓长回复 → Playwright MCP**（`browser_evaluate` 516 ms 可拿 28K 字符）
- **点击 / 多 tab / 看画面 → wincu browserTab**（结构树带可交互元素 id，返回体带 `pageContentTrust` 边界标记）
- 默认 Playwright；页面句柄失效或无稳定选择器时切 wincu。wincu 的 agent 浏览器自带独立登录态，可作备用。

## 润色通道路由（2026-12-05 三通道实测，覆盖旧口径）

| 场景 | 走哪条 | 实测质量（短/长，100 分） |
| --- | --- | --- |
| 正式对外终稿（论文/开题/投稿/评审） | **网页 Gemini 4**（`gemini-3-pro-2`，pill `gemini-4-carbon`） | 92 / 92 |
| Gemini 503 或连续中断 | **网页 GPT-6.2**（`gpt-6-2-thinking`，pill `6.2 极高`） | 83 / 83 |
| 批量初稿 / 预润色 | **API `gemini-3-flash-preview`**，800–1200 字分片、连发 ≤3 次、间隔 ≥90 s | 77–78 / 78 |

**API 不是终稿通道**：实测 452 字 3.29–16.09 s，874 字首次 300 s 超时（重试 6.56 s）；会把「退出率下降 9.2 个百分点，标准化均值差为 $d=0.42$」压成「退出率下降 9.2 个百分点（$d=0.42$）」，统计量归属被改。完整报告见 `E:\DSH_Skills\gpt-consult\references\polish-channel-benchmark-20261205.md`。
