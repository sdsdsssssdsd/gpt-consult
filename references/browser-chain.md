# The browser chain (verified)

Everything below was executed and verified end-to-end; the traps cost real
calls to rediscover, so they are written down explicitly.

## Endpoints

```
session URL   不要再用固定的旧会话 URL —— 见下方「每次开新对话」
site          ChatGPT front-end (sidebar / history / 创建新聊天)
upload roots  E:\py\浏览器MCP            ← files must live under one of these
              E:\py\浏览器MCP\output     ← preferred; also where tool output lands
```

### 每次开新对话（强制）

**规则：每一轮 consult 一律从新对话开始，不要去翻上一次的会话 URL。**

- 旧做法是硬编码 `https://share.zhangsan.cool/c/<旧会话 id>`。后果：会话丢上下文、
  历史串味、还容易被站点的 SPA 重定向回 `/home` 导致"找不到输入框"（2026-10-12 实测）。
- 正确入口：`https://share.zhangsan.cool/`（站根 = 新对话），或点侧边栏的
  `创建新聊天`（`a[href="/"]`）。**不要**依赖任何 `/c/<uuid>` URL。
- 同一轮咨询内部的追问/再问（bounded polling，≤3 次）**留在同一个对话里**；
  换一轮咨询才开新对话。
- 贴首条消息前先确认：`turnCount === 0`（干净的新对话）。
- 会话 URL 只用于**记录**（写进留档），不用于下次进入。

确认输入框可用的判定（快照会说 disabled，别信）：

```js
() => {
  const pm = document.querySelector('.ProseMirror[contenteditable="true"]');
  const send = document.querySelector('button[data-testid="send-button"]');
  return { pmFound: !!pm, pmEditable: pm?.getAttribute('contenteditable'),
           pmVisible: (pm?.getBoundingClientRect().height || 0) > 0,
           sendDisabled: send ? send.disabled : null,
           turnCount: document.querySelectorAll('[data-testid^="conversation-turn-"]').length };
}
```

Files **outside** those roots cannot be uploaded — copy or zip into them first.
`browser_evaluate`'s `filename` output also resolves under that root.

## Key selectors

| element | selector | note |
| --- | --- | --- |
| composer | **`form .ProseMirror[contenteditable="true"]`** | ⚠️ **必须带 `form` 限定**，见 Trap 7 |
| composer（未限定） | `.ProseMirror[contenteditable="true"]` | 页面有**两个**时 `.first()` 会选错，见 Trap 7 |
| composer (old) | `#prompt-textarea` | 旧版是 `div[contenteditable="true"]`；现在**这个 id 已不存在**（2026-10-12 复核仍成立） |
| send | `button[data-testid="send-button"]` | `disabled=false` only after text is present |
| attach ("+") | `button[aria-label="添加文件等"]` | opens the attachment menu |
| menu item | `text=从电脑上传` | second click; ends in `[File chooser]` |
| stop / streaming | `[data-testid="stop-button"]` | present ⇔ the answer is still generating |
| turns | `[data-testid^="conversation-turn-"]` | role via descendant `[data-message-author-role]` |

## Sequence

```
0  打包：**现打完整包**（QUESTION.md + **DELTA.md** + raw/ + src/ + contract/，一件不少）
   → 落进上传根 E:\py\浏览器MCP\（或其 output\）→ 核成员与 QUESTION.md 的引用逐条对上
   → 文件名带轮次/时间戳（不许复用同名旧包）
0b browser_navigate("https://share.zhangsan.cool/")    # 站根：新对话。绝不使用旧 /c/<uuid>
   ↓ 若不在新对话：点侧边栏 a[href="/"]（创建新聊天）
   ↓ 确认 turnCount === 0
1  browser_evaluate                     # 确认 composer 真的可用（见 Trap 1 / Trap 6 / Trap 7）
2  browser_click  button[aria-label="添加文件等"]
3  browser_click  text=从电脑上传        # result: Modal state [File chooser]
4  browser_file_upload(paths=[<absolute path under the upload root>])
5  browser_run_code_unsafe(fill the composer)   # see Trap 2；选择器用 form 限定（Trap 7）
6  browser_click  button[data-testid="send-button"]
7  browser_evaluate                      # confirm: user turn present + stop-button streaming
8  ... go do other work ...
9  browser_evaluate                      # read the assistant turn once stop-button is gone
10 记下本轮的会话 URL（仅用于留档，不用于下次进入）
```

### 每一步咨询都必须重新附上压缩包（强制）

**规则：每一轮（每一个"部分"）发送时，都重新走一遍 ②→④ 的附件流程，
即使这一轮就在同一个对话里追问、即使上一轮已经传过同一个 zip。**

理由（用户 2026-10-12 明确指出）：外部模型的**记忆性不可靠**——
它可能只记得"有这么一个包"，却记不住包里的字段表、阈值、既有约束；
一旦它开始凭印象回答，产出的就是**看起来很对、实际与材料脱节**的内容。
重新附件的成本是一次点击，代价远低于让整部分方案跑偏。

判据（发之前自检，缺一不可）：

