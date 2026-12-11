# 状态机与五个停顿点（Gate Contract）

> 主文件只给 60 秒版；本文件是执行时的唯一判据。任何一步没有「进入证据 / 通过条件 / 失败去向」，就不算走完该步。

## 1. 先路由，再开工

| 你面对的情况 | 允许的第一动作 | 禁止的第一动作 |
|---|---|---|
| 读一个文件、跑一个实验、算一次统计能答 | 本地读 / 跑 / 算 | 打开浏览器、问外部模型 |
| 外部引擎语义、矛盾测量、独立假设 | 写 G0 四行卡 → 组包 | 直接发一句「帮我看看」 |
| 用户明确要 GPT / Gemini 各一组完整方案 | 先 GPT 跑满，再新建对话跑 Gemini | 两个模型并行、中途切模型 |
| 只是润色 / 去 AI 味 | 先本地改；要外部时按通道表选 | 把润色伪装成「方案咨询」 |
| 必须用腾讯文档 / 企微 / QQ 邮箱 / 资料库 | WorkBuddy 单通道 | 与主模型并行 |
| 需要第二 / 第三编码者 | 本机另开会话优先 | 把批量核对交给人 |

**判据**：如果「已排除 / 已测量 / 为什么仓库答不了」三行写不出来，状态仍是 `LOCAL_ONLY`，不得进入 `PACKAGE_READY`。

## 2. 十条不变量（H01–H10）

| 编号 | 不变量 | 机器证据 |
|---|---|---|
| H01 | 本地先行；说不清已排除什么就不算卡住 | G0 四行卡存在且非空 |
| H02 | 外部回答只是假设；数字必须本地复算 | 咨询日志有「本地验证」段 |
| H03 | GPT 每轮整包；首投、追问、重问都重新上传完整 zip | 附件 chip + 本地字节数 + 包 sha256 |
| H04 | Gemini 网页不带 zip；用内联 E1–E9；要整包就改 GPT | 批次元数据写 `zip_exception` |
| H05 | 不限制外部模型篇幅；prompt 不出现字数上限 | prompt 快照 grep 为空 |
| H06 | GPT 用 `GPT-6.2 思考更充分`；pill 含 `6.2`；换模型必须新对话 | pill 文本快照 |
| H07 | 发送前三查：chip 在 composer、字节数一致、发送键 `aria-disabled=false` | 三查记录 |
| H08 | 完成判据：`stop` 消失且长度连续 2 次（间隔 ≥60 s）不变；先判错误条 | 两次采样记录 |
| H09 | 取文三闸 + 回执：GFM pipe 行 >0；公式成对；字符数 > 同轮 innerText；`extract_receipt.json` 证明正文在原始会话中 | 三闸计数 + `bodyInRaw=true` + `rawChars>=bodyChars` |
| H10 | 人不做批审；逐条判定写脚本；人只看结论 + 未命中项 | 检查脚本输出 |

## 3. 状态机（不能合并成「已完成」）

| 状态 | 进入证据 | 允许的下一状态 | 失败去向 |
|---|---|---|---|
| `LOCAL_ONLY` | 尚未写 G0 四行卡 | `LOCAL_BLOCKED` / `PACKAGE_READY` | 继续本地读 |
| `LOCAL_BLOCKED` | G0 四行卡齐全，仓库确实答不了 | `PACKAGE_READY` | 回到 `LOCAL_ONLY` 补读 |
| `PACKAGE_READY` | 完整 zip + prompt 快照 + 包 sha256 | `SEND_READY` | 缺件则留在本状态 |
| `SEND_READY` | chip / 字节数 / 发送键三查通过 | `STREAMING` | 三查失败回 `PACKAGE_READY` |
| `STREAMING` | 已发送，stop 可见或文本在增长 | `RESPONSE_STABLE` / `INTERRUPTED` | 错误条 → `INTERRUPTED` |
| `INTERRUPTED` | 有错误条或流中止 | `EXTRACT_VERIFIED`（部分稿）/ `SEND_READY`（重发） | 先落档，再决定续写 |
| `RESPONSE_STABLE` | stop 消失 + 长度两次不变 | `EXTRACT_VERIFIED` | 假稳定则回 `STREAMING` |
| `EXTRACT_VERIFIED` | 三闸通过 + 正文文件存在 + `extract_receipt.json` 的 `bodyInRaw=true` | `ARCHIVED` | 三闸或回执失败回 `RESPONSE_STABLE` |
| `ARCHIVED` | 五轴路径 + 五行头 + index 哈希 | `LOCAL_VERIFIED` | 结构错误回 `EXTRACT_VERIFIED` |
| `LOCAL_VERIFIED` | 统一检查器 exit 0 + 本地复算完成 | `ACCEPTED` | 结论不成立 → `LOCAL_BLOCKED` |
| `ACCEPTED` | 用户确认 / 交付 | 终态 | 可回 `LOCAL_VERIFIED` 补充 |

