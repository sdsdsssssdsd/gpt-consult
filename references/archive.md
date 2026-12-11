# 五轴归档（详细契约）

> 使用契约：先读 `gate-contract.md` 的 H03 / H09 与 G3；本文件给字段和示例，归档是否合规以 `check_consult.py` 为准。

> 本文件是主 SKILL 的详细展开。主 SKILL 只保留 60 秒版；这里放字段、示例、校验器与坑。

## 归档体系（完整）：组 × 批次 × 部分 × 分支 × 模型（2026-12-05 定规）

多轮、多模型咨询会同时长出四条容易混淆的轴：谁写的、哪一次战役、写到哪、用哪个型号写的。只靠 `R1/R2/R3` 命名，四件事会糊成一组；只按组分目录，又会把「同组换了模型」写成同一份稿。归档一律五轴分离，每轴只回答一个问题：

| 轴 | 回答 | 落点 |
|---|---|---|
| 组 | 谁写的 | `consult/GPT/`、`consult/Gemini/`；文件名前缀 `GPT-` / `Gemini-` |
| 批次 | 哪一次完整方案、何时起意 | `consult/<组>/YYYY-MM-DD_Bnn_<短名>/`，批内 `batch.json` + `BATCH.md` |
| 部分 | 这一批写到第几部分 | `P<n>_<主题>/`，正文 H1 写「第 n 部分」 |
| 模型 | 这一份是哪个型号写的 | `<部分>/<模型slug>/answer/`；型号同时登记进 `batch.json` → `groups.<组>.models` |
| 分支 | 同一部分里的并列路线 | 不进目录，占二级标题与章号（P2 的五/六/七 = 三条密钥路线） |

```text
consult/
├─ INDEX.md                              组 × 批次 × 部分 × 分支总表
├─ scripts/check_batches.py              批次对照校验器
├─ GPT/
│  ├─ INDEX.md                           组内：批次台帐 + 部分表 + 分支定位
│  └─ 2026-12-05_B01_初版全案/
│     ├─ batch.json                      机器判据：batchId / topicKey / 分包哈希 / models
│     ├─ BATCH.md                        人读台账：起止、会话、形态、状态、对照键
│     ├─ P0-P1_总纲与现场勘查/
│     │  ├─ gpt-6.2-thinking/            模型轴：一个 slug 一份稿
│     │  │  └─ answer/
│     │  │     ├─ GPT-P01_原文.md         正文（图用 assets/ 相对路径引用）
│     │  │     ├─ index.json              单轮索引：chars/bytes/sha256/modelSlug/refs
│     │  │     └─ assets/diagram_0N.svg   图原件 + 2× PNG + README.md
│     │  ├─ raw/                          该轮随包材料快照
│     │  └─ src/                          该轮随包源码
│     ├─ P2_密钥获取/gpt-6.2-thinking/answer/GPT-P2_原文.md
│     └─ P3_解密与校验/gpt-6.2-thinking/answer/GPT-P3_原文.md
└─ Gemini/
   ├─ INDEX.md
   └─ 2026-12-05_B01_初版全案/            同批次号、同题面、独立上下文
      ├─ batch.json                       组内镜像台账（mirrorOf 指向主台账）
      ├─ gemini-3-flash-preview/answer/   API 通道七卷
      ├─ gemini-4-carbon/answer/          网页通道三份
      └─ _work/                           提示词、证据、原始响应、扩写稿
```

### 1. 批次号与生命周期

- 格式 `YYYY-MM-DD_Bnn_<短名>`：日期取该批首轮发出当天，`Bnn` 当日内递增，短名 4–8 字点题。
- **一次起意算一批**。换题面、换材料包、用户要求重开完整方案，三者任一成立就新建批次；**禁止在旧批次里追加 P8 冒充后续**，也禁止跨批次复用 P 序号（新批次从 P0 重起）。
- 同一批次号在 GPT / Gemini 两组下各存一份：题面与 zip 相同、对话上下文互不可见，逐部分可直接对照。
- 一轮中途断流续写不新建批次；断点稿留在原部分，状态标 `partial` 并写清断在第几节。

### 2. 三个键判定「同一大轮次」（不靠记忆）

`batch.json` 是机器判据，三个键必须同时相等：