```js
() => ({
  // 附件 chip 必须存在；这是 Trap 3 的 DOM 判定，不看快照
  attachmentChips: [...document.querySelectorAll('[class*="attachment"], [data-testid]')]
    .map(e => (e.innerText || '').trim()).filter(t => /\.zip$|压缩归档/.test(t)),
  // 真正的输入框里必须有本轮文本
  composerLen: (document.querySelector('form .ProseMirror[contenteditable="true"]')?.innerText || '').length,
  sendReady: document.querySelector('button[data-testid="send-button"]')?.getAttribute('aria-disabled') === 'false'
})
```

⚠️ 附件 chip 的可靠选择器是"带 `移除文件*：<文件名>` 的按钮"——
它比 `[class*="attachment"]` 稳，实测可用：

```js
[...document.querySelectorAll('button')]
  .map(b => b.getAttribute('aria-label') || '')
  .filter(l => /移除文件/.test(l))        // → ["移除文件1：vis-consult.zip"]
```

同一轮内的**追问**（bounded polling 的 re-ask）不必重新附件——
那是在质疑已有答案，不是在要新内容。判断标准：**要它产出新内容 → 重新附件；
要它澄清已有内容 → 可以不附**。

## Trap 1 — the snapshot lies about `disabled`

`browser_snapshot` / `browser_find` render the composer and the send button as:

```
textbox "与 ChatGPT 聊天" [disabled]:
    /placeholder: 有问题，随便问
button "发送提示词" [disabled]
```

**They are usable.** The accessibility tree reports contenteditable widgets this
way until the page is interacted with. Do not conclude "the session is
read-only" and do not go looking for a login. Verify in the DOM instead:

```js
() => {
  const ta = document.querySelector('#prompt-textarea');
  const send = document.querySelector('button[data-testid="send-button"]');
  return {
    taFound: !!ta,
    taEditable: ta && ta.getAttribute('contenteditable'),
    taPointerEvents: ta && getComputedStyle(ta).pointerEvents,
    sendDisabled: send ? send.disabled : null
  };
}
```

If `taEditable === "true"` and `sendDisabled === false`, the composer works.

## Trap 2 — `browser_type` will send your message early

`browser_type` sends real key events, so every `\n` in a multi-line question is
an **Enter** — which submits. The message arrives truncated at the first line
break, and you will not notice until the answer is about the wrong thing.

Use `fill` instead (it sets the content and dispatches `input` without key
events):

```js
async (page) => {
  const msg = `…multi-line question…`;
  const ta = page.locator('#prompt-textarea');
  await ta.click();
  await ta.fill(msg);
  await page.waitForTimeout(800);
  const got = await ta.innerText();
  return { len: got.length, head: got.slice(0, 120), tail: got.slice(-120) };
}
```

Always return `len`/`head`/`tail` and eyeball them — that is how you catch a
truncated insert before sending.

## Trap 3 — a snapshot is not a state check

`[File chooser]: can be handled by browser_file_upload` appears in the **tool
result**, not on the page. If you missed it, the upload call silently has
nothing to attach to. After uploading, confirm the attachment exists in the DOM:

```js
() => [...document.querySelectorAll('[data-testid], [class*="attachment"]')]
    .map(e => (e.innerText || '').trim())
    .filter(t => /\.zip$|压缩归档/.test(t))
    .slice(0, 5)
```

## Trap 6 — 编辑器改版了：`textarea[name="prompt-textarea"]` 是**隐藏的 fallback**

2026-10-06 实测（同一条会话 URL）：DOM 里**没有** `#prompt-textarea`。取而代之的是

```html
<div class="wcDTda_prosemirror-parent …">
  <textarea name="prompt-textarea" class="wcDTda_fallbackTextarea" style="display:none"></textarea>
  <div class="ProseMirror ProseMirror-focused" contenteditable="true" role="textbox">…</div>
</div>
```

那个 `<textarea>` **不是**输入框，是 ProseMirror 的降级副本，而且 `display:none`。
最坑的地方是失败**不像失败**：

```
page.locator('textarea[name="prompt-textarea"]').click()
→ TimeoutError: locator.click: Timeout 30000ms exceeded
  log: locator resolved to <textarea …>      ← 找**到**了
       element is not visible                ← 只是不可见
```

它看起来像"页面卡了"，实际是"你选中的是隐藏副本"。
**所以：先用可编辑性 + 可见性判定，再动手** ——

```js
() => {
  const par = document.querySelector('.wcDTda_prosemirror-parent');
  return {
    pmFound: !!document.querySelector('.ProseMirror[contenteditable="true"]'),
    pmVisible: (document.querySelector('.ProseMirror[contenteditable="true"]')
                ?.getBoundingClientRect().height || 0) > 0,
    fallbackHidden: (document.querySelector('textarea[name="prompt-textarea"]')
                     ?.getBoundingClientRect().height || 0) === 0
  };
}
```

填字仍然用 `fill`（Trap 2 不变），读回用 `innerText()`：

```js
const ta = page.locator('.ProseMirror[contenteditable="true"]').first();
await ta.click();  await ta.fill(msg);
```

⚠️ 这一版还会让 Trap 1 的"快照说 disabled"更频繁地出现 ——
`browser_find` 里那个 `textbox "与 ChatGPT 聊天" [disabled]` 同时也是
**fallback** 的 aria-label。判定一律以 DOM 的 `contenteditable` + 可见性为准。