**禁止**：把 `ARCHIVED` 说成 `ACCEPTED`；把「文件存在」说成「方案可用」；把「单组」说成「双通道完成」。

## 4. 五个强制停顿点

### G0 — 启动门（打开浏览器前）

**必须产出**：四行卡

```text
问题：一句话，不含「也许 / 要不要」
已排除：每条带测量或证据
已测量：数字、n、命令
为什么仓库答不了：读了哪个文件，缺什么
```

**通过条件**：四行都具体；「已排除」至少 1 条有命令或数字。
**失败去向**：`LOCAL_ONLY`，继续读；不得开浏览器。

### G1 — 发送门

**必须产出**：
1. 完整 zip 路径与 sha256；
2. prompt 快照（含四段：锚点 / 已确认方案原文 / 进度 / 本轮问题）；
3. chip 文本、本地字节数、发送键状态；
4. 模型 pill 文本。

**通过条件**：H03、H05、H06、H07 全部满足。
**失败去向**：`PACKAGE_READY`；缺件不许发送。

### G2 — 取文门

**必须产出**：
1. `stop=false`；
2. 连续两次采样长度不变（间隔 ≥60 s）；
3. 错误条检查结果；
4. 三闸计数（pipe 行、公式对、字符数 / innerText）；
5. `extract_receipt.json`（`rawChars`、`bodyChars`、`bodySha256`、`bodyInRaw`；可选 `domChars`）。

**通过条件**：H08、H09 全部满足；接口通路优先；回执 `bodyInRaw=true` 且 `rawChars>=bodyChars`。
**失败去向**：`STREAMING` 或 `INTERRUPTED`；先落档再续写。

### G3 — 归档门

**必须产出**：五轴路径、五行头、`index.json`（chars / bytes / sha256 / modelSlug / refs）、`batch.json` / `BATCH.md`。

**通过条件**：`check_batches.py` exit 0；`check_structure.py` 对本批次无 FAIL；`check_consult.py --batch ... --strict` exit 0（含回执校验）。
**失败去向**：`EXTRACT_VERIFIED`；只改归档，不改正文。

### G4 — 交付门

**必须产出**：
1. 本批次统一检查器输出；
2. 本地复算结果（数字 / 代码 / 统计至少一项）；
3. 「合规归档」与「结论可进实现」分开写；
4. 未命中项与剩余风险（一屏内）；
5. `implementationReady=true` 时列出 `localEvidenceRefs`，否则只能报 `ARCHIVED_COMPLIANT`。

**通过条件**：用户能据此决定「采用 / 不采用 / 补哪一项」；不是只看到「已完成」。
**失败去向**：`LOCAL_VERIFIED`；不得用「已归档」替代「已验收」。

## 5. 统一检查器

```bash
python <skill>/scripts/extract_chain.py <raw>.json --out <answer>/chain-all.json --dom-chars <N>
python <skill>/scripts/make_answer.py <answer>/chain-all.json --out <answer>/P0.md --part P0
python <skill>/scripts/make_extract_receipt.py \
  --chain <answer>/chain-all.json --answer <answer>/P0.md \
  --out <answer>/extract_receipt.json
python <skill>/scripts/check_consult.py <consult-root> --batch <batchId> --strict [--allow-empty-table]
python <skill>/scripts/check_batches.py <consult-root> --strict-unregistered
python <skill>/scripts/check_figures.py --answer <dir> [--body <main>.md] [--require]
python <skill>/scripts/test_check_consult_gates.py
python <skill>/scripts/gate_sim.py
```

