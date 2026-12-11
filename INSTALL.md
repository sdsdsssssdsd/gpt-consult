# gpt-consult —— DSH 技能包安装说明

生成时间：2026/10/17 21:23:44
来源机器：<host>\<you>（DSH Desktop 0.2.1-rc.1）
包版本：v1.0

## 1. 这是什么

gpt-consult 是一个 **DSH skill（技能）**，不是 npm 插件、也不走插件市场：
一个 `SKILL.md` + 3 份 `references/`。装上之后，任何项目里都能用。

它的工作流是固定顺序，不是聊天：

```
卡住 -> 先证明本地查不出来 -> 冻结证据包 -> 问一页编号问题
     -> 重算它返回的每个数字 -> 把实测结果写回日志
```

触发语：问 GPT / 咨询 / 卡住了 / escalate / get a second opinion。
**注意：一次咨询的答案只是可证伪的假设，不能当结论、闸门或验收标准。**

## 2. 安装（Windows / macOS / Linux 通用）

解压后只需要一件事：把整个 `gpt-consult/` 文件夹放进 DSH 技能根。

| 系统 | DSH 技能根 |
| --- | --- |
| Windows | `C:\Users\<用户名>\.dsh\skills\` |
| macOS / Linux | `~/.dsh/skills/` |

装完的结构必须正好是：`<技能根>/gpt-consult/SKILL.md`
（别多套一层 `gpt-consult/gpt-consult/`）

```powershell
# Windows：解压到技能根，直接得到 skills\gpt-consult\
Expand-Archive .\gpt-consult-skill-v1.0.zip -DestinationPath "$env:USERPROFILE\.dsh\skills" -Force
Test-Path "$env:USERPROFILE\.dsh\skills\gpt-consult\SKILL.md"   # 必须 True
```

```bash
# macOS / Linux
unzip gpt-consult-skill-v1.0.zip -d ~/.dsh/skills/
test -f ~/.dsh/skills/gpt-consult/SKILL.md && echo OK
```

然后**重启 DSH，或至少新开一个会话** —— 技能目录只在会话启动时扫描，旧会话看不到新技能。

验证：让 agent 调用 `skill` 工具、name=`gpt-consult`，返回里有 `provider` / `resourceBase`
和技能正文即成功；也可以说「用 find-skills 查一下 gpt-consult」。

## 3. 换机后必须改的机器相关项

技能正文里有几处**本机绝对路径**，换电脑不改会直接失败。逐条对：

| 项 | 本机当前值 | 换机后要做什么 |
| --- | --- | --- |
| 上传根（硬约束） | `E:\py\浏览器MCP` 或 `E:\py\浏览器MCP\output` | 换成新机器上网页上传控件允许的目录。文件不在上传根里就**传不上去**。改点：`SKILL.md` 第 44、157 行；`references/browser-chain.md` 第 11–12 行 |
| 浏览器自动化 | `E:\py\浏览器MCP\browser-mcp-entry.yaml`（Playwright MCP，`channel: chrome`、`headless: false`，持久化 profile 在 `E:\py\浏览器MCP\profile`） | 新机器要有能导航网页的浏览器工具（MCP `browser_navigate` 或等价 Playwright），并**已登录** `https://share.zhangsan.cool/`（该站要账号会话） |
| 站点入口 | `https://share.zhangsan.cool/` | 站根 = 新对话。**绝不使用旧 `/c/<uuid>` 会话链接**（会丢上下文）。换站点改 `SKILL.md` 第 137 行 |
| Q&A 日志 | 项目内 `outputs/QA/` + `DELTA.md` | 不用改，按项目自动生成 |

## 4. 三条硬规则（用户 2026-10-16 定的，别省）

1. **每轮咨询都新开对话**（用站根，不复用旧会话）。
2. **每轮都附完整压缩包**：zip 放进上传根 → 用页面附件控件上传 →
   在 DOM 里确认附件 chip 已经出现（附件在场时发送键会先禁用，需要轮询等待）。
3. **答案里的每个数字都要自己重算一遍**，结果写进 `DELTA.md`（增量 + 被自己推翻的旧结论）。

## 5. 包内容

```
gpt-consult-skill-v1.0.zip
└─ gpt-consult/                      ← 整目录放进 ~/.dsh/skills/ 即可
   ├─ SKILL.md                      主技能（工作流 + 硬规则）
   ├─ references/
   │  ├─ browser-chain.md           浏览器链路：导航、上传、DOM 校验、失败模式
   │  ├─ log-format.md              outputs/QA/ 与 DELTA.md 的日志格式
   │  └─ question-template.md       一页编号问题的模板
   ├─ INSTALL.md                    本文件（留在目录里不影响加载）
   └─ MANIFEST.txt                  sha256 + 文件清单
```

不包含：历次咨询的 Q&A 日志（属于各项目自己的数据，在项目的 `outputs/QA/` 里）、
浏览器 profile（含登录态，不能外传）。