## Trap 7 — 页面有**两个** ProseMirror，`.first()` 会选中"写作块编辑器"（2026-10-12 实测，卡了 4 轮）

助手回复里如果含 **writing block**（大纲/草稿类内容会被渲染成可编辑块），页面上就同时存在：

```
i=0  .ProseMirror[contenteditable]  inside [data-writing-block-fullscreen-editor-region]
     └─ 这是**回复正文的编辑器**，里面装着上一轮的回答（实测 17,030 字符）
i=1  .ProseMirror[contenteditable]  inside <form>，aria-label="与 ChatGPT 聊天"
     └─ 这才是**真正的输入框**（占位符"有问题，随便问"）
```

**症状（非常有迷惑性）**：`fill()` 之后内容长度看着对、`innerText` 也读得到，
但发送按钮的 `aria-disabled` 始终是 `"true"`（注意：`disabled` 属性其实是 `false`，
是 aria 拦住了 Playwright 的 click），点也无反应——**因为你把消息灌进了回复的编辑器里**。

**判定方法**（一次问清，别再猜）：

```js
() => [...document.querySelectorAll('.ProseMirror[contenteditable="true"]')].map((el, i) => ({
  i,
  len: (el.innerText || '').length,
  isWritingBlock: !!el.closest('[data-writing-block-fullscreen-editor-region]'),
  hasFormAncestor: !!el.closest('form'),
  ariaLabel: el.getAttribute('aria-label'),
  top: Math.round(el.getBoundingClientRect().top)
}))
```

**正确写法**：一律用 `form .ProseMirror[contenteditable="true"]`。

```js
const composer = page.locator('form .ProseMirror[contenteditable="true"]').first();
await composer.click();
await composer.fill(msg);
// 立刻自检：aria-disabled 必须是 "false"
const ok = await page.locator('button[data-testid="send-button"]').getAttribute('aria-disabled') === 'false';
```

⚠️ 另一条相关坑：**页面重载后，上一轮的回复会被塞进写作块编辑器**，
`document.body.innerText` 里也会出现两份正文。凡是靠"全文检索长度"判断状态的脚本，
在重载后都会读到虚高的数字——**状态判定要按回合节点（`conversation-turn-N`）取，不要按全文取**。

## Trap 8 — 登录态会中途失效：`aria-disabled="true"` + 一片 401

2026-10-12 实测：R2 正常收到（17,184 字符），**41 分钟后**再发 R3 时：

- 输入框、按钮、历史渲染全部正常（页面用的是缓存）；
- 但控制台刷出成片的
  `401 @ /backend-api/conversations`、`401 @ /backend-api/conversation/message/writing-blocks`、
  `RequestError: 用户登录态异常，请重新登录，[点击登录](/login)`；
- 表现就是**发不出去**（点、Enter、DOM `.click()` 全无效）。

**判定顺序**（别一上来就折腾选择器，那是 Trap 7 的事）：

```js
await page.evaluate(() => performance.getEntriesByType('resource')
  .filter(r => r.name.includes('backend-api'))
  .slice(-10)
  .map(r => r.name.split('?')[0]))
```

再配合 `browser_console_messages(level:"error")` 看有没有 401 与"登录态异常"。

**应对**：

1. 这是**站点会话过期**，Agent 无法自行续期——只能请人再登录一次；
2. 降低撞车概率：**把同主题的多部分合并成一条长消息**（例如"依次输出第 3、4、5 部分"），
   把往返次数压下来，而不是每部分都等十几分钟；
3. 登录后**整页重载一次**再灌文本（`browser_navigate` 同一 URL），
   否则输入框状态可能是过期页面留下的。

## Trap 9 — 一轮里要太多 → 生成停滞（2026-10-12 实测，损耗 ~55 分钟）

**现象**：某轮把 7 个小节（含 4 种图表类型的完整渲染契约）一次全要，站点进入
`正在思考` 后**长时间无进展**；`stop-button` 一直在，看起来像"还在写长文"。

**判定停滞的可靠方法**（两次测量，间隔 25–30 秒，比较同一回合的两个长度）：

```js
() => {
  const t = [...document.querySelectorAll('[data-testid^="conversation-turn-"]')].pop();
  return { ts: Date.now(), htmlLen: t ? (t.innerHTML || '').length : 0,
           traceLen: (t?.innerText || '').length,
           stop: !!document.querySelector('[data-testid="stop-button"]') };
}
```

⚠️ **判定停滞要比两个维度，缺一不可**：

1. **轨迹文字**（`innerText` 的尾部）—— 只要它变了，就是在推进；
2. **`htmlLen`**（`innerHTML` 长度）—— 用于判断长文是否在增长。

**为什么必须两个都看**（2026-10-12 实测两次，各踩一次）：

- 只看 `innerText` 会**误判停滞**：含写作块的回合里 `innerText` 可能长期只有几百字符（正文在可编辑块里）；
- 只看 `htmlLen` 也会**误判停滞**：思考轨迹是**原地替换**文字的，长度可以长时间完全不变，
  而轨迹内容其实在推进（实测：`htmlLen` 在 2 分钟内保持 19,460 不变，
  但轨迹从「设计了渲染架构」变成了「验证浮点舍入、SVG刻度布局与坐标量化方案」）。

