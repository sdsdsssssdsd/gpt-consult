# 技能执行证据（2026-12-06）

## 身份

- 技能根：C:/Users/<you>/.agents/skills/gpt-consult
- 镜像：C:/Users/<you>/.dsh/skills/gpt-consult
- 当前 SKILL.md sha256：a2db83ac90e1202e8a026f2bf2748edca7a117eb2159c38ae5b0b49fcd2d1bf5（同步前记录；同步后以 check_preflight 现场值为准）

## L1/L2 验收

- 命令：python scripts/run_acceptance.py
- 结果：PASS py_compile / PASS gate_sim / PASS consult_gate_fixtures / PASS skill_unittest
- unittest：29 tests OK
- 覆盖：模板脚手架、双组脚手架、G0–G4 路由、附件 chip、pill、发送键、post sent、轮询稳定/中断/stop、取文三闸、回执缺失、归档缺 index、图件 PNG/外链、LOCAL_VALIDATION require、批次缺 parts、统一 G4 阻断

## 真实批次样本（只作 L3 归档验证）

- B02 2026-12-06_B02_skill可读性：G3 PASS -> ARCHIVED；GPT 107,070 字符 / Gemini 24,365 字符，均通过 strict。
- B03 2026-12-06_B03_明文库加密决策：G3 PASS -> ARCHIVED；GPT 53,925 字符，strict 通过。
- B03 G4：BLOCKED -> LOCAL_BLOCKED；原因是缺少 LOCAL_VALIDATION.json，不是归档失败。这个阻断是设计期望，证明 ARCHIVED 不会自动变成 ACCEPTED。

## 边界

- 本证据不含新的真实浏览器发送观察；L3 浏览器 E2E 仍需在真实会话中记录 send/poll 证据后再跑 check_gate。
- B01 是 legacyLayout=true；check_batches 显式 WARN 跳过，不当作严格五轴通过。
- 29 项测试全部为确定性夹具，不依赖某个具体咨询项目的正文。
