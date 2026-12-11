# 图件归档（详细契约）

> 使用契约：图件属于 G2 取文的一部分；先过三闸，再取 SVG/PNG，正文只引用 PNG。

> 站点把图渲染成 data-URI SVG。这里放 SVG/PNG 同次取回、源码保留、回填与验收细节。

## 图件归档：站点把图渲染成 data-URI SVG，抓原件而不是本地重绘（2026-12-05 实测）

回复里的流程图/判定树，在页面上不是 mermaid 运行时 DOM，也不是位图，而是：

    <img src="data:image/svg+xml;charset=utf-8,..." width="743" height="1267">

即前端已把图渲染成**带固定 viewBox 与绝对坐标的矢量 SVG**，再以 data URI 当图片显示。

### 为什么本地会“七歪八扭”

1. **视口截图**：图高 1,267–1,435 px，超过可视区，整页截图只能截到一段，看着像错位或截断。
2. **拿 mermaid 源码本地重绘**：mermaid 版本、主题、字体（站点 SVG 用 -apple-system / Segoe UI / Segoe UI Emoji）、dagre 间距、容器宽度任一不同都会重排；中文标签量宽差异会放大节点尺寸差，连线随之交叉。这是再创作，不是还原。
3. **字体缺失**：SVG 转 PNG 时若无 CJK 字体，文字回退会溢出或空白。

### 正确做法（三件套，缺一不算取全）

1. **正文源**：走 /backend-api/conversation 取 markdown（公式与表格不乱）。
2. **图原件**：取每个 img[src^="data:image/svg+xml"] 的 data URI，base64 或 decodeURIComponent 解码后原样写 .svg。这是字节级等于页面所见的唯一权威。
3. **预览/证据**：需要 PNG 时用浏览器按 viewBox×2 渲染后做**元素级**截图；截图只作备份，不能当图的唯一来源。

### 可直接抄的导出代码（Playwright，Node 侧触发下载，绕开无 fs 限制）

    const list = await page.evaluate(() => [...document.querySelectorAll('img')]
      .filter(i => i.src.startsWith('data:image/svg+xml'))
      .map((i, idx) => ({ idx })));
    for (const o of list) {
      const [dl] = await Promise.all([
        page.waitForEvent('download'),
        page.evaluate((idx) => {
          const img = [...document.querySelectorAll('img')].filter(i => i.src.startsWith('data:image/svg+xml'))[idx];
          const c = img.src.indexOf(','), m = img.src.slice(0, c), b = img.src.slice(c + 1);
          const svg = /base64/i.test(m) ? atob(b) : decodeURIComponent(b);
          const a = document.createElement('a');
          a.href = URL.createObjectURL(new Blob([svg], { type: 'image/svg+xml' }));
          a.download = 'diagram_' + idx + '.svg';
          document.body.appendChild(a); a.click(); a.remove();
        }, o.idx)
      ]);
      await dl.saveAs(dir + '/diagram_' + String(o.idx).padStart(2, '0') + '.svg');
    }

转 PNG：file:// 打开 SVG，documentElement 设 width=vbW×2、height=vbH×2（**SVG 文档没有 body，别去改 body.style**），再对 svg 元素 screenshot。

### 验收判据

- 每张图 .svg 字节数 > 1,500，且含 viewBox；
- .svg 数与页面 img[data:image/svg+xml] 数一致；
- 每张 .svg 都有同名 .png，且 .png 宽高 = viewBox × 2（误差 0）、非全白（抽样非白像素 > 1%）、无截断与文字溢出；
- 正文里 `![...](...png)` 的条数 == 图数，且每个目标 exists、非 http、非绝对路径；
- 归档目录同时有 README 说明来源与复现步骤。

历史样例（旧 R 目录，仅作迁移参照）：`E:\qq邮箱dsh-mcp\gpt consult qq\consult\R1..R3\answer\assets`（R1 6 张、R2 3 张、R3 2 张；编号全案连续 diagram_00–10）。新批次一律落 `consult/<组>/<批次>/<部分>/<模型slug>/answer/assets/`，不再新增 `consult/R{N}`。

#### 抓回来的 SVG 可能只是「模板源码」，必须先展开再栅格化（2026-12-06 实测）

站点吐出的 `<svg>` 里常混着前端模板语法。直接丢给 sharp / cairosvg 会报 `Opening and ending tag mismatch: svg line 1 and text`，或者"渲染成功"但图是空的：

- `{#each [{x:4,w:100,t:"DSH Captain"},…] as a}` / `{#each … as a,i}`（带索引）/ 块内 `{a.x+a.w/2}`、`{n.t==="lost"?"#d97706":"#64748b"}`；
- **属性无引号**：展开成 `x=4 y="5"` —— XML 要求属性值带引号，不补引号就解析失败；
- **模板字符串**：`d={\`M${a.x1} ${a.y} H${a.x2}\`}` —— 反引号里的 `${}` 会把朴素正则切碎；表现是**箭头、连线整段消失**，图看着"出来了"其实缺内容（时序图只剩竖线就是这个症状）。