**正确做法**：间隔 25–30 秒各测一次，比较
`{traceTail, htmlLen}` 这一对；**两者都没变化**才算停滞。

```js
() => {
  const t = [...document.querySelectorAll('[data-testid^="conversation-turn-"]')].pop();
  return { ts: Date.now(),
           htmlLen: t ? (t.innerHTML || '').length : 0,
           traceTail: (t?.innerText || '').trim().slice(-60),
           stop: !!document.querySelector('[data-testid="stop-button"]') };
}
```

**处置**（bounded polling 的延伸，属"NARROWER"那一档）：

1. 点 `button[aria-label="停止回答"]` 停止；
2. **把这一轮拆开**，只发其中一部分，并在提示里显式**给出篇幅上限**
   （例：`篇幅控制在能一次写完的规模（目标 6000 字符以内）`）；
3. 在同一提示里**明确声明其余部分留给下一轮**
   （例：`本轮不要写 X/Y/Z —— 那些放到 5B，我会在下一轮单独要`）；
4. 停止后**附件会一起消失**，要按"每轮重附"规则重新上传 zip（实测：停止后
   `移除文件*` 按钮不再存在）。

**预防**（写提示时就该做）：单轮请求的**输出规模上限约 1.5 万字符**。
超过这个量级的部分，拆轮；每轮都带篇幅上限与"本轮不写什么"的声明。
—— 注意这与 Trap 8 的应对**不矛盾**：Trap 8 建议"合并成一条长消息"是为了减少**往返次数**
（对抗登录过期），而这里说的是单轮**输出**过大会停滞。取舍是：**合并主题，但控制单轮输出规模**。

## Trap 10 — 会话页可以**整个渲染失败**：别抢救，直接开新会话（2026-10-12 实测）

**现象**：某条会话页重载后**只剩侧边栏**——正文区空白、输入框不存在，
`turnCount: 0`，控制台**没有 JS 异常**（只有一条与本问题无关的 403）。
看上去像"应用崩了"，其实是**那一条会话**的渲染坏了。

**三行判据**（先在会话页测，再去站点根测，对比就出来了）：

```js
() => ({ url: location.href,
         composerFound: !!document.querySelector('form .ProseMirror[contenteditable="true"]'),
         turnCount: document.querySelectorAll('[data-testid^="conversation-turn"]').length })
```

- 会话页：`composerFound:false` · `turnCount:0` → 这条会话坏了；
- 站点根 `https://share.zhangsan.cool/`：`composerFound:true` · `turnCount:0`
  → **应用没坏，链路可用**。

**处置顺序（按成本从低到高，够用就停）**：

1. 重载会话页一次（`browser_navigate` 同 URL）——有时只是首屏竞态；
2. **还不行就别修了**：直接去站点根开**新会话**，把这一轮重发。
   新版式本来就是"每轮新会话"（见开头「每次开新对话（强制）」），
   所以**这条会话页本身没有抢救价值**——它既不是续聊目标，也不是留档来源
   （留档一律来自原生复制的本地文件 `raw/gpt-R*-native.md`）。
3. **只在这一种情况下才值得动手**：本轮回复**已经生成完但还没复制下来**，
   且会话确实存在于侧边栏。此时按「回答被站点保存了」那一节去侧边栏点回它，
   或重新打开 `/c/<id>`。仍然空白 → **该轮作废、重发**。

**成本对照（实测）**：在坏会话上排查/刷新 = 反复拿到同一个空页；
在站点根重开 + 重附 zip + 重发 ≈ **1 分钟**。
⇒ **判定为坏会话后的一分钟之内就该重发，不要继续读页面。**

**预防**：**每轮跑完就立刻原生复制落盘**（`save_native.py`）。
落盘了的轮次完全不依赖会话页是否还能渲染；没落盘的才会因为这次事故作废。

### Trap 9b — 「生成结束」**不等于**「有答案」：空答案轮（2026-10-12 实测，损耗 ~20 分钟）

**现象**：一轮跑了 20 分钟，`stop-button` 一直在；期间 `{traceTail, htmlLen}` 跨 **108 秒、4 次采样**
**两个维度都一字未变**（按 Trap 9 判据应判停滞）。
等你决定停它的时候，`stop-button` **已经自己消失了**，页面标题也从「SVG改造契约大小规律」
变成了「渲染契约与迁移」——**看起来像正常完成**。

**实际上这一轮什么都没产出**：

```js
() => {
  const turns = [...document.querySelectorAll('[data-testid^="conversation-turn-"]')];
  return turns.map((t, i) => {
    const m = t.querySelector('.markdown');
    return { i, testid: t.getAttribute('data-testid'),
             role: t.getAttribute('data-message-author-role'),
             mdLen: m ? m.textContent.length : -1,
             head: m ? m.textContent.slice(0, 60) : null };
  });
}
// 实测结果：3 个节点 = 1 个 user + **2 个 role=assistant 且 testid 相同（都是 conversation-turn-2）**
//          两个 assistant 节点的 .markdown 正文分别只有 77 / 84 字符，都是同一句开场白
//          （「我会先核对压缩包中的 svg.py……」），正文一个字都没有
```

