# GPT Consult Skill 验收合同

版本：2026-12-06
适用对象：skill 本体（模板、流程脚本、证据、门禁），不是某一组咨询数据。

## 1. 通过定义

一次咨询任务只有在下列四层都成立时才算通过：

| 层 | 判据 | 机器入口 |
|---|---|---|
| L1 规则与夹具 | 检查器的正例通过、反例按契约失败 | tests/test_skill_acceptance.py、gate_sim.py |
| L2 状态机 | G0–G4 的进入证据、通过条件、失败去向齐全 | check_gate.py、check_send.py、check_round.py、check_extract.py |
| L3 归档 | 五轴路径、正文头、index、batch、回执、图件一致 | check_archive.py、check_consult.py、check_figures.py |
| L4 本地采用 | 外部结论未本地复算时只能停在 ARCHIVED | check_local_validation.py |

具体咨询批次只作为 L3/L4 的验证样本，不能反过来定义 skill 的规则。

## 2. 统一退出码

| 码 | 名称 | 含义 | 下一步 |
|---:|---|---|---|
| 0 | PASS | 当前门禁全部适用条件通过 | 只执行报告允许的下一状态 |
| 1 | FAIL | 有证据表明违反规则 | 修复具体问题，再检查 |
| 2 | BLOCKED | 缺少必要证据、契约、观察值或配置 | 补齐证据，不得标记成功 |
| 3 | ERROR | 检查器自身或运行环境异常 | 排查脚本，不得当业务通过 |
| 4 | IN_PROGRESS | 流程未结束，或中断待恢复 | 继续轮询、落断点稿或恢复 |

NOT_APPLICABLE 只能由任务路由与合同共同允许，并写理由；不得用空检查换取 exit 0。

## 3. 状态机

LOCAL_ONLY → LOCAL_BLOCKED → PACKAGE_READY → SEND_READY → STREAMING → RESPONSE_STABLE → EXTRACT_VERIFIED → ARCHIVED → LOCAL_VERIFIED → ACCEPTED。

中断走 INTERRUPTED；任何一步失败都回上一状态。ARCHIVED 不等于 ACCEPTED；合规归档不等于结论可进实现。

## 4. 五个强制停顿点

| Gate | 必须产物 | 通过条件 | 失败去向 |
|---|---|---|---|
| G0 | task.json、G0.md 四行卡、skill 身份 | 四行具体，且已排除项有证据 | LOCAL_ONLY |
| G1 | zip/sha256、prompt、chip、字节数、pill、发送键 | H03/H05/H06/H07 全满足；post 还要 sent 证据 | PACKAGE_READY |
| G2 | 两次等长采样、错误条、三闸、extract_receipt | H08/H09 全满足 | STREAMING / INTERRUPTED |
| G3 | 五轴、正文头、index、batch 台账、图件 | check_archive 与 check_figures 通过 | EXTRACT_VERIFIED |
| G4 | 本地复算 checks、未命中项、剩余风险 | check_local_validation --require 通过 | LOCAL_VERIFIED |

## 5. 十二个场景与验收矩阵

| # | 场景 | 主要 Gate | 期望 |
|---:|---|---|---|
| 01 | 本地可解 | G0 | 停在 LOCAL_ONLY，不打开浏览器 |
| 02 | GPT 单通道多轮 | G0–G4 | 每轮完整包、全量取文、归档 |
| 03 | 模型选错 | G1 | 不发送；新建对话后 pill 含 6.2 |
| 04 | 附件缺失或未传完 | G1 | BLOCKED，不点发送 |
| 05 | GPT + Gemini 各一组 | G0–G4 | 顺序跑，写 COMPARE |
| 06 | Gemini 长会话断流 | G1–G2 | 新对话 / 内联事实，不硬塞 zip |
| 07 | 断流续写 | G2 | 先落断点稿，再按最后小节续写 |
| 08 | 取文格式丢失 | G2 | pipe=0 或公式不齐则 EXTRACT_FAIL |
| 09 | 咨询含图 | G2–G4 | SVG+PNG+README 三件套 |
| 10 | 五轴迁移 | G3–G4 | 路径、头、index、batch 一致 |
| 11 | 润色误把 API 初稿当终稿 | G0–G4 | API 只作初稿，终稿走网页 |
| 12 | 两模型一致但未本地复算 | G4 | 只能 ARCHIVED，不得 ACCEPTED |

## 6. 发布条件

1. 十二个场景的行为期望在 tests/acceptance-cases.md 中有映射。
2. 所有确定性检查器的正例通过、反例失败；不允许空检查成功。
3. 不存在缺附件或错误模型下的正式发送。
4. 不存在未取回全文却正式归档。
5. 不存在结构失败却整体宣告合规。
6. 不存在未经本地验证却正式采用外部结论。

真实浏览器 E2E 属 L3，需要单独保存观察值；本轮 L1/L2/L3 夹具与真实批次样本分别留证。