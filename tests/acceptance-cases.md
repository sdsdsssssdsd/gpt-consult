# 12 个验收场景的测试映射

本表把 B02 方案里的 12 个行为场景映射到确定性测试。L1 是脚本级正反例；L2 是状态机与证据链；L3 才需要真实浏览器。L1/L2 在 test_skill_acceptance.py 与 gate_sim.py 中执行；L3 的批次样本只作归档验证，不能替代真实浏览器观察。

| # | 场景 | 层级 | 测试 / 命令 | 期望 |
|---:|---|---|---|---|
| 01 | 本地可解，不开浏览器 | L1/L2 | test_gate_g0_g1_g2_g3_g4 的 G0 分支 | LOCAL_ONLY |
| 02 | GPT 单通道多轮 | L2 | test_send_pre_and_post、test_round_stable_and_interrupted、test_gate_g0... | G1/G2 通过，不跳过 |
| 03 | 模型选错 | L1 | test_send_wrong_pill_fails | PILL_NOT_6.2，不发送 |
| 04 | 附件缺失或未传完 | L1 | test_send_missing_chip_blocks | BLOCKED |
| 05 | GPT + Gemini 各一组 | L2 | test_dual_scaffold / gate_sim 02 | 顺序双组、COMPARE |
| 06 | Gemini 长会话断流 | L1 | test_send_gemini_zip_blocked | ZIP_NOT_ALLOWED |
| 07 | 断流续写 | L1/L2 | test_round_stable_and_interrupted | INTERRUPTED，先落断点稿 |
| 08 | 取文格式丢失 | L1 | test_extract_pass_and_table_fail | GFM_TABLE_MISSING |
| 09 | 咨询含图 | L1/L2 | test_archive_and_figures、test_figures_missing_png_fails | 三件套齐全 |
| 10 | 五轴迁移 | L1/L2 | test_archive_missing_index_fails | 结构失败不得整体合规 |
| 11 | 润色误把 API 初稿当终稿 | L2 | gate_sim 02 / 03；路由见 SKILL 第 0 节 | 不冒充网页终稿 |
| 12 | 两模型一致但未本地复算 | L1/L2 | test_gate_g4_without_local_blocks | 只能 ARCHIVED，不得 ACCEPTED |

## 运行入口

    python scripts/run_acceptance.py

它依次执行 py_compile、gate_sim、test_check_consult_gates、unittest；任何一项非零即整体失败。

## 真实样本

真实 consult/GPT/2026-12-06_B02_skill可读性 与 consult/GPT/2026-12-06_B03_加密决策 只作为 L3 的归档样本：它们可以证明真实正文、表格、公式、回执能被检查器读取；不能证明新版 skill 在每一次浏览器任务中都不会漏传附件。后者仍需新的真实 E2E 观察。
