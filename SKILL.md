---
name: gpt-consult
description: >-
  Escalate a stuck problem to an external GPT or Gemini session through the
  browser: build a complete evidence package, ask in bounded rounds, extract
  full text and figures, and archive under a five-axis layout. Use when local
  reading or experiments cannot answer, or when the user says 问 GPT / 咨询 /
  Gemini / 第二意见 / 完整方案. Do not use when one more local read or
  experiment settles it; a consultation is a hypothesis, never evidence.
---

# GPT Consult Skill

> 一句话：**本地先证明卡住；外部只给假设；每轮整包；取文取图；五轴归档；本地重算后才算结论。**
>
> 读法：先看 §0 与 §0.1（60 秒）；决定要做，看 §1 与 §1.5（3 分钟）；执行时只读当前 Gate 对应的一节，不重读全文。

## 0. 60 秒决策卡

| 你现在的情况 | 先做什么 | 读哪节 |
|---|---|---|
| 读仓库、跑一个实验就能答 | 自己做；不要开外部 | §2 Phase 0 |
| 外部引擎/API 语义、矛盾测量、独立假设 | 写 G0 四行卡，再开一条 GPT consult | §0.1、§2 Phase 1–2 |
| 用户明确要「GPT 与 Gemini 各一组完整方案」 | 顺序跑：GPT 跑满 → 新对话 Gemini 跑满 → COMPARE | §3、`references/channels.md` |
| 只是润色/去 AI 味 | 正式终稿优先网页 Gemini；故障切 GPT-6.2；API 只作初稿 | §3、`references/channels.md` |
| 必须用腾讯文档/企微/QQ 邮箱/资料库 | WorkBuddy；不与其他模型并行 | §3 |
| 需要第二/第三编码者 | 本机另开会话优先；必要时 WorkBuddy/GPT | §1 H10 |

## 0.1 加载后先做什么（防止「读到一半就开浏览器」）

0. **先验身份**：跑 scripts/check_preflight.py --skill-root <skill> --json；SKILL 哈希、references、scripts、templates 缺一即停。
1. **先路由**：能本地答就停；不能才写 G0 四行卡（问题 / 已排除 / 已测量 / 为什么仓库答不了）。写不出就回本地读，不开浏览器。
2. **再定级**：读 §1 的 H01–H10，明确本轮最容易被违反的是哪一条（通常是 H03 整包、H07 三查、H08 假稳定）。
3. **后执行**：涉及发送、取文、归档时，只打开 `references/gate-contract.md` 的对应 Gate；不要重读主文件。

## 1. 十条不变量（H01–H10）

> 本表是索引；每条判据、机器证据与失败去向以 `references/gate-contract.md` §2 为唯一来源，两处冲突以契约为准。

| 编号 | 不变量 |
|---|---|
| H01 | **本地先行**：先读、先跑、先量。说不清「已经排除了什么」，就还没到咨询阶段。 |
| H02 | **咨询不是证据**：外部回答只提供假设；数字必须本地重算，结论以本地可复现证据裁决。 |
| H03 | **每轮整包（GPT）**：首投、追问、re-ask、换对话重问，都重新上传同一份完整 zip：`QUESTION.md` + `DELTA.md` + `raw/` + `src/` + `contract/`。 |
| H04 | **Gemini 网页是例外**：实测 zip 必断，改用 9–12 条内联 `E1–E9` 事实；例外写进 `DELTA.md` 与批次元数据。必须整包就改用 GPT。 |
| H05 | **不限篇幅**：prompt 里禁止「不超过 N 字 / 简明 / 只给结论」；要写「完整推导、可复算、逐条给证据级别、篇幅不限」。 |
| H06 | **模型最新**：GPT 用 `GPT-6.2 思考更充分`（pill 含 `6.2`）；切模型必须新建对话，刷新旧对话无效。 |
| H07 | **发送前三查**：附件 chip 在 composer 内、字节数与本地一致、发送键 `aria-disabled` 从 `true` 轮询到 `false`。 |
| H08 | **完成判据**：`stop` 消失，且本轮 assistant 文本长度连续 2 次采样（间隔 ≥60 s）不变；先判错误条，再判长度。 |
| H09 | **取文三闸 + 回执**：GFM pipe 行 > 0；`\(` 与 `\)` 成对或 `$` 块 > 0；字符数 > 同轮 `innerText`；落盘后用 `extract_receipt.json` 证明正文确实在原始会话中（`bodyInRaw=true`）。 |
| H10 | **人类不做批审**：逐条判定一律写脚本；人只看脚本结论 + 未命中项；人只保留二选一、提供 agent 拿不到的东西、交付前一屏观感。 |

