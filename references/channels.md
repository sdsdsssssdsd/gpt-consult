# 通道、模型与取文（当前口径）

> 使用契约：先读 `gate-contract.md` 的 H03 / H04 / H06 / H07 / H08 与 G1 / G2；本文件只解释怎么做，不替代门禁。

> 主 SKILL 只给选择表；这里放可执行细节。历史 Trap 全量仍在 `browser-chain.md`，本文件以 2026-12-06 可复现路径为准。

## 1. 运行模式

| 模式 | 何时用 | 纪律 |
|---|---|---|
| 本地单通道（默认） | 绝大多数任务 | 本机主模型先读、先跑、先写；不要因为“想问一下”就开外部 |
| 外部第二意见（GPT） | 本地读/跑仍不能回答，或用户明确要 GPT | 只开一条 GPT consult；不与其他模型并行同一问题 |
| 双通道方案（显式要求） | 用户明确要“GPT 与 Gemini 各一组完整方案” | 顺序执行：GPT 跑满 → 新对话 Gemini 跑满 → COMPARE；不并行、不中途切模型 |

用户原话（2026-12-06）：默认只走主通道；确实需要外部意见时，才单独开一条 GPT consult；不要同时把同一个问题分发给多个模型。

## 2. 模型选择

| 通道 | 当前型号 / 判据 | 强项 | 不要用来 |
|---|---|---|---|
| 网页 GPT | `GPT-6.2 思考更充分`，pill 含 `6.2`（常显示 `6.2极高`） | 完整压缩包、长 prompt、硬推理、代码、结构化输出 | 中文长文的语感终稿（可用，但不是最优） |
| 网页 Gemini | `gemini-4-carbon` 家族（站点常统一显示该值） | 中文长文、公式/LaTeX、章节成稿 | 带 zip 的长包、超长单轮、旧会话累计 >20 万字符 |
| API Gemini | `gemini-3-flash-preview`（`api.zhangsan.shop`） | 批量初稿、分段预润色 | 终稿；统计量归属与术语会漂 |
| WorkBuddy | 本机腾讯桌面端 | 腾讯文档/企微/QQ 邮箱/资料库；独立编码者 | 常规第二意见；不与主模型并行 |
| 本地主模型 | 本机 DSV4.1 Flash | 读仓库、跑实验、写实现、算统计 | 需要外部语义裁决时 |

## 3. 切 GPT-6.2：只认 pill 文本

站点模型选择器有三层坑：pill 是展示控件；模型项是 `div.__menu-item` 不是 button；真鼠标坐标会被相邻项抢。可行做法：

1. 真鼠标点 `button.__composer-pill` 打开菜单；
2. 对目标 `.__menu-item` 派发完整指针序列（`clientY = rect.y + 8`）；
3. `page.goto('https://share.zhangsan.cool/')` 新建对话，再读 pill。

```js
const el = [...document.querySelectorAll('.__menu-item')]
  .find(n => ((n.innerText || '').replace(/\s+/g, ' ').trim()).indexOf('GPT-6.2 思考') === 0);
const b = el.getBoundingClientRect();
const opt = { bubbles: true, cancelable: true, clientX: b.x + b.width / 2, clientY: b.y + 8, button: 0 };
for (const t of ['pointerover', 'pointerenter', 'pointerdown']) el.dispatchEvent(new PointerEvent(t, opt));
el.dispatchEvent(new MouseEvent('mousedown', opt));
el.dispatchEvent(new PointerEvent('pointerup', opt));
el.dispatchEvent(new MouseEvent('mouseup', opt));
el.dispatchEvent(new MouseEvent('click', opt));
```

判据只有一个：`document.querySelector('button.__composer-pill').innerText` 含 `6.2`。刷新旧对话无效；必须新建对话。

### Gemini 网页：`gemini-4-carbon` 家族

1. 新建对话，按 `Escape` 关掉可能打开的侧栏；
2. `Ctrl+Shift+M` 打开模型选择器（比点 pill 稳）；
3. 真鼠标移到 `Gemini 系列`，停 2 秒；对二级项派发同一套指针序列；
4. 判据：pill 变成 `gemini-4-…` 家族（站点常统一显示 `gemini-4-carbon`）；
5. 先发 8–10 字符探针 `1+1 等于几？`，答出才投正式内容；
6. 切换只对新对话生效；旧对话累计 >20 万字符后秒断，直接新建对话，不要重切模型。