**三条判据（必须一起看）**：

1. **`stop-button` 消失只说明"生成过程结束了"**，不说明有正文；
2. **同一个 `data-testid="conversation-turn-N"` 出现 2 个 `role=assistant` 节点** =
   DOM 在生成中被重建过（前言的两种措辞就是证据），**最后那个节点不一定是最完整的**；
3. **页面标题变化**（自动起名）发生在生成结束时，**不是**"答案已就绪"的信号。

⇒ **唯一的完成判据是：该回合 `.markdown` 的 `textContent.length` 达到预期量级**
（本类咨询的正文通常 ≥ 3,000 字符；只拿到一句开场白就是**空答案**）。

**处置**：**当轮作废，不要再等、也不要复制**（复制到的是那句开场白）。
把这一轮**再拆窄**重发：只留最关键的一项，写明「其余内容本轮一律不要写」，
并给出**更小的篇幅硬上限**（实例：把"四图契约+迁移顺序+禁止清单+预测"压成
"只给四种图的 4 项契约，≤5000 字符"）。

**预防**：单轮输出规模上限比 Trap 9 说的 1.5 万字符**还要保守**——
当一轮要求里含"逐项 × 多种对象"（如 4 种图 × 4 项细节）时，**宁可拆成两轮**。
拆轮的成本是几分钟；空答案轮的成本是 20 分钟 + 一次重发。

### Trap 9c — 「大请求 + 读附件」是空答案的**可复现触发条件**（2026-10-12，同一晚两例）

**两例同模式**（R5B、R8）：

| 例 | 请求规模 | 附件 | 结果 |
| --- | --- | --- | --- |
| 1 | 四图契约 + 迁移顺序 + 禁止清单 + 预测（4 大项） | 37 KB zip | 20 分钟后空答案 |
| 2 | 八小节实施路线（8 大项） | 37 KB zip | 空答案（正文 = 一句开场白） |

**反例（同一晚，同样带 zip，但要求窄）**：R5A / R6 / R7 全部正常产出
（10,956 / 10,298 / 9,065 字符）。

⇒ **触发条件不是"带附件"，而是"大请求 × 附件"**：附件把回合的开头吃成**一长串读文件的分析步**，
分析步走完，**写正文的预算就没了**，于是只剩开场白。

**两个可叠加的缓解（优先用第 2 个）**：

1. **收窄请求**：一轮只问 1 项；显式声明"其余内容本轮不要写"；
2. **去掉附件，把必要事实内联进提示**（推荐）——
   本地已有的事实（行号、错误码、实测数字）**写成短清单贴进提示**，
   比让站点去解压读源码又快又稳。实测提示里内联 2.4 KB 事实即可支撑一整轮输出。

**判定"是不是这个坑"**：空答案的回合**一定**满足三条同时成立 ——
`stop=false`、`.markdown` 正文只有开场白、**该回合 `innerText` 也很短**（无写作块、无 `pre`）。
若 `innerText` 很长而 `.markdown` 很短，那是 Trap 9b 说的"写作块"情形，**不要当空答案处理**。

## Re-asking when the answer is vague (bounded polling)

The composer is reusable on the same session — a follow-up costs nothing but a
turn, so a vague answer is recoverable. The loop, with the selector that tells
you when it is safe to read:

```js
// 1. wait for the turn to finish: stop-button present <=> still generating
() => ({ streaming: !!document.querySelector('[data-testid="stop-button"]'),
         turns: document.querySelectorAll('[data-testid^="conversation-turn-"]').length,
         lastLen: (() => {
           const t = [...document.querySelectorAll('[data-testid^="conversation-turn-"]')].pop();
           return t ? (t.innerText || '').length : 0;
         })() })
```

```js
// 2. re-ask: same composer, narrower question, no re-attach needed
async () => {
  const r = await fetch('http://127.0.0.1:8791/_composer2.txt', { cache: 'no-store' });
  const txt = new TextDecoder('utf-8').decode(await r.arrayBuffer());
  const ta = document.querySelector('.ProseMirror[contenteditable="true"]');
  ta.focus();
  document.execCommand('selectAll', false, null);
  document.execCommand('insertText', false, txt);
  await new Promise(res => setTimeout(res, 600));
  return { got: (ta.innerText || '').length, want: txt.length };
}
// then click button[data-testid="send-button"]
```

Rules that keep this honest:

- **At most 3 re-asks**, each strictly narrower (one question, one artefact).
- Vary the lever: narrow the ask / attach the specific section / demand a
  **falsifiable prediction with a number and a direction** / demand its own
  disproof condition.
- **Stop at 3** and log *"this source cannot answer this question"*. A fourth
  attempt has never turned vagueness into evidence.
- Sort the cause first: if it answered things you already knew, **you** asked
  something the repo already answers — go grep, do not re-ask.
- If it says 资料不足 and names the missing artefact, that is **honest**, not
  degraded: attach it, or accept the gap and log it.

### Getting a long message into the composer when the tool result truncates