## 1.5 状态机与五个停顿点（强制）

> 状态与 Gate 的进入/通过/失败判据只在 `references/gate-contract.md` §3–§4；本表是索引。

`LOCAL_ONLY → PACKAGE_READY → SEND_READY → STREAMING → RESPONSE_STABLE → EXTRACT_VERIFIED → ARCHIVED → LOCAL_VERIFIED → ACCEPTED`。中断走 `INTERRUPTED`，任何一步失败都回到上一状态；**不能合并成一个「已完成」**。

| Gate | 时点 | 必须留下 | 不通过 |
|---|---|---|---|
| G0 | 打开浏览器前 | 四行卡（问题 / 已排除 / 已测量 / 为什么仓库答不了） | 回 `LOCAL_ONLY` |
| G1 | 点发送前 | zip 与 sha256、prompt 快照、chip、字节数、发送键、pill 文本 | 回 `PACKAGE_READY` |
| G2 | 认为答完时 | `stop=false` + 两次等长采样 + 错误条结果 + 三闸计数 | 回 `STREAMING` / `INTERRUPTED` |
| G3 | 落盘后 | 五轴路径、五行头、`index.json`、`batch.json` / `BATCH.md` | 回 `EXTRACT_VERIFIED` |
| G4 | 交付前 | 统一检查器、本地复算、未命中项、剩余风险 | 回 `LOCAL_VERIFIED` |

**两条硬话**：`ARCHIVED` 不等于 `ACCEPTED`；「合规归档」不等于「结论可进实现」。细节与 12 个回归场景见 `references/gate-contract.md`。

## 2. 工作流

### Phase 0 — 证明你确实卡住（G0）

打开浏览器前，先写四行：

| 字段 | 必须写清 |
|---|---|
| 问题 | 一句话，不含「也许 / 要不要」 |
| 已排除 | 每条排除都带测量或证据 |
| 已测量 | 数字、n、命令；不是印象 |
| 为什么仓库答不了 | 读了哪个文件，缺什么 |

任一行空泛，就停下：你还不算卡住，只是还没读够。**G0 未通过，不得打开浏览器。**

### Phase 1 — 组包（PACKAGE_READY）

包必须让读者能**核对**，不是只看到转述：

| 文件 | 内容 |
|---|---|
| `QUESTION.md` | 问题、数据表、已排除项、编号问题 Q1…Qn |
| `DELTA.md` | 相对上一轮的新增/更正/反例；没有就显式写「本次无增量」 |
| `raw/` | 原始测量，删掉 replay/日志噪声，并说明删了什么 |
| `src/` | 产生这些数字的源码 |
| `contract/` | 阈值、口径、验收定义 |