```json
{
  "batchId": "2026-12-05_B01_初版全案",
  "startedAt": "2026-12-05T01:30:08+08:00",
  "topicKey": "sha256:cb79fc785d82d4ed…",
  "topicFile": "01_QUESTION.md",
  "modelsLegend": {
    "note": "同一批次可并存多模型；换模型=新增 slug 子目录，不覆盖旧稿",
    "slugRule": "vendor-version[-channel]，小写，点号保留",
    "pathRule": "<组>/<批次>/<部分>/<模型slug>/answer/"
  },
  "groups": {
    "GPT": {
      "models": {
        "gpt-6.2-thinking": {
          "label": "GPT-6.2 思考更充分", "pill": "6.2极高",
          "channel": "网页 share.zhangsan.cool",
          "conversationId": "6b12f8a3-…", "firstSeenAt": "2026-12-05T01:30:08+08:00",
          "note": "全程单一模型，未切换"
        }
      },
      "packages": {
        "P0-P1": {"path": "…/pkg-r1.zip", "sha256": "fd33927b9dd20c8f…"},
        "P2":    {"path": "…/pkg-r2.zip", "sha256": "c875594cb9e749c4…"}
      },
      "parts": {
        "P0-P1": {"gpt-6.2-thinking": {"status": "done", "chars": 53672, "sha256": "90a58fabcd9e…"}},
        "P3":    {"gpt-6.2-thinking": {"status": "done", "chars": 130165, "sha256": "186a383bb203…"}}
      },
      "status": "done"
    }
  }
}
```

- `topicKey` = 题面文件（`01_QUESTION.md`）的 sha256，题面一改键就变。
- `packages` 逐部分记咨询包 sha256：两组若发的是同一份 zip，哈希必然相等；不等即材料被改。
- Gemini 入批三动作：用同一 `batchId` 建目录 → 在 `groups.Gemini` 登记同 topicKey 与同分包哈希 → 跑校验器 exit 0。缺一条即视为另一批，禁止对照。
- 校验器最小实现（项目内 `consult/scripts/check_batches.py` 为扩展版：额外打印 `startedAt` 与模型 label/channel；逻辑同源，以技能内 scripts/check_batches.py 为准；项目内副本只作历史参考）：

```python
import json, sys, pathlib


def model_list(group):
    ms = group.get("models") or {}
    if not ms and group.get("model"):
        ms = {group.get("modelSlug", "default"): {"label": group["model"]}}
    return ms


def main(root):
    root = pathlib.Path(root)
    fails = []
    for bj in sorted(root.glob("*/*/batch.json")):
        b = json.loads(bj.read_text(encoding="utf-8"))
        if b.get("mirrorOf"):          # 组内镜像台账，只校验主台账
            continue
        bid, tk, groups = b["batchId"], b.get("topicKey"), b.get("groups", {})
        names = sorted(groups)
        print(bid + ": groups=" + ",".join(names))
        for g in names:
            print("  " + g + " models=" + ",".join(sorted(model_list(groups[g]))))
        if len(names) < 2:
            continue
        base = groups[names[0]]
        for g in names[1:]:
            if groups[g].get("topicKey", tk) != tk:
                fails.append(bid + "/" + g + " topicKey 不一致")
            for part, pkg in (groups[g].get("packages") or {}).items():
                ref = (base.get("packages") or {}).get(part, {})
                if ref and pkg.get("sha256") != ref.get("sha256"):
                    fails.append(bid + "/" + g + "/" + part + " 包哈希不一致")
            for part, per_model in (groups[g].get("parts") or {}).items():
                for slug in per_model:
                    if slug not in model_list(groups[g]):
                        fails.append(bid + "/" + g + "/" + part + " 引用了未登记模型 " + slug)
    if fails:
        print("FAIL:\n  " + "\n  ".join(fails))
        return 1
    print("OK: 题面与分包一致，模型轴已登记")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1] if len(sys.argv) > 1 else "consult"))

```

### 2.1 模型轴：同批换模型怎么落盘（2026-12-05 补）

同一批里换模型是常态：网页 Gemini 从前只有 `gemini-4-carbon`，API 通道是 `gemini-3-flash-preview`；GPT 侧也可能从 6.1 升到 6.2。规则四条：

1. **模型 slug 进目录名**：`<部分>/<模型slug>/answer/`。slug 用 `vendor-version[-channel]`，小写、点号保留：`gpt-6.2-thinking`、`gemini-3-flash-preview`、`gemini-4-carbon`。
2. **换模型 = 新增子目录，绝不覆盖旧稿**。旧 slug 原样留着，作为同题不同模型的对照样本；覆盖等于毁掉实验组。
3. **型号同时登记进 `batch.json`**：`groups.<组>.models.<slug>` 记 label / pill / channel / conversationId / firstSeenAt / note（为什么换、换到哪一轮）。只写目录名不写台账，三个月后没人知道 `gpt-6.2` 是网页还是 API。
4. **换模型不新建批次**。批次只由题面与材料定义；模型的增减记在 `parts.<部分>.<slug>` 里，同一部分出现两个 slug 是正常形态。