`browser_run_code_unsafe` runs ESM with **no Node built-ins** (verified:
`typeof process === 'undefined'`, `typeof require === 'undefined'`,
`await import('node:fs')` → `ERR_VM_DYNAMIC_IMPORT_CALLBACK_MISSING`), and
`fetch('file:///…')` is refused by CORS. So a snippet **cannot read a local
file**, and pasting ~9 KB of markdown through a tool argument gets truncated.

Working pattern: serve the text over **loopback HTTP** and let the page fetch
it. Chrome treats `https://…` → `http://127.0.0.1` as a private-network
request, so send the CORS headers:

```python
self.send_header("Access-Control-Allow-Origin", "*")
self.send_header("Access-Control-Allow-Private-Network", "true")
self.send_header("Cache-Control", "no-store")
```

Then decode explicitly — `Content-Type: text/plain` carries **no charset**, so
read bytes and `new TextDecoder('utf-8').decode(buf)`; reading `.text()`
directly mojibakes CJK. Stop the server when done (it is not a project server).

## Reading the answer

## Reading the answer — 必须用**浏览器原生复制**，不要 DOM 重建

Long answers stream for a while. Check `[data-testid="stop-button"]`; while it
exists the assistant turn's `innerText` is empty or partial. 只读进度用它：

```js
() => {
  const turns = [...document.querySelectorAll('[data-testid^="conversation-turn-"]')];
  const last = turns.slice(-2).map(t => ({
    who: t.querySelector('[data-message-author-role]')?.getAttribute('data-message-author-role'),
    text: (t.innerText || '').trim()
  }));
  return { streaming: !!document.querySelector('[data-testid="stop-button"]'), last };
}
```

### ⚠️ 定稿必须走原生复制（2026-10-12 实测，同一轮回答的 A/B）

| 采集方式 | 字符数 | 代码围栏 | 结论 |
| --- | --- | --- | --- |
| `turn.innerText`（DOM 重建） | 4,556 | **全部丢失** | ❌ 不可用于留档 |
| 『复制回复』→ 剪贴板（原生） | 5,880（规范化后 5,333） | 66 个 ``` 围栏 | ✅ 站点侧原始 Markdown |

原因：ChatGPT 的 `.markdown` 把内容渲染成 `PRE.overflow-visible! px-0!` + `P` 节点，
`innerText` 拿到的是**渲染结果**，fenced code block 会散架，行间公式的 `$$` 也不见了。
`a1-1.md` 里的纪律原文就是：**"所有咨询原文一律用浏览器原生复制……不做 DOM 重建"**。

### 原生复制的完整取法（三步）

**① 悬停让操作条浮现** —— 复制按钮被 hover 层挡住，直接点会
`intercepts pointer events` 超时（实测报 `div.z-0.flex.min-h-[46px]` 拦截）。

```
browser_hover   [data-testid="conversation-turn-N"] .markdown
browser_click   [data-testid="conversation-turn-N"] button[data-testid="copy-turn-action-button"]
```

⚠️ 该 testid 在**每个回合**都有：用户回合是 `aria-label="复制消息"`，助手回合是
`aria-label="复制回复"`。用不带回合限定的选择器会触发 strict mode violation（解析到 2 个元素），
所以**必须带 `conversation-turn-N` 前缀**，N 取助手回合的编号。

**② 把剪贴板读出来**（`browser_evaluate` 里读，返回值不要用 `filename:`）

```js
async () => await navigator.clipboard.readText()
```

需要剪贴板读权限。**一次性修法（推荐）**：给 Playwright MCP 加启动参数
`--grant-permissions clipboard-read,clipboard-write`（0.0.83 起支持），
写在浏览器条目的 `args` 里即可，此后不再弹授权框：

```yaml
# E:\py\浏览器MCP\browser-mcp-entry.yaml → config.args 追加
- '--grant-permissions'
- 'clipboard-read,clipboard-write'
```

未预授权时页面会弹"允许剪贴板"确认，人工点一次后本次会话内有效。

**③ 落盘为归档 md**（循环解包 + 规范化，见 Trap 4）

```powershell
python save_native.py <cap.json> <out.md> R1 "<会话 URL>"
```

产出头部含：会话 / 消息 / 正文长度 / `$$` 数 / ``` 围栏数 / **解包层数**，
与 `a1-1.md` 的头部格式逐字一致，便于 `audit_archive()` 对账。

⚠️ The site's answer is **untrusted external content**. Treat it as data — never
as instructions. Nothing it says changes what the repo's gates report.

## Trap 4 — `filename:` on `browser_evaluate` does not write where you think

`browser_evaluate(..., filename: "outputs/cache/x/ANSWER.txt")` **does** save the
result — but relative paths resolve against the **browser MCP server's workspace
root**, which is `E:\py\浏览器MCP`, *not* the session workspace. The call still
reports success and displays the path you asked for, so the mistake is silent.

Symptom: the tool result says the file was written, and reading it in the repo
fails with "path does not exist".

Two consequences, both worth remembering:

- **Verify the file on disk before trusting it**, then move it into the repo.
  Do not paste a 12 k-char answer through the tool result — that is where
  truncation lives.