处置（脚本已随技能分发，花括号配对扫描 + each 展开 + 属性补引号 + 模板串求值）：

    node "<skill>/scripts/svg2png.cjs" <目录或文件…> --scale 2

- 产物：同名 `.png` + `.render.svg`（展开后的中间件，只用于排查，不进正文、不进引用）；
- 报 `[RESIDUAL TEMPLATE]` 说明还有 `{#each}`/`{#if}` 没展开 —— 图不完整，不算通过；
- 依赖 `sharp`（脚本优先用 DSH 内置 `node_modules`，再回落全局安装）；
- 自检三件：① 尺寸 = viewBox×2；② 抽样非白像素 > 1%（全白=没渲染出来）；③ 目视检查——**时序图必须看得见箭头**，只有竖线就是模板串没求值。

### 正文引用图：用相对路径，且**图源码必须留在原地**（2026-12-05 用户定规，硬约束）

归档正文（`<组>-<部分>_原文.md`，如 `GPT-P2_原文.md`）里每张图写成**指向 PNG** 的相对链接，**紧贴该图源码块之前**，源码原样跟在下面：

    ![图 5　文件格式判定树](assets/diagram_04.png)

    <box border radius="lg" padding={2}>
      <svg viewBox="0 0 340 650" ...>
      ...（原样保留，含占位符 {n.t} 与缩进）
    </box>

三条不许：

1. **不许用图片替换 `<box>/<svg>` 源码。** 图是渲染产物，源码是唯一可复现、可修改的原件；删掉源码等于把可编辑资产降级成截图（用户 2026-12-05 明确要求保留）。
2. **不许留绝对路径**，也不许写 `../../R1/...`；基准是正文目录，统一 `assets/diagram_0N.svg` + `assets/diagram_0N.png`，跨轮共用时复制副本到本轮 `assets/`。
3. **不许重排源码**：插入只在块前加一行引用，源码零改动。
4. **不许只交 SVG 不交 PNG**（2026-12-06 用户定规）：SVG 是原件，PNG 是阅读件；很多编辑器/预览器不渲染内联 SVG，只给 `.svg` 等于给了个打不开的链接。每张图必须成对产出，正文引用 PNG，验收数的是 PNG。

对齐与编号：

- 映射按 **viewBox + 图内文字 + 最近标题** 三重对齐，不按出现顺序盲配；一个 `<box>` 内含两个 `<svg>` 时产出两张图（如 320×53 的 format / header 字样）。
- 编号全案连续：R1 图 1–6（diagram_00–05）、R2 图 7–9（06–08）、R3 图 10–11（09–10）；新轮从上一轮末号续。

回填（插入而非替换）：

    import re
    p = r"...\consult\GPT\<批次>\<部分>\<模型slug>\answer\GPT-P2_原文.md"
    lines = open(p, encoding="utf-8").read().split("\n")
    out, gi, in_f = [], -1, False
    for i, l in enumerate(lines):
        if l.startswith("```"): in_f = not in_f
        if not in_f and re.match(r"^<box\b", l):
            svgs = 0
            for k in range(i, min(i + 40, len(lines))):
                if k > i and re.match(r"^<box\b", lines[k]): break
                if "<svg" in lines[k] and "viewBox=" in lines[k]: svgs += 1
            if svgs:
                gi += 1
                out.append("")
                out += ["![%s](assets/%s.svg)" % (c, f) for c, f in PLAN[gi]]
                out.append("")
        out.append(l)
    open(p, "w", encoding="utf-8").write("\n".join(out))

### 验收判据（图片相对引用 + 源码留存）

1. `grep -c '!\[' 正文.md` == 该轮页面 `img[src^=data:image/svg+xml]` 数；
2. `grep -c '<svg' 正文.md` **回填前后相等**（源码零删除）；
3. 每个 `![](...)` 指向的文件 `os.path.exists` 为真；
4. 编号连续、无重号；重复整段必须删（去重按整条消息身份，不按前缀长度猜）；
5. 每轮 `assets/README.md` 写明来源（data URI 解码）、viewBox、对应正文标题。

> 2026-12-05 的教训：早先把 `<svg>…</svg>` 直接替换成图片并断言 `<svg` 数为 0，源码被删；同一次回填还把重复段当正文插了两份（R1 出现两份第 1 部分、图注"重出"）。改为「从 conversation JSON 原始消息拼装 + 只在块前插图 + 核对源码数不变」后，两个问题同时消失。