## 4. 附件：GPT 强制整包，Gemini 网页是例外

### GPT

每一轮（首投、追问、re-ask、换对话重问）都重新上传同一份完整 zip：

```text
QUESTION.md + DELTA.md + raw/ + src/ + contract/
```

发送前三次核对：

1. composer 内出现附件 chip，文件名与本地一致；
2. 本地 zip 字节数与上传前记录一致；
3. 发送键 `aria-disabled` 由 `true` 轮询到 `false`。

### Gemini 网页

实测带 zip 的 634 字符首发秒断（DOM 0 字符）；改用内联 `E1–E9` 事实后，P0–P5 可一次成稿。因此：

- **Gemini 网页默认不带 zip**，把证据压缩成 9–12 条带编号的事实，直接贴在 prompt 里；
- 每轮只写一个部分，代码块 ≤40 行，计划任务 XML 改成参数表 + 一行命令；
- 若任务必须整包，改用 GPT；不要对 Gemini 反复重传 zip。

例外必须写进 `DELTA.md` 与批次 `batch.json`，不能让读者以为“每轮都附了包”。

## 5. 发送与轮询

发送前：

- 正文用 `locator.fill()`，不要用 `browser_type`（`\n` 会被当 Enter 半途发送）；
- 发送键按 `aria-label` / `data-testid` 匹配 `/send|发送/i`，取最后一项；
- 只读一次 `aria-disabled` 会把“附件还在传”误判成“发不出去”。

完成判据（两条同时成立）：

1. `stop` / 停止回答按钮消失；
2. 本轮 assistant 文本长度连续 2 次采样（间隔 ≥60 s）不再增长。

先判错误条，再判长度：出现「本轮响应中断，已保留接收到的内容」时，不要当完成，立刻落档已收到部分。

## 6. 全量取文：接口优先，DOM 只作单轮

```js
const id = location.pathname.split('/').pop();
const r = await fetch(`/backend-api/conversation/${id}`, {
  headers: { accept: 'application/json' }, credentials: 'include'
});
const j = await r.json();
let n = j.current_node, chain = [];
while (n && j.mapping[n]) { chain.push(j.mapping[n]); n = j.mapping[n].parent; }
chain.reverse();
const texts = chain
  .filter(x => x.message?.author?.role === 'assistant')
  .map(x => (x.message?.content?.parts || []).join(''))
  .filter(s => s.trim());
return { cid: j.conversation_id, n: texts.length, chars: texts.map(s => s.length) };
```

落盘前三道闸：

1. GFM pipe 行 > 0（表格没散架）；
2. `\(` 与 `\)` 成对，或 `$$` 块 > 0（公式是 TeX）；
3. 字符数 > 同轮 `innerText` 长度。

只满足 stop + 长度、不满足三道闸的稿子，按“未取回”处理，不进入正文。

## 7. 常见故障

| 症状 | 判断 | 处置 |
|---|---|---|
| 发送键一直 `true` | 附件还在上传 | 轮询到 `false`，不要连点 |
| stop 消失但文本还在长 | 流式未结束 | 再等一轮，不要落档 |
| 文本长度稳定但无 stop | 可能已挂载完成 | 再采一次，确认 2 次不变 |
| 「本轮响应中断」 | 通道/载荷失败 | 先落档；Gemini 换新对话；GPT 重发完整包；仍断则拆问 |
| Gemini 旧会话秒断 | 会话累计过长 | 新建对话，不重切模型 |
| 空答案（只有开场白） | 请求太宽或附件处理失败 | 收窄到一轮一项，重发完整包 |
| 重复段落 | DOM/接口重复流 | 按整段精确包含去重，保留最长完整版 |
| 公式半截 | 假完成 | 结构校验不过，重发该部分 |

## 8. 图件

图不是附属品：回复里的流程图/判定树是 data-URI SVG。取文时同时取 SVG 原件与页面渲染 PNG，细节见 `figures.md`。只取 SVG、PNG 靠本地补 = 不合规；只取 PNG、丢 SVG 源码 = 不可编辑。

## 9. 详细 Trap

选择器、登录态、附件 chip、Trap 1–14、旧脚本的完整记录在 `browser-chain.md`。本文件只保留当前主路径；遇到异常再去 Trap 清单里对号。