Gemini 双模型并存的最小片段：

```json
"Gemini": {
  "models": {
    "gemini-3-flash-preview": {"label": "gemini-3-flash-preview（API）", "channel": "api.zhangsan.shop/v1",
                               "conversationId": "api:gemini-3-flash-preview",
                               "note": "网页二级菜单点不开，改走 API；P2–P7 各两轮取较长版"},
    "gemini-4-carbon": {"label": "gemini-4-carbon（网页）", "channel": "share.zhangsan.cool",
                        "conversationId": "c704ca23-…", "note": "网页早期尝试，仅 P0/P1/P2–P3"}
  },
  "packages": {},
  "packageNote": "直投提示词与证据文件，未使用 zip，故无包哈希可比",
  "parts": {"P2": {"gemini-3-flash-preview": {"status": "done"}, "gemini-4-carbon": {"status": "done"}}}
}
```

没有 zip 的通道必须写 `packageNote` 说明为何不可比，不许留空装作通过；组内镜像台账加 `mirrorOf`，校验器据此跳过，避免同一 batchId 打印两行。

### 3. 正文头五行与哈希口径

```text
<!-- conversation id: … -->
<!-- 取回时间: 2026-12-05T02:12:00+08:00 (Asia/Shanghai) -->
<!-- 字符数: 53672（正文，不含本头五行） / sha256: 90a58fabcd9e… -->
<!-- 方案组: GPT · 模型: GPT-6.2 思考更充分（gpt-6.2-thinking） · 部分: P0–P1 总纲与现场勘查 -->
<!-- 批次: 2026-12-05_B01_初版全案 · 起于 2026-12-05T01:30:08+08:00 -->
```

- **哈希只算正文**（去掉注释头）。把头部算进哈希，写一次头就改一次哈希，永远追不上。
- API 通道没有网页会话 id 时，`conversation id` 写 `api:<模型slug>`，不伪造 UUID。
- `chars` 与 `sha256` 同口径；`index.json` 另记 `bytes`（整文件字节）、`headerLines`、`hashScope`。

### 4. index.json 字段

```json
{"group":"GPT","model":"GPT-6.2 思考更充分",
 "modelSlug":"gpt-6.2-thinking","modelLabel":"GPT-6.2 思考更充分",
 "batch":"2026-12-05_B01_初版全案",
 "batchStartedAt":"2026-12-05T01:30:08+08:00","part":"P2","partLabel":"密钥获取",
 "file":"GPT-P2_原文.md","path":"P2_密钥获取/gpt-6.2-thinking/answer/GPT-P2_原文.md",
 "chars":55632,"bytes":83212,"sha256":"8705155e…",
 "headerLines":5,"hashScope":"body（去掉前 5 行注释头）",
 "refs":["assets/diagram_06.svg"],"figures":[7,8,9],"svgSourceBlocks":3,
 "refsResolve":true,"absolutePath":false}
```

### 5. 索引三层

- `consult/INDEX.md`：组 × 批次台帐 + 同轮判定规则 + 目录契约；只看这一页就能掌握全貌。
- `consult/<组>/INDEX.md`：组内批次表、**部分 × 模型矩阵**（字符、图号、状态）、分支表（部分 → 分支 → 行号）。
- 三层都要写模型 slug；只写「GPT」「Gemini」等于没写——同组换模型时分不清哪份是哪个型号。
- `consult/<组>/<批次>/BATCH.md`：本批起止、会话 id、形态、状态、对照键三行。

### 6. 图件与编号

- 图原件存 `answer/assets/diagram_0N.svg`，**同名 2× PNG 必须同时存在**（`diagram_0N.png`），另放 `README.md`（viewBox、正文位置、来源、复现步骤）。
- 正文在对应段落后插入 `![图 N](assets/diagram_0N.png)`——**只引用 PNG，不引用 SVG**；其下保留原 `<svg>` 源码块；**先引用、后源码，源码零改动**（导出与展开细节见下一节「图件归档」）。
- **图号只在批次内连续**：跨批次各自从 1 重编，避免两份「图 7」并存。

### 7. 落盘验收（每次归档后跑一遍）

先跑技能内 scripts/check_archive.py --batch <BATCH> 作为聚合门；它调用 structure、batches、check_consult --strict。

