# gpt-consult — 把「卡住」升级成一次可复算的外部咨询

一个 **DSH 技能（skill）**，不是 npm 插件、不走插件市场。装进技能目录后，任何项目里都能用。

它解决的问题不是「怎么问 GPT」。是更难的那半：

> 什么时候**才该**开外部咨询、怎么组证据包、怎么把对方的长回答**整篇取回来**（而不是被折叠框、被 `innerText`、被假稳定截断），怎么**归档到可复核的位置**，以及怎么保证「咨询结论」永远不会被当成「已验证事实」。

核心口径一句话：

> **本地先证明卡住；外部只给假设；每轮整包；取文取图；五轴归档；本地重算后才算结论。**

---

## 1. 它约束的是什么（这是这个技能存在的理由）

大多数「问 AI」的失败不是模型不行，是流程没有闸门：

| 常见失败 | 本技能的对应机制 |
| --- | --- |
| 能本地读一行代码就解决，却先去开浏览器 | **G0 闸**：写不出「问题 / 已排除 / 已测量 / 为什么仓库答不了」四行卡，不许开外部 |
| 只发一句追问，指望模型记得上一轮的数字 | **H03 整包**：每一轮都重发完整证据包，首投/追问/续写一律算一轮 |
| 看到「正在生成」就以为发出去了 | **H07 三查**：附件 chip 在 DOM、本地字节数复核、发送键 `aria-disabled` 由 true 轮询到 false |
| 长度连续不变就当回答完了 | **H08 假稳定**：`stop` 消失 + 长度连续 2 次 ≥60 s 不变，两个都满足才算完 |
| DOM 复制把表格压成散文、公式变双份 | 取文三闸：GFM pipe 行 > 0、`\(`/`\)` 成对、字符数 > 同轮 `innerText`；不合格改走接口通路 |
| 咨询稿里的数字被当成事实 | **H10**：答案只是可证伪的假设，落地前必须回仓库重算 |
| 归档目录混乱，半年后找不到哪份对应哪次对话 | **五轴归档**：`consult/<组>/<批次>/<部分>/<模型slug>/answer/` + `batch.json` 机器判据 + `index.json` 哈希 |

这些不是文档里的建议，是 `scripts/` 里能跑出退出码的检查器。

---

## 2. 安装

### 2.1 放到技能根

| 系统 | DSH 技能根 |
| --- | --- |
| Windows | `C:\Users\<你>\.dsh\skills\` |
| macOS / Linux | `~/.dsh/skills/` |

结构必须正好是 `<技能根>/gpt-consult/SKILL.md` —— **别多套一层** `gpt-consult/gpt-consult/`。

```powershell
# Windows：把本仓克隆/解压成 技能根\gpt-consult\
git clone https://github.com/sdsdsssssdsd/gpt-consult.git "$env:USERPROFILE\.dsh\skills\gpt-consult"
Test-Path "$env:USERPROFILE\.dsh\skills\gpt-consult\SKILL.md"   # 必须 True
```

```bash
# macOS / Linux
git clone https://github.com/sdsdsssssdsd/gpt-consult.git ~/.dsh/skills/gpt-consult
test -f ~/.dsh/skills/gpt-consult/SKILL.md && echo OK
```

然后**重启 DSH，或至少新开一个会话** —— 技能目录只在会话启动时扫描，旧会话看不到新技能。

验证：让 agent 调用 `skill` 工具、`name=gpt-consult`，能返回带 `---` 头部与「60 秒决策卡」的正文即成功。

### 2.2 自检（装完先跑这一条）

```bash
python scripts/check_preflight.py --skill-root . --json
```

SKILL 哈希、`references/`、`scripts/`、`templates/` 缺一即非 0 退出。**非 0 就别往下走**，先补齐文件。

---

## 3. 换机必须改的四处（不改会直接失败）

技能里有几处**机器相关**配置。它们是「本机可行值」，不是普适默认值：

| 项 | 本机参考值 | 换成什么 |
| --- | --- | --- |
| **站点入口** | `https://share.zhangsan.cool/` | 你实际用的对话站根。**站根 = 新对话**；绝不复用旧会话深链（会丢上下文） |
| **上传根** | `E:\py\浏览器MCP` | 你浏览器上传控件允许的目录。**文件不在上传根里就传不上去**，这是硬约束不是建议 |
| **浏览器通道** | Playwright MCP（`channel: chrome`、`headless: false`、持久化 profile） | 新机器要有能导航网页的浏览器工具，且**已登录**目标站 |
| **技能根** | `C:\Users\<you>\.dsh\skills` | 见上节 |