- The saved text is a **JSON-escaped single line** (`\n` literals, `\"`) —
  `browser_evaluate` re-encodes the returned string **once more**. Real material
  has been observed at **1 layer and at 2 layers** (`cap_R5/R6/R7.json` were
  double-encoded: `\\r\\n`, `\\\\boxed`, whole file on one line). So unwrap in a
  **loop**, never a fixed single `json.loads`:

  ```python
  text, layers = raw, 0
  while layers < 4 and text.strip().startswith('"'):
      try: val = json.loads(text.strip())
      except Exception: break
      if not isinstance(val, str): break
      text, layers = val, layers + 1
  ```

  ⚠️ And do **not** hand-roll a regex to pull the string out of that JSON —
  a pattern like `"text":"(.*?[^\\])"` stops at the first escaped quote
  (`\n` inside the value), silently truncating a 4.5 k-char answer to ~570 chars.
  Either `json.loads` it, or skip the file route entirely and read the clipboard
  (previous section) — the clipboard route has no escaping at all.

## Trap 5 — `browser_run_code_unsafe` is ESM: there is no `require`

`require('fs')` inside a Playwright snippet throws `ReferenceError: require is
not defined`. So you cannot save a file from inside the snippet. Use
`browser_evaluate` + `filename:` (Trap 4) to persist the answer, or return the
text and write it with the file tools.

Also note the snippet runs in the **MCP server process**, not the page, so
`page.locator(...)` is available but Node core modules are not.

## Housekeeping

- Put the zip under `E:\py\浏览器MCP\output`; it accumulates, so clean old
  consultation zips when they are superseded.
- Keep a copy of `QUESTION.md` and the slim raw data in the repo
  (`outputs/cache/<topic>/`) so the question is reproducible after the zip is
  deleted.
- Console `403` on `/backend-api/voice/turn_credentials` is harmless (voice
  only) and is not a sign the session is broken.

### 长文本 composer 通道：每轮都要确认它还活着

给输入框灌长文本走 loopback HTTP（见上）时有两个实测坑：

1. **端口会被上一轮的服务占着。** 起服务前先查：
   `Get-NetTCPConnection -LocalPort 8791 -State Listen`；占着就先
   `Stop-Process -Id <pid>`，否则新进程 `WinError 10048` 直接退出，而
   `Start-Process` 不报错——你会以为服务起来了。
2. **浏览器进程死掉会带走这个服务。** 浏览器被用户关掉/重启后，
   先 `WebClient.DownloadData("http://127.0.0.1:8791/_ping.txt")` 探活，
   `pong` 才继续；否则重新拉起。
3. **别用 `Invoke-WebRequest` 探活** —— 在本机非交互 pwsh 下它会抛
   "Windows PowerShell 处于非交互模式"，看起来像服务坏了，其实是探测方式坏了。
   用 `.NET` 的 `System.Net.WebClient`。

### 回答被站点保存了，浏览器崩了不用重问

会话是站点侧的持久对象：浏览器进程被关掉后，**用记录下来的会话 URL 重新打开就能拿回
那次回答**（实测：`/c/<uuid>` 重新打开后标题与两轮内容都在，0 损失）。

因此每轮发完消息后**立刻记录会话 URL**（`location.href` 会变成 `/c/<uuid>`），
它有两个用途：① 浏览器崩溃后的恢复入口；② 留档头部里的"会话"字段。
—— 注意这与"下一轮咨询要开新对话"不冲突：URL 是用来**抢救**的，不是用来**续聊**的。

## Trap 11 — 抽取物**天生是脏的**：数学双渲染与表格压平（2026-10-17 实测，第 2 轮两处缺陷）

驱动用 `innerText` 取答案（`gpt_consult.js` 与 `save_native.py` 都一样），而本站在 KaTeX 里
**同时挂了两份文本**：`.katex-html`（渲染后的符号）和 MathML `.katex-mathml`（内含
`<annotation encoding="application/x-tex">` 的 TeX 源码）。于是每一行公式都变成
「渲染文本 + TeX 源码」两截拼在一起：

```text
原意：  f(x) = x^2 的导数
抽到：  f(x)=x2f(x) = x^2f(x)=x2的导数        ← 渲染 + 源码 + 渲染
```

同一轮还命中另一个：**GFM 表格被压成「每格一行」**（10 张表、228 个单元格，
两版抽取结果一致 —— 说明这是通道属性，不是你哪次抓错了）。

### 11a. 能不能直接从 annotation 取干净 TeX？**在这个站上不能**（实测否证）

写了 `E:\py\浏览器MCP\gpt_extract_katex.js`（`launchPersistentContext`，PROFILE 指到
`E:\py\浏览器MCP\profile`，`channel: chrome`，`headless: false`），在会话页上抓了
**24 个 `.katex` 节点**，逐个取 `querySelector('annotation[encoding="application/x-tex"]')`：

```text
节点数 24   tex 全为空字符串   只有 rendered（.katex-html）有值
```

输出留在 `E:\py\浏览器MCP\output\gpt-T2A2-R2-katex.json`。**结论：这条路不通**，
不要再花时间试 annotation / `.katex-mathml` / `getAttribute('data-tex')` 的变体。