每轮现打现附；文件名带轮次/时间戳；zip 落在上传根 `E:\py\浏览器MCP\` 或其下级。算并记下 zip 的 sha256 与字节数，G1 要用。

每轮 prompt 固定四段：**A 锚点声明 → B 已确认方案原文（不摘要）→ C 进度与仍待执行 → D 本轮问题**。长方案用 `scripts/build_consult_prompt.py` 生成，`anchor_ok=True` 且 `sha_match=True` 才发送。

### Phase 2 — 发问（G1）

| 通道 | 动作 |
|---|---|
| GPT | 新建对话 → 切到 `GPT-6.2 思考更充分` → 上传完整 zip → 三查 → 发送 → 轮询 |
| Gemini 网页 | 新建对话 → 8–10 字符探针（`1+1 等于几？`）→ 通道活着才投；不带 zip，内联 `E1–E9`；一部分一轮 |
| Gemini API | 只作 800–1200 字分片初稿/预润色；不标终稿；产出必须再过网页通道 |

通道、选择器、模型切换代码与故障表：`references/channels.md`。**G1 三查未过，不点发送。**

**方案类任务的多轮节奏**：第一轮只出「总纲 + 第 1 部分」；之后按总纲一部分一轮。某部分生成完、本地又有新证据时，先写 `DELTA.md`，再发「当前部分补充」，不要重开全文。全部部分完成后合订、写 `COMPARE.md`、跑验收。

### Phase 3 — 取文取图（G2）

全量取文优先走接口：`fetch('/backend-api/conversation/<id>')`，沿 `current_node.parent` 回溯再 reverse，取 assistant 的 `content.parts`。DOM 复制只覆盖已挂载轮次，作为单轮兜底。

**页面返回的 `mapping` / `current_node` 不是 chain**，直接喂回执脚本会得 `rawChars=0` 与 5 条假 FAIL（BODY_NOT_IN_RAW / RAW_SHORTER_THAN_BODY / RECEIPT_*）。先过 `extract_chain.py` 转成 `{cid, turns, body}`。

三步落盘（`extract_all.py` 就是把这三步串起来，外加自动跑 G2 检查）：

```bash
python <skill>/scripts/extract_chain.py raw-mapping.json --out <answer>/chain-all.json --dom-chars <末轮 innerText 长度>
python <skill>/scripts/make_answer.py <answer>/chain-all.json --out <answer>/P0.md --part P0
python <skill>/scripts/make_extract_receipt.py --chain <answer>/chain-all.json --answer <answer>/P0.md --out <answer>/extract_receipt.json
```

`--dom-chars` 不是装饰：H09 第三闸（字符数 > 同轮 `innerText`）靠它才算数；不传就只能跳过该闸并在报告里写明。

**两个会静默坑人的地方**

1. **包裹标签**：GPT 常用 `<WritingBlock id="…" variant="document">…</WritingBlock>` 把正文包起来。`BODY_IN_RAW` 要求归档正文是 raw 的**连续子串**，剥掉标签的稿子必然过不了 G2。正确做法是并存两件：`answer/P0.md` 保留原标签（机检基准），人读版（如 `t1.md`）剥标签后另存并在头部标 `readable-only : true`；`make_answer.py --readable <path>` 一次产出两份。
2. **原文本来没有表格**：GFM 闸对"回答本身就不含表格"没有天然出口，`--strict` 下 `pipe=0` 会硬失败且无处绕开。用 `check_consult.py --allow-empty-table` 显式记账，并在 `batch.json` 写 `emptyTableReason`——这不是降标准，是把"原文形态"与"抽取丢失"分开记。

落盘前跑三闸；不通过就重取，不进入正文。图件从同一页面同时取 data-URI SVG 与元素截图 PNG；细节见 `references/figures.md`。**G2 未过，不落正文。**

### Phase 4 — 归档与验收（G3 / G4）

按五轴落盘：`consult/<组>/<批次>/<部分>/<模型slug>/answer/`。每份正文写五行头，`index.json` 记 `chars/bytes/sha256/modelSlug/refs`，哈希只算正文。

落盘后跑统一检查器：

```bash
# 1) 先生成回执：证明归档正文确实来自原始会话
python <skill>/scripts/extract_chain.py <raw>.json --out <answer>/chain-all.json --dom-chars <N>
python <skill>/scripts/make_answer.py <answer>/chain-all.json --out <answer>/P0.md --part P0
python <skill>/scripts/make_extract_receipt.py \
  --chain <answer>/chain-all.json --answer <answer>/P0.md \
  --out <answer>/extract_receipt.json
