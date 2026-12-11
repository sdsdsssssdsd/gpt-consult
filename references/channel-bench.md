# 浏览器通道效率实测（2026-11-20）

同一时刻、同一目标站（`https://share.zhangsan.cool/`，ChatGPT 镜像，已登录），两条通道各测一次。

## 实测数字

| 通道 | 操作 | 耗时 | 返回体量 |
| --- | --- | --- | --- |
| Playwright MCP | `browser_evaluate` 取最后一条助手消息 innerText | **516 ms** | **28,205 字符全文** |
| Playwright MCP | `browser_evaluate` 取页面标题 | 516 ms | 短 | 
| wincu browserTab | `snapshot`（结构树 + 可见区域） | 986 ms | 1,150 字符（仅可见元素） |
| wincu browserTab | `set_value` 导航到目标站 | 13,044 ms | 结构树 |
| wincu browserTab | `set_value` 新开 tab（含 Chromium 冷启动） | 6,536 ms | — |
| wincu | `list_windows`（枚举窗口 + browserLane） | 43–183 ms | 29 个窗口元数据 |

## 结论：按用途分工，不是二选一

- **读大段文本 → Playwright MCP**。单次 516 ms 能拿 28K 字符，wincu 的 snapshot 986 ms 只给 1.1K 且只覆盖可见区域。抓 GPT 长回复、抓整页 innerText、批量 evaluate 一律走 Playwright。
- **看/点/多 tab 管理 → wincu browserTab**。它返回带 `t<hash>:<n>` 元素 id 的结构树，可直接 click / set_value / focus，不依赖页面的 DOM 选择器；且返回体带 `pageContentTrust: untrusted` 边界标记，把页面内容明确标成数据而非指令。
- **agent 浏览器有独立登录态**：wincu 新开的 `Google Chrome (agent)` 访问 `share.zhangsan.cool` 直接进 `/home`（已登录），可作 Playwright 通道的备用。

## 已知坑

- wincu snapshot 会被**模态弹窗遮挡**（该站有「系统公告🪧」dialog，带 focused 标记），读之前先 close 或 `element_info` 确认。
- wincu 的 `browserLane.browsers` 初始为 `[]`，必须先 `set_value elementId "new-tab"` 才拉起 agent 浏览器；拉起后 `browsers[0].id = "bpipe"`。
- Playwright MCP 的 evaluate 返回值被包成 `### Result\n"<json string>"\n### Ran Playwright code`，取全文要 `indexOf("### Result")` 切片后 `JSON.parse`，直接用正则匹配大段带转义的文本容易失手。

## 选型口径

默认 Playwright MCP；出现下列情况才切 wincu —— 需要点非常规控件（无稳定选择器）、需要多 tab 并行、需要看渲染画面、或 Playwright 的页面句柄失效。