目录层级另跑 `python scripts/check_structure.py consult`：它只验 `<部分>/<模型>/answer/` 与每批 `BATCH.md`，不验正文内容；`check_batches.py` 验题面/分包/模型登记。两个都绿，才算结构+元数据都过关。


```bash
python consult/scripts/check_batches.py consult     # 同轮判定，exit 0
grep -c "^```" <每份正文>                            # 必须为偶数（围栏成对）
grep -c "^!\[" <每份正文>                            # 引用数 == 图数
# 引用目标逐条 exists，且不得是 http 或绝对路径
```

五条判据缺一不算完成：① 围栏成对；② 图引用数 == 图数且全部可解析；③ 无绝对路径与外链；④ `index.json` 的 `sha256` 与正文复算一致；⑤ `check_batches.py` exit 0 且输出里每个部分引用的模型都已登记。

图件路径随模型走：`<部分>/<模型slug>/answer/assets/`；合订稿若跨模型引用图，链接必须写全相对路径（`P3_解密与校验/gpt-6.2-thinking/answer/assets/diagram_09.svg`），不能只写 `assets/…`。

### 8. 已踩过的坑

- **删重复块要按「逐字包含」判，不按前缀**：R1 旧档把总纲+部分一存了两遍，第二份是 36,925 字符的完整子串（`sha256 96d6e92b…` 相等），删的是副本不是内容；删前先证 `a === b.slice(-len)`。
- **未闭合围栏会吞正文**：截断稿末尾的 ``` 若不补闭合，渲染时后面的状态说明全被并进代码块；归档后必须数围栏。
- **两套「一、二、三」同处一文件**（总纲 + 部分一）时，引述写「P0 二」「P1 二」，不写裸「第二章」；索引表必须能定位到行号。
- **改头即改哈希**：先定哈希口径（正文），再写头，最后写 `index.json`，顺序反了就永远对不上。
- **换模型覆盖旧 slug = 毁样本**：新模型必须开新 slug 子目录，旧稿原地保留；这是同题对照的唯一凭据。
- **只写组名不写型号 = 没写**：网页 Gemini 默认落 `gemini-4-carbon`，API 是 `gemini-3-flash-preview`，两者稿子差异很大，不能都记成「Gemini」。
- **合订稿的图路径要重写**：分卷移进模型子目录后，合订稿里的 `assets/diagram_0N.svg` 会全部失效；合订时逐条改写成含模型 slug 的相对路径，并跑链接检查。
### 取文即取图：SVG 与 PNG 必须同一次从对话页面拿到（2026-12-06 用户定规，硬约束）

用户原话（2026-12-06）："这次是你给他补上的 PNG，下次一定要遵守规范，从浏览器对话中获取 PNG 和 SVG。"

**含义**：PNG 不是我事后用本地脚本"补"出来的，而是取文环节就要从**对话页面本身**取回的第二份产物。取文只取 SVG、PNG 靠离线转换 = 不合规。

每张图三件套，一次拿全：

| 产物 | 来源 | 方法 |
|---|---|---|
| `diagram_0N.svg` | 页面内联 `<svg>` 源码，或 `img[src^="data:image/svg+xml"]` 的 data URI 解码 | `page.evaluate` 取 `outerHTML` / `atob` 解码，字节级落盘 |
| `diagram_0N.png` | **同一元素在页面上的渲染结果** | Playwright 元素级截图（`locator('svg').nth(k).screenshot()`，或元素设 `width=vbW*2` 后 `browser_take_screenshot` 带 element ref） |
| `README.md` | 记录 `viewBox` / 正文位置 / `svg_source` / `png_source` | 每图一行，`png_source` 只允许 `browser-element-screenshot` 或 `local-rasterize(fallback)` |

- **顺序**：先取 SVG（原件）→ 再截 PNG（渲染件）→ 立即写 README 标注来源。页面一旦折叠或重排就截不到了，与断点续写"先落档"同理。
- **PNG 尺寸**：`viewBox * 2`；不放大到 2× 会得到模糊的 1× 图。
- **兜底**：元素已不在 DOM、或 SVG 是模板源码（见下节）必须展开时，才用 `scripts/svg2png.cjs` 本地栅格化，并在 README 写明 `png_source: local-rasterize(fallback)` 与原因。**兜底不是默认路径。**
- **验收**：每张 `.svg` 都有同名 `.png`；`.png` 尺寸 = viewBox*2；非全白（抽样非白像素 > 1%）；正文 `![...](...png)` 数 == 图数且逐个 exists。