点位：`SKILL.md` 与 `references/browser-chain.md`、`references/channels.md`。

> 站点是**第三方镜像**，需要你自己有账号。本仓不附带、也不要求任何凭据；`state/` 目录（登录态、探测日志、账号池笔记）已从发布内容中剔除。

---

## 4. 十条不变量（H01–H10）

正文见 `SKILL.md` §1，机器判据与失败去向以 `references/gate-contract.md` §2 为唯一来源（两处冲突以契约为准）。

| 编号 | 不变量 |
| --- | --- |
| H01 | 先证伪本地可解，再开外部 |
| H02 | 一次咨询只回答「一页编号问题」，不聊天 |
| H03 | 每轮重发完整证据包 |
| H04 | 附件必须落在上传根内 |
| H05 | 附件在场才轮到发送键可用（轮询，不假设） |
| H06 | 问答必须成对归档，缺一不算一轮 |
| H07 | 发送三查（chip / 字节数 / `aria-disabled`） |
| H08 | 完成判据双条件（`stop` 消失 + 长度稳定 60 s ×2） |
| H09 | 取文过三闸，不合格走接口通路 |
| H10 | 外答只是假设，落地前本地重算 |

---

## 5. 工作流（五道门）

```
G0 证明卡住  →  G1 组包发问  →  G2 取文取图  →  G3 归档  →  G4 验收
```

每一道门都有对应的 `scripts/check_*.py`，跑出 0 才允许进下一道。**没有「我感觉做完了」这个状态。**

> 图在 `diagrams/`：`03_simple.mermaid.md` 一眼看懂九步；`01_full_branch.drawio` 画全三出口与五条回退；`02_state_machine.drawio` 对上 11 个状态。
> **注意一个容易画错的地方**：GPT 是**逐部分**写的，所以 G2 取文 / G3 归档 / G4 复算在**环内**，每轮都跑一遍，然后才判断「还缺什么」。把取文放到环外就变成「假设它一次写完」，与实际不符。

- **Phase 0**：写 G0 四行卡（问题 / 已排除 / 已测量 / 为什么仓库答不了）。写不出 → 回本地读。
- **Phase 1**：冻结证据包（`QUESTION.md` + `DELTA.md` + `raw/` + `src/` + `contract/`），按节切分单文件 ≤2,400 字符（某些站会在约 2,500 字符处截断单文件）。
- **Phase 2**：发送三查 → 轮询 → 落盘。
- **Phase 3**：DOM 原生复制 / 接口通路 / `innerText` 兜底，三闸判定。
- **Phase 4**：五轴归档 + `batch.json` + `index.json`，跑 `check_batches.py` / `check_consult.py`。

---

## 6. 目录结构

```
gpt-consult/
├─ SKILL.md                     主技能（唯一权威正文；只写当前口径）
├─ README.md                    本文件（GitHub 入口，不参与技能加载）
├─ INSTALL.md                   安装说明（历史版本，见下「已知偏差」）
├─ READABILITY.md               可读性重构记录（为什么主线只有 1.8 万字而不是 12 万）
├─ references/
│  ├─ gate-contract.md          H01–H10 判据、11 状态状态机、G0–G4、回归场景（契约层）
│  ├─ channels.md               通道与模型：切模型、附件、轮询、取文、故障表
│  ├─ archive.md                五轴归档详细契约（batch.json / index.json / 哈希）
│  ├─ figures.md                图件：data-URI SVG → 2× PNG → 回填
│  ├─ browser-chain.md          浏览器链路：导航、上传、DOM 校验、Trap 清单
│  ├─ local-pipeline.md         QQ NT / 本地实现 / MCP / 告警
│  ├─ question-template.md      一页编号问题模板
│  ├─ log-format.md             QA 日志与 DELTA 格式
│  ├─ legacy-playbook.md        旧版全文保留（Trap 与旧脚本，历史路径）
│  └─ legacy-rich.md            12 万字详版存档（去重前的原始正文）
├─ scripts/                     36 个检查器 / 提取器（Python + Node + PowerShell）
├─ templates/                   批次、问题、回执、验收的 JSON/MD 骨架
├─ contract/                    机器可读 schema（task / gate-report）+ ACCEPTANCE.md
├─ diagrams/                    三张流程图（draw.io 源 + Mermaid + 生成/校验脚本，见目录内 README）
├─ tests/                       验收用例与执行证据
└─ qqnt/                        附属子系统：QQ NT 群消息只读管线（独立 README）
```