# 2) 严格检查（新批次发布门；原文确实无表格时加 --allow-empty-table，并在 batch.json 记 emptyTableReason）
python <skill>/scripts/check_consult.py consult --batch <batchId> --strict --allow-empty-table
python <skill>/scripts/check_batches.py consult --strict-unregistered
python <skill>/scripts/check_structure.py consult --batch <batchId>
# 3) 图件：图在交付目录就 --answer 指交付目录，并用 --body 指定引用它的正文
python <skill>/scripts/check_figures.py --answer <deliverable-dir> --body <main>.md --require
```
`check_batches.py` 不加 `--strict-unregistered` 时，**没有 `batch.json` 的批次会被整目录跳过**，`RESULT: OK` 可能等于"什么都没扫"（本轮实测踩到）。新批次一律加这个开关。

再做围栏偶数、图引用数、链接存在、index 哈希四项。**归档合规只到 `ARCHIVED`；G4 还要给本地复算结果，才能报 `ACCEPTED`。**

双通道时写 `COMPARE.md`：一致项直接采用；分歧写「采谁、依据哪条证据、另一稿错在哪」；不许揉成无出处的合稿。

## 3. 通道与模型

| 通道 | 当前型号/判据 | 适用 | 不适用 |
|---|---|---|---|
| 本地主模型 | 本机 DSV4.1 Flash | 读仓库、跑实验、写实现、算统计 | 需要外部语义裁决 |
| 网页 GPT | `GPT-6.2 思考更充分`，pill 含 `6.2` | 完整 zip、长 prompt、硬推理、代码、结构化 | 中文长文语感终稿（可用但不是最优） |
| 网页 Gemini | `gemini-4-carbon` 家族 | 中文长文、公式/LaTeX、章节成稿 | 带 zip 长包、超长单轮、旧会话 >20 万字符 |
| API Gemini | `gemini-3-flash-preview` | 批量初稿、分段预润色 | 终稿；统计量会漂 |
| WorkBuddy | 本机腾讯桌面端 | 腾讯资料；独立编码者 | 常规第二意见；不与主模型并行 |

默认单通道：主模型先把活干完；确实需要外部意见，才单点开一条 GPT consult。只有用户明确要两组完整方案时，才按 GPT → 新对话 Gemini 顺序跑；不并行。

## 4. 五轴归档（60 秒版）

```text
consult/<组>/<批次>/<部分>/<模型slug>/answer/
```

| 轴 | 规则 |
|---|---|
| 组 | `GPT` / `Gemini` |
| 批次 | `YYYY-MM-DD_Bnn_<短名>`；一批次一题面/一套材料；换题面=新批次 |
| 部分 | `P0`、`P1`… 或 `P2-P3`（合卷必须显式） |
| 模型 | `gpt-6-2-thinking` / `gemini-4-carbon` / `gemini-3-flash-preview`；目录名把站点的 `GPT-6.2` 点换成连字符，全批统一；换模型=新增子目录，不覆盖旧稿 |
| answer | 正文、`index.json`、`assets/`、`chain-all.json`、`extract_receipt.json`（后两样是机检依据，与人读成品分开）；中间稿用 `*_断点稿.md` |

批次根放 `batch.json`（机器判据）与 `BATCH.md`（人读台账）；`batch.json` 至少记 `batchId`、`topicKey`、`packages.<部分>.sha256`、`groups.<组>.models.<slug>`、`parts.<部分>.<slug>`。

详细字段、校验器、旧 `R{N}` 迁移与坑：`references/archive.md`。

## 5. 图件（60 秒版）

每图三件套：`assets/diagram_0N.svg`（原件）+ 同名 2× PNG（页面渲染）+ `README.md`（viewBox、正文位置、来源）。正文只引用 PNG，SVG 源码原样留在图前；禁止绝对路径/外链。

细节、回填脚本与验收：`references/figures.md`；`scripts/svg2png.cjs` 只作兜底。

对外报告/设计图需要美化时，先用 `image-relay` 出参考稿定构图，再走 `plotfig-skill`（科研图）或 LaTeX/TikZ；咨询原文里的图先原样留档，不用美化稿替换证据图。

## 6. 失败处置

| 症状 | 判断 | 处置 |
|---|---|---|
| 发送键一直 `true` | 附件还在上传 | 轮询到 `false`，不要连点 |
| stop 消失但文本还在长 | 流式未结束 | 再等一轮，不落档 |
| 长度稳定但无 stop | 可能已挂载完成 | 再采一次，确认两次不变 |
| 「本轮响应中断」 | 通道/载荷失败 | 先落档；Gemini 换新对话；GPT 重发完整包；仍断则拆问 |
| Gemini 旧会话秒断 | 会话累计过长 | 新建对话，不重切模型 |
| 空答案（只有开场白） | 请求太宽/附件处理失败 | 收窄到一轮一项，重发完整包 |
| 重复段落 | 重复流 | 按整段精确包含去重，保留最长完整版 |
| 公式半截 | 假完成 | 结构校验不过，重发该部分 |

## 7. 交付验收

1. 文件存在且字节数 ≥2000；正文头五行齐全。
2. `python <skill>/scripts/check_consult.py consult --batch <batchId> --strict` 退出 0；`--strict` 要求 `extract_receipt.json`，且禁止 `--allow-legacy`。历史批次才用 `--all --allow-legacy` 降级。
3. `python <skill>/scripts/check_batches.py consult` 退出 0；`python <skill>/scripts/check_structure.py consult --batch <batchId>` 对本批次无 FAIL。
4. 围栏成对；GFM 表行 >0；公式成对；图引用数=图数且逐个 exists。
5. `index.json` 的 `sha256` 与正文复算一致；正文无绝对路径/外链。
6. 双通道有 `COMPARE.md`；单通道在交付说明写「单通道交付」与理由。
7. 咨询日志写「问题 / 核心答案 / 本地验证 / 预测-证伪表」；失败也写。
8. **G4 交付话术**：分开写「归档合规」与「结论可进实现」；后者必须有本地复算证据。`batch.json` 的 `implementationReady=true` 必须同时有 `localEvidenceRefs`，否则检查器 FAIL。
9. `python <skill>/scripts/gate_sim.py` 退出 0（12/12 规则回归）；它是规则级证据，不替代真实浏览器演练。

### 7.1 机器门禁（必跑，不可跳）

| 脚本 | 用途 | 通过 |
|---|---|---|
| scripts/check_preflight.py | 实际加载版本、引用、模板、镜像身份 | exit 0 |
| scripts/check_send.py | G1 附件 / prompt / chip / pill / 发送键 | exit 0 |
| scripts/check_round.py | G2 stop 消失 + 两次等长采样 | exit 0 |
| scripts/check_extract.py | 正文头、哈希、回执、三闸、DOM 比例 | exit 0 |
| scripts/check_archive.py | G3 五轴 + 结构 + 批次 + strict 正文 | exit 0 |
| scripts/check_figures.py | SVG/PNG/README 三件套与正文引用 | exit 0 |
| scripts/check_local_validation.py | G4 本地复算证据 | --require 时 exit 0 |
| scripts/check_gate.py | 统一 G0–G4 路由入口 | 按子门禁 |

退出码：0 PASS；1 FAIL；2 BLOCKED；3 ERROR；4 IN_PROGRESS。模板在 templates/，合同在 contract/，验收映射在 tests/acceptance-cases.md。scripts/run_acceptance.py 一次跑完 py_compile、gate_sim、既有夹具与 29 项技能测试。

## 8. 文件地图

| 文件 | 用途 |
|---|---|
| `references/question-template.md` | 提问模板 |
| `references/log-format.md` | 咨询日志格式 |
| `references/gate-contract.md` | 状态机、H01–H10、G0–G4、12 场景 |
| `references/archive.md` | 五轴归档、batch.json、校验器、迁移 |
| `references/figures.md` | SVG/PNG 同取、回填、验收 |
| `references/channels.md` | 模型切换、附件、轮询、取文、故障 |
| `references/browser-chain.md` | Trap 1–14 与旧浏览器链细节 |
| `references/channel-bench.md` | Playwright vs Chrome 实测 |
| `references/polish-channel-benchmark-20261205.md` | 润色三通道实测 |
| `references/local-pipeline.md` | QQ NT/本地工程/MCP 参考 |
| `references/legacy-playbook.md` | 重构前旧版全文（追溯用） |
| `READABILITY.md` | 可读性重构的前后对比、迁移映射、已知边界 |
| `scripts/check_consult.py` | 统一批次检查（元数据 + 正文门禁 + 回执 + 实现就绪） |
| `scripts/make_extract_receipt.py` | 生成跨阶段取文回执 |
| `scripts/test_check_consult_gates.py` | 回执/严格/实现就绪夹具 |
| `scripts/gate_sim.py` | 12 个 Gate 场景的规则回归 |
| `scripts/check_structure.py` | 五轴路径与批次结构 |
| `scripts/build_consult_prompt.py` | 四段式 prompt 生成与校验 |
| `scripts/split_parts.py` | 全量会话切分 |
| `scripts/svg2png.cjs` | SVG 模板展开与 PNG 兜底 |
| templates/ | G0/QUESTION/DELTA/BATCH/batch/index/receipt/evidence/LOCAL_VALIDATION 模板 |
| contract/ACCEPTANCE.md | 退出码、状态机、12 场景与发布条件 |
| tests/acceptance-cases.md | 12 场景到测试的映射与 L1/L2/L3 边界 |
| tests/test_skill_acceptance.py | 29 项模板/门禁正反例 |
| scripts/check_preflight.py | skill 身份与镜像预检 |
| scripts/check_send.py | G1 发送证据门禁 |
| scripts/check_round.py | G2 轮询稳定门禁 |
| scripts/check_extract.py | G2 取文三闸与回执 |
| scripts/check_archive.py | G3 归档聚合门禁 |
| scripts/check_figures.py | 图件三件套门禁 |
| scripts/check_local_validation.py | G4 本地采用门禁 |
| scripts/check_gate.py | 统一 G0–G4 入口 |
| scripts/run_acceptance.py | 技能总验收入口 |

## 9. 边界

- 咨询是假设，不是证据；不得直接进入 `runtime/`、schema、gate 或科学结论。
- 外部模型可能编造；所有数字、DOI、文件路径、结论都要本地核对。
- 人类负担上限是硬约束：不把 N 条清单交给人；写脚本、报结论与未命中项。
- 历史项目里的 `R{N}` 目录只作迁移参照；新批次不再新增 `consult/R{N}`。
- 状态词只用 `references/gate-contract.md` 里那一套；不要把「已归档」说成「已验收」。
- `complianceStatus=ARCHIVED_COMPLIANT` 只说明归档合规；`implementationReady` 必须有本地证据，二者不能互相替代。