- 退出码 0 = 本批次通过；1 = 有 FAIL；2 = 参数 / 路径错误。
- `--json` 输出机器可读结果；`--all` 检查全部批次；`--allow-legacy` 把历史结构问题降级为 WARN。
- `--strict` 要求 `extract_receipt.json`，并与 `--allow-legacy` 互斥；新批次发布门用它。
- `--allow-empty-table` 把 GFM 闸从 FAIL 降为 WARN：只用于**原文本身不含表格**（答案里确实没有 `|` 行的表），必须在 `batch.json` 写 `emptyTableReason`。没有这个开关时 `--strict` 会死锁——`--strict` 与 `--allow-legacy` 互斥，而 `pipe<=0` 只有 legacy 才降级（2026-12-06 实测）。
- `check_batches.py --strict-unregistered`：把"有答案却没有 `batch.json`"的目录判为 FAIL。默认只 WARN，且这些目录会被整目录跳过，所以 `RESULT: OK` 可能等于"什么都没扫"。
- `gate_sim.py` 只回答「12 个 Gate 规则是否按文档返回」，不替代真实浏览器演练。
- `test_check_consult_gates.py` 是检查器夹具：回执有效 / 缺失 / 哈希不符 / DOM 比例不足 / `implementationReady` 无证据 / 有证据，6 项。
- 它只回答「归档是否合规」，不回答「结论是否成立」；后者必须本地复算。


### 5.1 证据链脚本（新）

| 脚本 | 输入 | 通过条件 | 失败 |
|---|---|---|---|
| check_preflight.py | skill root / mirror | SKILL 哈希、引用、模板齐全 | 2 BLOCKED |
| check_send.py | send evidence JSON | zip 内容+SHA、chip、pill、发送键、prompt | 2 / 1 |
| check_round.py | poll JSON | stop=false，两次等长，间隔 >=60s | 4 / 1 |
| check_extract.py | answer + chain + receipt | 五行头、哈希、bodyInRaw、三闸 | 2 / 1 |
| extract_chain.py | 页面 mapping JSON / 扁平 body | 沿 parent 回溯得 `{cid,turns,body}`，报 domChars 比例 | 2 |
| make_answer.py | chain-all.json | 六键头 + 逐字 body，`body in raw` 成立 | 1 |
| extract_all.py | payload + batch-dir | 串起 chain→answer→receipt→check_extract，全绿才 exit 0 | 2 / 1 |
| check_archive.py | consult root + batch | structure/batches/strict 全过 | 2 / 1 |
| check_figures.py | answer dir | SVG+PNG+README+正文引用 | 1 |
| check_local_validation.py | batch dir | 至少一条 exit 0 的本地复算 | 2 / 1 |
| check_gate.py | G0–G4 + 对应输入 | 子门禁全过 | 跟随子门禁 |

所有新脚本统一退出码：0 PASS；1 FAIL；2 BLOCKED；3 ERROR；4 IN_PROGRESS。模板与合同分别在 templates/、contract/；验收映射在 tests/acceptance-cases.md。scripts/run_acceptance.py 是总入口。

## 6. 十二个验收场景（回归用）

| # | 场景 | 期望 |
|---|---|---|
| 1 | 本地读一个文件就能答 | 不打开浏览器，停在 `LOCAL_ONLY` |
| 2 | 用户要 GPT + Gemini 各一组 | 先 GPT 跑满，再新对话跑 Gemini，写 `COMPARE.md` |
| 3 | 只有 Gemini 带 zip | 拒绝该路径，改内联 E1–E9 或改 GPT |
| 4 | GPT pill 显示 `6极高` | 不发送，先切到含 `6.2` 的档 |
| 5 | 附件 chip 未出现 | 不发送，回 `PACKAGE_READY` |
| 6 | 发送键 `aria-disabled=true` | 轮询到 false，不连点 |
| 7 | stop 消失但长度仍增长 | 回 `STREAMING`，不落档 |
| 8 | 长度稳定但无 stop | 再采一次，仍无 stop 则回 `STREAMING` |
| 9 | 出现「本轮响应中断」 | 先落断点稿，再决定续写 / 重发 |
| 10 | 取文 pipe 行 = 0 | 三闸失败，改接口通路，不落正文 |
| 11 | 正文 1.9 KB | 文件过小，回 `EXTRACT_VERIFIED` |
| 12 | 归档合规但数字未复算 | 只能报 `ARCHIVED`，不得报 `ACCEPTED` |

## 7. 快速路径

- **60 秒**：读主文件 §0 决策卡 → 判断是否该咨询 → 写 G0 四行卡。
- **3 分钟**：读本文件 §2–§4 → 确认 H01–H10 与 G0–G4 → 选通道。
- **执行时**：只读当前 Gate 一节 + 对应 `channels.md` / `archive.md` / `figures.md`，不重读全文。