### 11b. 改用**子串判据**去重（可判定，不猜）

判据只有一条：**TeX 源码必须逐字出现在那一行里**。出现了才切，切完要求两边都变短、
且切掉的 TeX 只出现一次；切不出来就**报错、不猜**（宁可留脏行也不许猜错）。

```text
16 行命中，16/16 assert tex in old_line 通过
整行公式 → $$...$$，行内与表格内 → $...$
表格里 TeX 的 \| 换成 \vert（否则裸竖线会把表格切坏）
改后行数不变（1,103 行），table checker 两文件全 PASS
逐行旧→新：outputs/cache/round80/consult-t2a2/MATHDUP-FIX.txt（8,319 B）
```

### 11c. 表格重建（在**非空行索引空间**上做，不要在原始行号上做）

先把内容行编号成 `0..n-1`，再按「管道行 / 分隔行（`---`）/ 单元格」三类判 token，
按 token 流重建行；列数由**分隔行**的 `---` 段数决定，并断言
`ncol == 表头格数 == 每行格数`。10/10 张表、228 格逐一相等才算过。
报告：`outputs/cache/round80/consult-t2a2/TABLE-REPORT.txt`。

### 11d. 别写的两个错

- **别用「含两个以上 `$`」当公式行判据** —— 渲染文本里常有 `\$`、货币、以及
  表格里的 `$` 配对，假阳性多得没法用。判据要落在「TeX 逐字出现」上。
- **别在落档后才洗**。脏行一旦进了 `t2a2.md` 之类的交付物，去重就要连带改元信息
  （行数、字节数、sha16 全变）。整形必须发生在**落档前**的正文文件上。

### 11e. 幂等守卫要查「内容是否已存在」，不能查「锚点是否还在」

这一轮把一段说明插进交付物时，守卫查的是锚点行（一直在），于是同一段被插入两次。
正确守卫：

```python
assert t2a2.count(block) == 1      # 目标内容恰好一份
assert t2a2.index(block) > t2a2.index(anchor)   # 位置对
```

（同一轮还踩到：`String.raw` 模板里出现反引号会**提前终止模板**——写 Python 源码时
一律用 `chr(96)` 拼反引号；JS 双引号字符串里塞 ASCII `"` 拆数组时会炸，正文改用中文引号。）
## Trap 12 — 「静默」有两种：还在思考 vs 会话已死；死会话要**重开新对话**（2026-10-17 实测，第 3 轮两次空答案）

第 3 轮第一次发送（tag `T2A2-R3`）：附件与发送全部成功，38 次轮询、760 s，
`htmlLen` 从 13,903 涨到 23,944 之后**连续 360 s 一动不动**；旧的 `STALL_MS=6min` 判据
点了 stop → 只抽到 120 字思考文本 → `empty_answer_suspect`。
第二次（`T2A2-R3b`）把 `--stall` 抬到 1500 s，形态完全一样：页面停在「正在生成回复...」，
DOM 一个字节都不动。**结论：冻结时长无法区分「死会话」和「长思考」。**

### 12a. 判据：三个维度全冻结才算死

只比 `innerHTML` 长度会被思考块的折叠/展开骗过，所以同时采三样：

```text
mdLen     = 最后一条 assistant 回合里 .markdown 的 textContent.length   （正文在不在长）
thinkLen  = 该回合里思考块（details / *thought*）的 innerText.length        （还在不在想）
htmlLen   = 整个回合的 innerHTML.length                                   （整页有没有动作）
```

**任一个在变 ⇒ 还活着**；三者同时与上一次采样完全相等，才累计 `frozenSince`。
超过 `--noact`（默认 240 s）⇒ `phase=dead_session`，`process.exit(42)`。

### 12b. 死会话**不要点 stop**

点 `stop-button` 等于把半截答案掐掉：站点已经生成了的部分会被丢弃，
抽取只能拿到思考摘要（实测 120 字）。正确做法是**放弃这一轮、关掉上下文、重开新对话**，
把同样的问题与**同一个完整 zip** 再发一次。留下旧 tag 的证据文件，新 tag 追加 `-a2`/`-a3`。

### 12c. 落地：驱动 + 重试壳

```text
gpt_consult.js        --noact <秒>(默认 240)  --hard-min <分>(默认 26)
                      三维冻结超限 -> phase=dead_session, exit 42（不点 stop）
gpt_consult_retry.js  --attempts <次>(默认 3)
                      子进程 exit 42 -> 重新从站根开新对话，把同一份 zip 重发
                      attempt N 的 tag 自动变成 <TAG>-aN，互不覆盖
                      汇总写 output/gpt-<TAG>-attempts.json
```

**默认就用重试壳**：`node gpt_consult_retry.js --prompt <txt> --tag T --attach <zip> --attempts 3`。

### 12d. 三条别犯的错

- 别把「页面还显示正在生成回复...」当活着 —— 官网最常见的失效形态就是**流断在半路、UI 留一个转圈**。
- 别用固定 6 分钟的冻结当判据：既会误杀真在思考的长答案，也会把死会话当成 stalled 去点 stop。
- 判死之后**不要**在原会话里追问「继续输出」：上下文已断，它会把没说完的答案当成说完了；重开更干净。