**读法**：`SKILL.md` 的「60 秒决策卡」→ 决定要做再看「工作流」对应 Phase → 执行时只打开 `references/` 里当前 Gate 那一节。不要把 12 万字一次读完。

---

## 7. 三个常用入口

```bash
# 新建一个批次（生成五轴目录 + batch.json 骨架）
python scripts/new_consult.py --help

# 严格校验一个批次（发布门；退出码 0 才允许交付）
python scripts/check_consult.py --batch consult/GPT/2026-12-11_B01_xxx --json

# 批量校验所有批次（含历史兼容开关 --allow-legacy）
python scripts/check_batches.py consult
```

其余检查器（`check_preflight` / `check_send` / `check_extract` / `check_figures` / `check_gate` / `check_archive` / `check_structure` / `check_round` / `check_local_validation`）各自对应一道门，`--help` 看参数。

---

## 8. 已知偏差（诚实清单）

- **`INSTALL.md` 是 v1.0 的旧包说明**（当时只有 3 份 references），文件清单与当前目录不一致。以本 README 的 §6 与 `MANIFEST.txt` 为准；INSTALL.md 保留是因为它的「换机必改项」「三条硬规则」两节仍然有效。
- **`MANIFEST.txt` 已按本快照全量重算**（108 个文件，逐行 sha256 + 字节数）。校验：`sha256sum -c <(grep -E '^[0-9a-f]{64}' MANIFEST.txt | awk '{print $1"  "$3}' | sed 's#gpt-consult/##')`，或自行逐条比对。
- **`state/` 未包含**：它是运行时状态（站点探测结果、账号池笔记、采集日志），属于机器本地数据，不进公开仓。
- **`bench/polish-20261205/` 未包含**：那是一次渠道横评的原始产物（含本机进程列表），不具通用性。结论已固化为 `references/polish-channel-benchmark-20261205.md`。
- **`tests/test_skill_acceptance.py` 依赖本机 Python 3.12 + 具体 skill 根**，跨机器可能需要改路径常量。
- 所有 `.bak-*` / `.rollback-*` 备份文件未包含（它们是同一份文档的历史版本，只会让人读错口径）。

---

## 9. 边界

- 本技能**只管「怎么问、怎么取、怎么归档」**。它不提供站点账号、不绕过登录、不代持凭据。
- 咨询产出**永远不是证据**。它能给你假设、反驳、第二意见、你没想过的路径；把假设变成结论的那一步必须在本地仓库完成，且要留下可重跑的判据。
- 站点是第三方服务，可用性、模型档位、单文件截断阈值都会变。遇到 503 / 断流 / 模型被降档，先跑探针判活（`scripts/probe_site_status.mjs`），**不要靠重试把失败观察刷成一串同义错误**。
- 归档里的 `check_*.py` 检查的是**结构**（文件在不在、哈希对不对、表格有没有散架），它不能证明内容正确。内容正确性靠本地重算。

---

## 10. 许可

MIT，见 [LICENSE](LICENSE)。

这是个人工作流的公开快照，包含大量「在本机踩过并固化下来」的细节（具体路径、具体站点、具体失败原文）。拿去用时请按第 3 节改成你自己的环境，而不是照抄路径。
