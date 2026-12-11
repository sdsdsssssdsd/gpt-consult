#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
build_diagrams.py — 从同一份节点/边数据生成 draw.io 与 Mermaid 两套图。

分工（2026-12-11 用户定规）：
  · draw.io → 复杂、完整、带分支：四道判定菱形 + 三条失败支线 + 闭环回边。
  · Mermaid → 简洁到一眼看懂：一条主线 + 一个回路，只保留「缺件就补包」这一层。

设计约束：
  1. 一份数据 → 两个产物，禁止手写第二套（两图必然漂移）。
  2. 每条边都有显式折点（waypoints），几何可被 validate_geometry.py 逐段复算。
  3. 文本宽度用本地估算器当场检查，不靠肉眼。
  4. draw.io 端 math="1"，标注里的 $$...$$ 由 MathJax 渲染。

用法:
    python build_diagrams.py
"""

from __future__ import annotations

import html
import os
import sys
from dataclasses import dataclass, field
from typing import List, Tuple

OUT_DIR = os.path.dirname(os.path.abspath(__file__))

# ----------------------------------------------------------------------------
# 数据结构
# ----------------------------------------------------------------------------


@dataclass
class Node:
    id: str
    x: float
    y: float
    w: float
    h: float
    kind: str            # local gpt ask state terminal interrupt diamond note lane title legend
    lines: List[str]     # 第一行自动加粗
    fs: float = 11
    lane: str = ""       # 归属泳道 id（Mermaid 用；draw.io 靠坐标）

    @property
    def label(self) -> str:
        return self.lines[0] if self.lines else self.id


@dataclass
class Edge:
    frm: str
    to: str
    label: str = ""
    kind: str = "flow"   # flow | feedback | reverse | interrupt
    frm_side: str = "auto"
    to_side: str = "auto"
    via: List[Tuple[float, float]] = field(default_factory=list)


@dataclass
class Figure:
    stem: str
    title: str
    subtitle: str
    canvas: Tuple[int, int]
    nodes: List[Node]
    edges: List[Edge]
    with_drawio: bool = True
    with_mermaid: bool = True
    direction: str = "LR"
    mmd_init: str = ""


# ----------------------------------------------------------------------------
# 样式表
# ----------------------------------------------------------------------------

FILL = {
    "local":     ("#dae8fc", "#6c8ebf"),
    "gpt":       ("#d5e8d4", "#82b366"),
    "ask":       ("#ffe6cc", "#d79b00"),
    "diamond":   ("#ffe6cc", "#d79b00"),
    "state":     ("#f5f5f5", "#7f7f7f"),
    "terminal":  ("#cdeb8b", "#5a8a1e"),
    "interrupt": ("#f8cecc", "#b85450"),
    "note":      ("#fff2cc", "#d6b656"),
    "legend":    ("none",    "#b3b3b3"),
}

EDGE_COLOR = {
    "flow":      ("#333333", 1.0, "0"),
    "feedback":  ("#b85450", 1.0, "1"),
    "reverse":   ("#d79b00", 2.0, "0"),
    "pack":      ("#d79b00", 2.0, "1"),
    "interrupt": ("#b85450", 1.6, "1"),
}


def esc(s: str) -> str:
    return html.escape(s, quote=True)


def node_html(n: Node) -> str:
    parts = []
    for i, ln in enumerate(n.lines):
        parts.append(f"<b>{esc(ln)}</b>" if i == 0 else esc(ln))
    return "<br>".join(parts)


def mmd_label(n: Node) -> str:
    return "<br/>".join(ln.replace("|", "／").replace('"', "'") for ln in n.lines)


# ----------------------------------------------------------------------------
# 几何工具（生成端与校验端共享同一套算法）
# ----------------------------------------------------------------------------


def anchor(n: Node, side: str) -> Tuple[float, float]:
    if side == "left":
        return (n.x, n.y + n.h / 2)
    if side == "right":
        return (n.x + n.w, n.y + n.h / 2)
    if side == "top":
        return (n.x + n.w / 2, n.y)
    if side == "bottom":
        return (n.x + n.w / 2, n.y + n.h)
    return (n.x + n.w / 2, n.y + n.h / 2)


def text_width(s: str, fs: float) -> float:
    """粗估显示宽度。

    标定依据（2026-12-11 实测）：初版按 ASCII 0.55×fs 估，导出 PNG 后
    `aria-disabled: true→false` 与 `consult/组/批次/部分/slug` 两行在
    195×104 的框里被裁掉 2–3 个字符 —— draw.io 实际用的回退字体 Latin
    前进宽度接近 0.75×fs。按 0.75 重估后不再溢出。
    """
    w = 0.0
    for ch in s:
        w += fs * (1.0 if ord(ch) > 0x2000 else 0.75)
    return w


# ----------------------------------------------------------------------------
# draw.io 生成
# ----------------------------------------------------------------------------


def drawio_style(n: Node) -> str:
    if n.kind == "lane":
        return ("rounded=0;whiteSpace=wrap;html=1;fillColor=none;strokeColor=#b3b3b3;"
                "dashed=0;verticalAlign=top;align=left;container=1;collapsible=0;"
                f"spacingLeft=10;spacingTop=6;fontSize={n.fs};fontStyle=1;")
    if n.kind == "title":
        return ("text;html=1;strokeColor=none;fillColor=none;align=left;verticalAlign=middle;"
                f"whiteSpace=wrap;fontSize={n.fs};fontStyle=1;")
    if n.kind == "legend":
        return ("rounded=0;whiteSpace=wrap;html=1;fillColor=none;strokeColor=#b3b3b3;"
                f"dashed=0;align=left;verticalAlign=top;spacingLeft=8;spacingTop=6;fontSize={n.fs};")
    if n.kind == "diamond":
        return (f"rhombus;whiteSpace=wrap;html=1;fillColor={FILL['diamond'][0]};"
                f"strokeColor={FILL['diamond'][1]};verticalAlign=middle;align=center;"
                f"fontSize={n.fs};strokeWidth=1.5;")
    fill, stroke = FILL.get(n.kind, FILL["state"])
    dash = "dashed=1;" if n.kind == "note" else "dashed=0;"
    return (f"rounded=1;arcSize=8;whiteSpace=wrap;html=1;fillColor={fill};strokeColor={stroke};"
            f"{dash}verticalAlign=top;align=left;spacingLeft=8;spacingTop=6;"
            f"fontSize={n.fs};strokeWidth=1;")


def frac(side: str, axis: str) -> float:
    table = {"left": (0, 0.5), "right": (1, 0.5), "top": (0.5, 0), "bottom": (0.5, 1)}
    x, y = table.get(side, (0.5, 0.5))
    return x if axis == "x" else y


def drawio_edge_style(e: Edge) -> str:
    color, width, dash = EDGE_COLOR[e.kind]
    return (f"edgeStyle=orthogonalEdgeStyle;rounded=1;html=1;endArrow=block;endFill=1;"
            f"strokeColor={color};strokeWidth={width};dashed={dash};"
            f"exitX={frac(e.frm_side, 'x')};exitY={frac(e.frm_side, 'y')};exitDx=0;exitDy=0;"
            f"entryX={frac(e.to_side, 'x')};entryY={frac(e.to_side, 'y')};entryDx=0;entryDy=0;"
            f"fontSize=9;labelBackgroundColor=#ffffff;")


def emit_drawio(fig: Figure) -> str:
    W, H = fig.canvas
    out = ['<mxfile host="app.diagrams.net" agent="build_diagrams.py" version="24.7.17" type="device">',
           f'  <diagram id="{fig.stem}" name="{esc(fig.title)}">',
           f'    <mxGraphModel dx="{W}" dy="{H}" grid="1" gridSize="10" guides="1" tooltips="1" '
           f'connect="1" arrows="1" fold="1" page="1" pageScale="1" pageWidth="{W}" '
           f'pageHeight="{H}" math="1" shadow="0">',
           '      <root>', '        <mxCell id="0"/>', '        <mxCell id="1" parent="0"/>']

    for n in [x for x in fig.nodes if x.kind == "lane"] + [x for x in fig.nodes if x.kind != "lane"]:
        out.append(f'        <mxCell id="{n.id}" value="{esc(node_html(n))}" style="{drawio_style(n)}" '
                   f'vertex="1" parent="1">')
        out.append(f'          <mxGeometry x="{n.x}" y="{n.y}" width="{n.w}" height="{n.h}" as="geometry"/>')
        out.append('        </mxCell>')

    for i, e in enumerate(fig.edges):
        out.append(f'        <mxCell id="e{i}_{e.frm}_{e.to}" value="{esc(e.label)}" '
                   f'style="{drawio_edge_style(e)}" edge="1" parent="1" source="{e.frm}" target="{e.to}">')
        if e.via:
            pts = "".join(f'<mxPoint x="{x}" y="{y}"/>' for x, y in e.via)
            out.append(f'          <mxGeometry relative="1" as="geometry"><Array as="points">{pts}</Array>'
                       f'</mxGeometry>')
        else:
            out.append('          <mxGeometry relative="1" as="geometry"/>')
        out.append('        </mxCell>')

    out += ['      </root>', '    </mxGraphModel>', '  </diagram>', '</mxfile>']
    return "\n".join(out) + "\n"


# ----------------------------------------------------------------------------
# Mermaid 生成
# ----------------------------------------------------------------------------

MMD_CLASS = {
    "local":     "classDef local fill:#dae8fc,stroke:#6c8ebf,color:#111;",
    "gpt":       "classDef gpt fill:#d5e8d4,stroke:#82b366,color:#111;",
    "ask":       "classDef ask fill:#ffe6cc,stroke:#d79b00,stroke-width:2px,color:#111;",
    "diamond":   "classDef diamond fill:#ffe6cc,stroke:#d79b00,stroke-width:2px,color:#111;",
    "state":     "classDef state fill:#f5f5f5,stroke:#7f7f7f,color:#111;",
    "terminal":  "classDef terminal fill:#cdeb8b,stroke:#5a8a1e,stroke-width:2px,color:#111;",
    "interrupt": "classDef interrupt fill:#f8cecc,stroke:#b85450,color:#111;",
    "note":      "classDef note fill:#fff2cc,stroke:#d6b656,color:#111;",
}


def emit_mermaid(fig: Figure) -> str:
    lanes = [n for n in fig.nodes if n.kind == "lane"]
    by_lane = {ln.id: [] for ln in lanes}
    loose = []
    for n in fig.nodes:
        if n.kind in ("lane", "text", "title"):
            continue
        if n.lane and n.lane in by_lane:
            by_lane[n.lane].append(n)
        else:
            loose.append(n)

    out = ([fig.mmd_init] if fig.mmd_init else []) + [f"flowchart {fig.direction}"]
    for ln in lanes:
        out.append(f'  subgraph {ln.id}["{ln.label.replace(chr(34), chr(39))}"]')
        for n in by_lane[ln.id]:
            out.append(f'    {n.id}{mmd_shape(n)}')
        out.append("  end")
    for n in loose:
        out.append(f'  {n.id}{mmd_shape(n)}')

    for e in fig.edges:
        arrow = {"flow": "-->", "feedback": "-.->", "reverse": "==>", "interrupt": "-.->", "pack": "-.->"}[e.kind]
        lab = e.label.replace('"', "'").replace("|", "／")
        out.append(f'  {e.frm} {arrow}|"{lab}"| {e.to}' if lab else f'  {e.frm} {arrow} {e.to}')

    if fig.mmd_init:  # 黑白硬编码：不管宿主题是什么都只有黑白
        boxes = [n.id for n in fig.nodes if n.kind != "diamond"]
        dias = [n.id for n in fig.nodes if n.kind == "diamond"]
        out.append("  classDef mono fill:#ffffff,stroke:#000000,stroke-width:2px,color:#000000;")
        if boxes:
            out.append(f"  class {','.join(boxes)} mono;")
        if dias:
            out.append(f"  class {','.join(dias)} mono;")
        n_edge = len(fig.edges)
        out.append("  linkStyle " + ",".join(str(i) for i in range(n_edge))
                   + " stroke:#000000,stroke-width:1.6px;")
    if not fig.mmd_init:  # 彩色模式下用 MMD_CLASS，黑白模式已硬编码
        for k in sorted({n.kind for n in fig.nodes if n.kind in MMD_CLASS}):
            ids = ",".join(n.id for n in fig.nodes if n.kind == k)
            out.append(f"  class {ids} {k};")
        for k in sorted({n.kind for n in fig.nodes if n.kind in MMD_CLASS}):
            out.append("  " + MMD_CLASS[k])
        for ln in lanes:
            out.append(f"  style {ln.id} fill:none,stroke:#b3b3b3,stroke-width:1px")
    return "\n".join(out) + "\n"


def mmd_shape(n: Node) -> str:
    if n.kind in ("diamond",):
        return '{"' + mmd_label(n) + '"}'
    if n.kind == "terminal":
        return '(["' + mmd_label(n) + '"])'
    return '["' + mmd_label(n) + '"]'


# ----------------------------------------------------------------------------
# 图 1：复杂完整分支流程（draw.io）
# ----------------------------------------------------------------------------


def fig_full_branch() -> Figure:
    nodes = [
        Node("T", 40, 18, 1100, 30, "title",
             ["gpt-consult｜一轮咨询的完整分支流程（DSH ⇄ GPT）"], 14),

        Node("L1", 30, 80, 1990, 260, "lane", ["DSH 本地｜门槛不过就退回，不硬发"]),
        Node("L2", 30, 380, 1990, 180, "lane", ["GPT 外部大脑｜每轮都拿整包"]),
        Node("L3", 30, 600, 1990, 280, "lane", ["DSH 本地｜每轮都要取文 → 归档 → 复算，再决定还缺什么"]),

        Node("A0", 40, 110, 200, 100, "local", [
            "① 本地一级思考",
            "读源码 / 跑实验 / 量数字",
            "G0 四行卡：问题·已排除",
            "· 已测量·为什么仓库答不了",
        ]),
        Node("D1", 280, 110, 160, 100, "diamond", ["G0 过门?"], 10),
        Node("A2", 480, 110, 200, 100, "local", [
            "② 组包 PACKAGE_READY",
            "QUESTION / DELTA",
            "+ raw/ src/ contract/",
            "→ zip + sha256",
        ]),
        Node("D2", 720, 110, 160, 100, "diamond", ["G1 三查过?"], 10),
        Node("A3", 920, 110, 200, 100, "local", [
            "③ 发送（整包 + 本轮问题）",
            "chip 在 composer",
            "本地字节数 = 包字节数",
            "aria-disabled=false",
        ]),
        Node("F1", 260, 250, 200, 76, "interrupt", [
            "回 LOCAL_ONLY",
            "继续读 / 继续试，凑不齐就不发",
        ], 10.5),
        Node("F2", 700, 250, 200, 76, "interrupt", [
            "回 PACKAGE_READY",
            "chip / 字节数 / 发送键",
        ], 10.5),

        Node("B2", 480, 415, 200, 100, "ask", [
            "反点菜（缺料时才走）",
            "「继续 P_r 还需 X」",
            "DSH 补料 + 重新压包",
            "→ 整包重发（H03）",
        ]),
        Node("B1", 920, 415, 200, 100, "gpt", [
            "④ GPT 第 r 次思考",
            "r ≥ 2｜读整包",
            "只写出其中一部分 P_r",
            "表格/公式/编号自成体系",
        ]),

        Node("A4", 700, 635, 200, 100, "local", [
            "⑤ 取文 G2（逐部分）",
            "stop 消失 + 60s×2 等长",
            "三闸：pipe>0 · 公式成对",
            "字符数 > innerText",
        ]),
        Node("A5", 940, 635, 200, 100, "local", [
            "⑥ 五轴归档 G3",
            "consult/…/answer/",
            "组·批次·部分·slug",
            "五行头 + batch.json",
        ]),
        Node("A6", 1180, 635, 200, 100, "local", [
            "⑦ 本地复算（逐部分）",
            "这一部分里的每个数字重算",
            "→ DELTA.md 增量",
            "复算不过 ⇒ 结论不成立",
        ]),
        Node("D6", 1420, 635, 140, 100, "diamond", ["数字对得上?"], 9.5),
        Node("D7", 1600, 635, 140, 100, "diamond", ["⑧ 还缺什么?", "缺料·缺部分"], 9),
        Node("A7", 1780, 635, 180, 100, "terminal", [
            "⑨ 齐了 → G4 交付",
            "完整方案 + 未命中项",
            "归档合规 ≠ 结论可进实现",
        ]),

        Node("F3", 700, 760, 200, 76, "interrupt", [
            "INTERRUPTED",
            "先落档：错误条出现即停，别等",
        ], 10.5),
        Node("F4", 940, 760, 200, 76, "interrupt", [
            "回 STREAMING / 走接口",
            "三闸不过就走接口取全文",
        ], 10.5),
        Node("F5", 1180, 760, 200, 76, "interrupt", [
            "回 LOCAL_BLOCKED",
            "不许带着没复算的数字往下写",
        ], 10.5),

        Node("N1", 1160, 110, 800, 210, "note", [
            "轮次不封顶：7 只是我举例，不是上限",
            "r = 2　首投整包 → 拿到第一批 P_r",
            "r = 3　反点菜：GPT 反向点名缺什么材料",
            "r ≥ 4　逐部分收口：每轮都走 取文 → 归档 → 复算",
            "停止条件只有一条：Δ_r = ∅ 且每一部分都取回并复算过（右下图形式化）",
            "",
            "每轮都重发整包：站点会截断早期上下文，",
            "包不能丢（H03）；只补一句文字追问 = 让它编。",
        ], 10.5),
        Node("N2", 40, 415, 420, 140, "note", [
            "反点菜不是失败",
            "它把「我猜你要什么」换成「你告诉我还缺什么」。",
            "缺件不问清 → P_r 之后全要重写；",
            "所以这一步省的是返工，不是轮次。",
        ], 10.5),
        Node("N4", 1160, 400, 800, 150, "note", [
            "形式化：轮次由「缺口清空」决定，不是次数",
            "材料集　M(r+1) = M(r) ∪ F(Δ(r))　　Δ(r) = Missing(R(r))",
            "收敛轮次　r* = min{ r ≥ 2 : Δ(r) = ∅ 且 cov(P | M≤r) = 1 }",
            "优势　M 单调 ⇒ cov 单调不减 ⇒ 迭代不劣于直问",
            "F 补采 · Δ 缺件集 · cov 覆盖比例 · sup r* 无先验上界（材料不可得时可为 ∞）",
        ], 10.5),
        Node("N3", 40, 635, 620, 180, "note", [
            "口径：一轮 = 一次完整往返，不是一次提问",
            "· 一轮 = 发送 + 60–120 s 生成 + 取文三闸 + 归档 + 复算；",
            "　所以 r* 轮 ≈ 一份完整方案，不是 r* 份方案。",
            "· 取回来的每个数字都只是假设：进代码前回仓库复算（H02）。",
            "· ARCHIVED ≠ ACCEPTED：归档合规也不等于结论能进实现。",
        ], 10.5),
        Node("LG", 40, 828, 620, 46, "legend", [
            "图例：实线 = 正常流转；橙虚线 = 补料后整包重发",
            "　　　右侧长轨 = 只缺下一部分，不换包再要；红色 = 失败回退与中断",
        ], 9.5),
    ]
    for n in nodes:
        if n.kind in ("local", "terminal", "interrupt", "diamond"):
            if n.y < 340:
                n.lane = "L1"
            elif n.y < 560:
                n.lane = "L2"
            else:
                n.lane = "L3"
        elif n.kind in ("gpt", "ask"):
            n.lane = "L2"
        elif n.kind == "note":
            n.lane = "L1" if n.y < 340 else ("L2" if n.y < 560 else "L3")
    edges = [
        Edge("A0", "D1", "", "flow", "right", "left"),
        Edge("D1", "A2", "过", "flow", "right", "left"),
        Edge("D1", "F1", "不过", "interrupt", "bottom", "top"),
        Edge("A2", "D2", "", "flow", "right", "left"),
        Edge("D2", "A3", "过", "flow", "right", "left"),
        Edge("D2", "F2", "不过", "interrupt", "bottom", "top"),
        Edge("A3", "B1", "送：整包 zip + 第 r 轮问题", "flow", "bottom", "top"),
        Edge("B1", "A4", "", "flow", "bottom", "top", [(1020, 575), (800, 575)]),
        Edge("A4", "A5", "", "flow", "right", "left"),
        Edge("A5", "A6", "", "flow", "right", "left"),
        Edge("A6", "D6", "", "flow", "right", "left"),
        Edge("D6", "D7", "对得上", "flow", "right", "left"),
        Edge("D6", "F5", "对不上", "interrupt", "bottom", "top"),
        Edge("D7", "A7", "齐了", "flow", "right", "left"),
        Edge("D7", "B2", "缺材料", "pack", "top", "bottom", [(1670, 585), (580, 585)]),
        Edge("D7", "A3", "缺下一部分：不换包，再要一段", "flow", "top", "top",
             [(1670, 600), (1990, 600), (1990, 64), (1020, 64)]),
        Edge("B2", "A2", "补料 + 重组包｜r+1 整包重发", "pack", "top", "bottom"),
        Edge("A4", "F3", "中断", "interrupt", "bottom", "top"),
        Edge("A5", "F4", "三闸不过", "interrupt", "bottom", "top"),
    ]
    return Figure(
        stem="01_full_branch",
        title="一轮咨询的完整分支流程",
        subtitle="本地 → 组包 → 发送 → GPT 逐部分写 → 每轮取文/归档/复算 → 判定还缺什么 → 循环或交付",
        canvas=(2060, 900),
        nodes=nodes, edges=edges,
        with_mermaid=False,
    )


def fig_state_machine() -> Figure:
    rows = [
        ("S0", 110, "state",    ["LOCAL_ONLY", "尚未写 G0 四行卡；继续本地读"]),
        ("S1", 220, "state",    ["LOCAL_BLOCKED", "四行卡齐全，仓库确实答不了"]),
        ("S2", 330, "state",    ["PACKAGE_READY", "完整 zip + prompt 快照 + 包 sha256"]),
        ("S3", 440, "state",    ["SEND_READY", "chip / 字节数 / 发送键三查通过"]),
        ("S4", 550, "state",    ["STREAMING", "已发送；stop 可见或文本在增长"]),
        ("S5", 660, "state",    ["RESPONSE_STABLE", "stop 消失 + 长度两次不变"]),
        ("S6", 770, "state",    ["EXTRACT_VERIFIED", "三闸通过 + 回执 bodyInRaw=true"]),
        ("S7", 880, "state",    ["ARCHIVED", "五轴路径 + 五行头 + index 哈希"]),
        ("S8", 990, "state",    ["LOCAL_VERIFIED", "统一检查器 exit 0 + 本地复算完成"]),
        ("S9", 1100, "terminal", ["ACCEPTED", "用户确认 / 交付（终态）"]),
    ]
    nodes = [Node("T", 60, 30, 1100, 46, "title", [
        "gpt-consult 状态机与五道门｜ARCHIVED 不等于 ACCEPTED"], 13)]
    for sid, y, kind, lines in rows:
        nodes.append(Node(sid, 380, y, 300, 76, kind, lines))
    nodes.append(Node("SI", 760, 600, 280, 76, "interrupt", [
        "INTERRUPTED", "错误条 / 流中止：先落档，再决定续写"]))
    nodes.append(Node("LG", 760, 1120, 400, 96, "legend", [
        "图例",
        "实线 = 正常流转；红色虚线 = 失败回退 / 中断",
        "本图只画状态与门；轮次无固定上限（补料环见 01 图）",
    ]))

    edges = [
        Edge("S0", "S1", "G0 四行卡齐全", "flow", "bottom", "top"),
        Edge("S1", "S2", "G0 通过", "flow", "bottom", "top"),
        Edge("S2", "S3", "zip + sha256 + prompt 快照", "flow", "bottom", "top"),
        Edge("S3", "S4", "G1 三查通过", "flow", "bottom", "top"),
        Edge("S4", "S5", "G2｜stop 消失 + 60s×2 等长", "flow", "bottom", "top"),
        Edge("S5", "S6", "三闸 + 回执 bodyInRaw", "flow", "bottom", "top"),
        Edge("S6", "S7", "G3｜五轴 + index + batch", "flow", "bottom", "top"),
        Edge("S7", "S8", "结构校验 exit 0", "flow", "bottom", "top"),
        Edge("S8", "S9", "G4｜本地复算 + 未命中项", "flow", "bottom", "top"),

        Edge("S4", "SI", "错误条 / 流中止", "interrupt", "right", "left",
             [(720, 588), (720, 638)]),
        Edge("SI", "S6", "部分稿先落档", "interrupt", "left", "right",
             [(700, 620), (700, 808)]),
        Edge("SI", "S3", "重发（仍是整包）", "interrupt", "top", "right",
             [(900, 478)]),

        Edge("S3", "S2", "三查失败", "feedback", "left", "left",
             [(210, 478), (210, 368)]),
        Edge("S5", "S4", "假稳定", "feedback", "left", "left",
             [(180, 698), (180, 588)]),
        Edge("S6", "S5", "三闸失败", "feedback", "left", "left",
             [(150, 808), (150, 698)]),
        Edge("S7", "S6", "结构错误", "feedback", "left", "left",
             [(120, 918), (120, 808)]),
        Edge("S8", "S1", "结论不成立", "feedback", "left", "left",
             [(90, 1028), (90, 258)]),
    ]
    return Figure(
        stem="02_state_machine",
        title="状态机与五道门",
        subtitle="LOCAL_ONLY → … → ACCEPTED；任何一步失败回到上一状态，不能合并成「已完成」",
        canvas=(1220, 1260),
        nodes=nodes, edges=edges,
        with_mermaid=False,
    )


# ----------------------------------------------------------------------------
# 图 3：Typora 一页看懂（只出 Mermaid）
# ----------------------------------------------------------------------------


def fig_simple() -> Figure:
    """给人看的一页版：纵向、黑白、每行 ≤ 11 个汉字（避免 mermaid 自动折行）。

    拓扑要点：取文/归档/复算在环内——GPT 是逐部分写的，所以每轮都要取一次、
    验一次、复算一次，然后才判断「还缺什么」。不是等「不缺了」才开始取文。
    """
    mono = ('%%{init: {"theme":"neutral","themeVariables":{'
            '"primaryColor":"#ffffff","primaryTextColor":"#000000",'
            '"primaryBorderColor":"#000000","lineColor":"#000000",'
            '"secondaryColor":"#ffffff","tertiaryColor":"#ffffff",'
            '"fontSize":"16px"},"flowchart":{"wrappingWidth":320,'
            '"htmlLabels":false,"curve":"basis","nodeSpacing":40,"rankSpacing":50}}}%%')
    nodes = [
        Node("A", 0, 0, 180, 60, "local", ["① 先本地自己想办法", "读源码·跑实验·量数字"]),
        Node("B", 0, 0, 180, 60, "local", ["② 打成完整附件包", "问题单+材料+上下文"]),
        Node("C", 0, 0, 180, 60, "local", ["③ 整包发给 GPT"]),
        Node("D", 0, 0, 180, 60, "gpt", ["④ GPT 第 r 次思考", "只写其中一部分"]),
        Node("E", 0, 0, 180, 60, "local", ["⑤ 逐部分取文 + 三闸"]),
        Node("F", 0, 0, 180, 60, "local", ["⑥ 归档 + 本地复算"]),
        Node("G", 0, 0, 180, 60, "diamond", ["⑦ 还缺什么？"]),
        Node("H", 0, 0, 180, 60, "ask", ["⑧ 补料 + 重压包"]),
        Node("I", 0, 0, 180, 60, "terminal", ["⑨ 完整方案"]),
    ]
    edges = [
        Edge("A", "B", "", "flow", "bottom", "top"),
        Edge("B", "C", "", "flow", "bottom", "top"),
        Edge("C", "D", "", "flow", "bottom", "top"),
        Edge("D", "E", "", "flow", "bottom", "top"),
        Edge("E", "F", "", "flow", "bottom", "top"),
        Edge("F", "G", "", "flow", "bottom", "top"),
        Edge("G", "H", "缺材料", "flow", "right", "right"),
        Edge("H", "C", "整包重发，r ← r+1", "pack", "right", "right"),
        Edge("G", "C", "缺下一部分", "flow", "left", "left"),
        Edge("G", "I", "都齐了", "flow", "bottom", "top"),
    ]
    return Figure(
        stem="03_simple",
        title="gpt-consult 一轮咨询：九步一张图",
        subtitle=("先本地想 → 打整包 → 发给 GPT → 逐部分取文/归档/复算 → 缺料补料、缺段再要（r 不封顶）→ 齐了才交付"),
        canvas=(780, 1180), nodes=nodes, edges=edges,
        with_drawio=False, with_mermaid=True, direction="TD", mmd_init=mono)


def report_text_fit(fig: Figure) -> list:
    """生成端自检：每行文字估算宽度是否放得进框内可用宽。"""
    warns = []
    for n in fig.nodes:
        if n.kind in ("lane", "title"):
            continue
        pad = 16 if n.kind != "diamond" else 26
        avail = n.w - pad
        for ln in n.lines:
            if not ln:
                continue
            if "\$\$" in ln or ln.count("\$") >= 2:
                continue  # LaTeX 行由 MathJax 排版，宽度无法按字符估算
            w = text_width(ln, n.fs)
            if w > avail:
                warns.append(f"[TEXT] {fig.stem} {n.id}: 行宽 {w:.0f} > 可用 {avail:.0f} :: {ln[:24]}")
    return warns


def main() -> int:
    figs = [fig_full_branch(), fig_state_machine(), fig_simple()]
    warns: List[str] = []
    for fig in figs:
        if fig.with_drawio:
            with open(os.path.join(OUT_DIR, fig.stem + ".drawio"), "w", encoding="utf-8", newline="\n") as f:
                f.write(emit_drawio(fig))
        if fig.with_mermaid:
            m = emit_mermaid(fig)
            with open(os.path.join(OUT_DIR, fig.stem + ".mmd"), "w", encoding="utf-8", newline="\n") as f:
                f.write(m)
            with open(os.path.join(OUT_DIR, fig.stem + ".mermaid.md"), "w", encoding="utf-8", newline="\n") as f:
                f.write(f"# {fig.title}\n\n> {fig.subtitle}\n>\n"
                        f"> Typora 直接打开本文件即渲染；源码在 `{fig.stem}.mmd`"
                        + (f"，可编辑矢量源是同目录 `{fig.stem}.drawio`。\n\n" if fig.with_drawio else "。\n\n")
                        + f"```mermaid\n{m}```\n")
        warns.extend(report_text_fit(fig))
        print(f"  wrote {fig.stem}")
    if warns:
        print("\n文本宽度告警（先改标签再加宽画布）：")
        for w in warns:
            print("  " + w)
        return 1
    print("\n文本宽度自检：PASS")
    return 0


if __name__ == "__main__":
    sys.exit(main())
