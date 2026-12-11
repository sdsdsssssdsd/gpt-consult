# 可读性重构记录（2026-12-06）

## 目标

把「加载后要读 2 万多字才知道先做什么」改成「60 秒能定位、按需深挖」，同时不丢可执行细节与历史教训。

## 前后对比

| 指标 | 重构前（实际加载副本） | 重构后 |
|---|---:|---:|
| 主文件字符数 | 23,445 | 5,865 |
| 主文件行数 | 476 | 181 |
| 一级/二级标题 | 17 个（含重复与旧路径） | 10 个，按「决策卡 → 硬约束 → 工作流 → 通道 → 归档 → 图件 → 故障 → 验收」排列 |
| 五轴归档 | 未写入主文件 | 主文件 60 秒版 + `references/archive.md` 详细契约 |
| 通道/模型 | 旧脚本、旧模型、暂停与恢复互相矛盾 | `references/channels.md` 单一当前口径 |
| 历史细节 | 与当前规则混在一起 | `references/legacy-playbook.md` 原文保留，主文件只留当前路径 |

## 新的阅读顺序

1. 先读 `SKILL.md` 的「60 秒决策卡」与「十条硬约束」；
2. 按任务读「工作流」对应 Phase；
3. 要执行时读 `references/channels.md`（模型、附件、轮询、取文）；
4. 落盘时读 `references/archive.md` 与 `references/figures.md`；
5. 需要旧 Trap 或旧脚本时读 `references/legacy-playbook.md` / `browser-chain.md`。

## 迁移映射

| 旧内容 | 新位置 |
|---|---|
| 旧版 Phase 0–3、Hard rules、Trap 细节 | `references/legacy-playbook.md`（全文保留） |
| 五轴、batch.json、校验器、索引 | `references/archive.md` |
| 图件 data-URI SVG、PNG、回填 | `references/figures.md` |
| 模型切换、附件、轮询、取文、故障 | `references/channels.md` |
| QQ NT/本地实现/MCP/告警 | `references/local-pipeline.md` |
| 旧 `gpt_consult_retry.js` 等脚本说明 | `references/legacy-playbook.md`，并标注为历史路径 |

## 这次解决的矛盾

- **Gemini 暂停 vs 恢复**：主文件只写 2026-12-05 恢复后的当前口径；暂停条款留在 `legacy-playbook.md`，不再让读者以为现在不能用。
- **`outputs/consult` vs `consult/`**：统一为工作区下的 `consult/`；旧前缀只作为历史说明。
- **每轮整包 vs Gemini 带 zip 必断**：GPT 强制整包；Gemini 网页明确写成「内联 E1–E9」例外，必须整包就改用 GPT。
- **旧 `gpt_consult_retry.js` vs Playwright MCP**：主文件与 `channels.md` 以当前 Playwright MCP 路径为准；旧脚本只在历史手册里保留。
- **Dual-channel vs 单通道**：默认单通道；只有用户明确要两组完整方案时才顺序跑 GPT → Gemini，不并行。

## 验证

- `skill` 工具重新加载后，描述已变为「five-axis layout」，正文首节为「60 秒决策卡」。
- 主文件引用的 `references/archive.md`、`figures.md`、`channels.md`、`local-pipeline.md`、`legacy-playbook.md` 均存在。
- 主文件引用的 `scripts/build_consult_prompt.py`、`split_parts.py`、`svg2png.cjs`、`check_structure.py` 均存在。
- `check_structure.py` 可运行；当前项目会因 Gemini 缺 `<部分>` 层与组级 `P3_解密与校验` 返回 1，这是已记录的结构偏差，不是脚本错误。

## 已知边界

- 实际加载副本是 `C:\Users\<you>\.agents\skills\gpt-consult`；`C:\Users\<you>\.dsh\skills\gpt-consult` 已同步为同一份主文件；旧 117KB 详细正文保留在 `.dsh/references/legacy-rich.md`。后续若要彻底去重，可把 `.dsh` 改成指向 `.agents` 的联接。
- 细节仍在 references 里，主文件不重复；遇到异常先查 `channels.md` 的故障表，再查 `browser-chain.md` 的 Trap 清单。
## 2026-12-06 第二轮：按 GPT 方案落地 P0

- 新增 `references/gate-contract.md`：任务路由、H01–H10、11 状态状态机、G0–G4 五道门、12 个回归场景、快速路径。
- 新增 `scripts/check_consult.py`：按批次校验 `batch.json`、五轴路径、正文五行头、chars / sha256、GFM pipe 行、公式成对、`index.json`；退出码 0/1/2，支持 `--batch`、`--all`、`--allow-legacy`、`--json`。
- `scripts/check_structure.py` 增加 `--batch` 与 `--allow-legacy`：单批次验收不再被历史批次的 Gemini 路径偏差拖成 FAIL。
- 主文件改为「§0 决策卡 → §0.1 加载后先做什么 → §1 H01–H10 → §1.5 状态机与五个停顿点 → Phase 0–4」；每条硬约束有稳定编号，每个 Gate 有进入证据 / 通过条件 / 失败去向。
- 交付验收加入 `check_consult.py`，并把「归档合规」与「结论可进实现」分开写。

### 实测

- `check_consult.py --batch 2026-12-06_B02_skill可读性`：`RESULT: OK`（204,947 bytes / 958 pipe 行 / 107,070 字符）。
- `check_batches.py consult`：exit 0（2026-12-05_B01 双组、2026-12-06_B02 单组均识别）。
- `check_structure.py consult --batch 2026-12-06_B02_skill可读性`：exit 0。
- 全量 `check_structure.py consult` 仍会报 2026-12-05_B01 的 Gemini 旧路径与组级 `P3_解密与校验`；这是历史结构偏差，不是本次回归失败。

### 仍待做

- 把 2026-12-05_B01 的 Gemini 旧路径迁到 `<部分>/<模型>/answer/`，或明确标为 legacy 并补 `BATCH.md`。
- 为所有历史答案补 `index.json`；只在当前批次强制，历史批次用 `--allow-legacy` 降级。
- ~~用 12 个回归场景做一次人工演练~~ → 已落为 `scripts/gate_sim.py`，2026-12-06 实测 **12/12 PASS**；真实发送路径的 G1/G2 证据来自 B02 会话 `6b14c9b0-...`，未做第二次 E2E。
- B01 已显式标 `legacyLayout=true` 并补 `BATCH.md`；全库检查用 `--all --allow-legacy` 只出 WARN。
