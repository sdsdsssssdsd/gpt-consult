#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
validate_geometry.py — 对 .drawio 做几何与文本的硬校验（不依赖渲染）。

为什么需要它：draw.io 导出的 PNG 只能被人眼看出「明显」的问题，
而「线从框里穿过」「文字超出 3 px」「两个框重叠 6 px」这类缺陷
在缩略图上几乎看不见。这里用 XML 里的坐标直接复算。

六项判据（任一不过即 FAIL）：
  C1 所有节点在画布内
  C2 所有非 lane 节点在某个 lane 内（没有 lane 的图跳过）
  C3 非 lane 节点两两不重叠
  C4 边的折线（锚点→折点→锚点）不与任何第三方节点 bbox 相交
  C5 每个节点的每行文字估算宽度 ≤ 框内可用宽度（与 build 端同一套系数）
  C6 文本里 $$...$$ 成对、$...$ 成对且不跨越 $$ 边界

用法:
    python validate_geometry.py 01_round_loop.drawio 02_state_machine.drawio
    python validate_geometry.py --self-test      # 跑三个负对照，必须全部被抓住
"""

from __future__ import annotations

import copy
import os
import re
import sys
import xml.etree.ElementTree as ET
from dataclasses import dataclass
from typing import Dict, List, Tuple

# --- 与 build_diagrams.text_width 保持同一套系数（改一处必须改两处）----------
ASCII_RATIO = 0.75


def text_width(s: str, fs: float) -> float:
    return sum(fs * (1.0 if ord(c) > 0x2000 else ASCII_RATIO) for c in s)


@dataclass
class Box:
    id: str
    x: float
    y: float
    w: float
    h: float
    kind: str
    text: str

    @property
    def x2(self) -> float:
        return self.x + self.w

    @property
    def y2(self) -> float:
        return self.y + self.h


@dataclass
class EdgeSpec:
    id: str
    src: str
    dst: str
    pts: List[Tuple[float, float]]


def style_get(style: str, key: str, default: str = "") -> str:
    for part in style.split(";"):
        if "=" in part:
            k, v = part.split("=", 1)
            if k.strip() == key:
                return v
    return default


def strip_html(s: str) -> List[str]:
    s = s.replace("<br>", "\n").replace("<br/>", "\n").replace("<br />", "\n")
    s = re.sub(r"<[^>]+>", "", s)
    s = (s.replace("&lt;", "<").replace("&gt;", ">")
          .replace("&quot;", '"').replace("&#39;", "'").replace("&amp;", "&"))
    return [ln for ln in s.split("\n")]


def parse(path: str) -> Tuple[List[Box], List[EdgeSpec], Tuple[float, float]]:
    tree = ET.parse(path)
    root = tree.getroot()
    model = root.find(".//mxGraphModel")
    canvas = (float(model.get("pageWidth", "0")), float(model.get("pageHeight", "0")))

    cells = model.findall(".//mxCell")
    by_id: Dict[str, Box] = {}
    raw_edges = []
    for c in cells:
        cid = c.get("id")
        if c.get("vertex") == "1":
            g = c.find("mxGeometry")
            style = c.get("style", "")
            kind = "lane" if "container=1" in style else "node"
            if "text;" in style:
                kind = "text"
            by_id[cid] = Box(
                id=cid,
                x=float(g.get("x", 0)), y=float(g.get("y", 0)),
                w=float(g.get("width", 0)), h=float(g.get("height", 0)),
                kind=kind, text=c.get("value", ""),
            )
        elif c.get("edge") == "1":
            raw_edges.append(c)

    edges: List[EdgeSpec] = []
    for c in raw_edges:
        style = c.get("style", "")
        src, dst = c.get("source"), c.get("target")
        if src not in by_id or dst not in by_id:
            continue
        s, d = by_id[src], by_id[dst]

        def pt(b: Box, fx: str, fy: str) -> Tuple[float, float]:
            return (b.x + b.w * float(fx), b.y + b.h * float(fy))

        a = pt(s, style_get(style, "exitX", "0.5"), style_get(style, "exitY", "0.5"))
        b = pt(d, style_get(style, "entryX", "0.5"), style_get(style, "entryY", "0.5"))
        via: List[Tuple[float, float]] = []
        arr = c.find(".//Array[@as='points']")
        if arr is not None:
            for p in arr.findall("mxPoint"):
                via.append((float(p.get("x")), float(p.get("y"))))
        edges.append(EdgeSpec(c.get("id", ""), src, dst, [a] + via + [b]))
    return list(by_id.values()), edges, canvas


def seg_hits_rect(p1, p2, box: Box, pad: float = 0.0) -> bool:
    """轴对齐线段与矩形是否相交（矩形按 pad 向内收缩，避免贴边误报）。"""
    x1, y1 = p1
    x2, y2 = p2
    bx1, by1 = box.x + pad, box.y + pad
    bx2, by2 = box.x2 - pad, box.y2 - pad
    if bx1 >= bx2 or by1 >= by2:
        return False
    if abs(y1 - y2) < 1e-6:                      # 水平段
        if not (by1 < y1 < by2):
            return False
        lo, hi = min(x1, x2), max(x1, x2)
        return hi > bx1 and lo < bx2
    if abs(x1 - x2) < 1e-6:                      # 垂直段
        if not (bx1 < x1 < bx2):
            return False
        lo, hi = min(y1, y2), max(y1, y2)
        return hi > by1 and lo < by2
    # 斜段：按采样判（本项目的图全是正交折线，这里只作兜底）
    n = 60
    for i in range(n + 1):
        t = i / n
        px, py = x1 + (x2 - x1) * t, y1 + (y2 - y1) * t
        if bx1 < px < bx2 and by1 < py < by2:
            return True
    return False


def fmt_bbox(b: Box) -> str:
    return f"{b.id}({b.x:.0f},{b.y:.0f},{b.w:.0f}x{b.h:.0f})"


def check(path: str, verbose: bool = True) -> List[str]:
    boxes, edges, canvas = parse(path)
    errs: List[str] = []
    lanes = [b for b in boxes if b.kind == "lane"]
    nodes = [b for b in boxes if b.kind not in ("lane", "text")]

    # C1 画布
    cw, ch = canvas
    for b in boxes:
        if b.x < -0.5 or b.y < -0.5 or b.x2 > cw + 0.5 or b.y2 > ch + 0.5:
            errs.append(f"C1 {fmt_bbox(b)} 出画布 {cw:.0f}x{ch:.0f}")

    # C2 lane 归属
    if lanes:
        for b in nodes:
            if not any(l.x <= b.x and l.y <= b.y and b.x2 <= l.x2 and b.y2 <= l.y2
                       for l in lanes):
                errs.append(f"C2 {fmt_bbox(b)} 不属于任何 lane")

    # C3 重叠
    for i in range(len(nodes)):
        for j in range(i + 1, len(nodes)):
            a, b = nodes[i], nodes[j]
            if a.x < b.x2 and b.x < a.x2 and a.y < b.y2 and b.y < a.y2:
                errs.append(f"C3 {a.id} 与 {b.id} 重叠")

    # C4 边穿节点
    for e in edges:
        for k in range(len(e.pts) - 1):
            for b in nodes:
                if b.id in (e.src, e.dst):
                    continue
                if seg_hits_rect(e.pts[k], e.pts[k + 1], b, pad=1.0):
                    errs.append(f"C4 边 {e.src}->{e.dst} 段{k} 穿过 {b.id}")

    # C5 文本宽度
    for b in nodes:
        fs = 11.0
        usable = b.w - 20
        for ln in strip_html(b.text):
            if not ln:
                continue
            tw = text_width(ln, fs)
            if tw > usable + 0.5:
                errs.append(f"C5 {b.id} 行宽 {tw:.0f} > {usable:.0f}: {ln}")

    # C6 数学符号成对
    for b in boxes:
        txt = strip_html(b.text)
        joined = "\n".join(txt)
        if joined.count("$$") % 2:
            errs.append(f"C6 {b.id} $$ 不成对")
        no_dd = joined.replace("$$", "")
        if no_dd.count("$") % 2:
            errs.append(f"C6 {b.id} $ 不成对")

    if verbose:
        print(f"[{os.path.basename(path)}] 画布 {cw:.0f}x{ch:.0f} | 节点 {len(nodes)} | "
              f"lane {len(lanes)} | 边 {len(edges)}")
        if errs:
            for e in errs:
                print("  FAIL " + e)
        else:
            print("  OK  C1–C6 全部通过")
    return errs


# ---------------------------------------------------------------------------
# 负对照：故意造三种缺陷，校验器必须抓住；抓不住说明校验器本身失效
# ---------------------------------------------------------------------------


def self_test(src: str) -> int:
    base = os.path.splitext(src)[0]
    cases = []

    def is_box(c) -> bool:
        """只挑「真正的方框节点」：排除 lane 容器与 text 文本节点。

        2026-12-11 踩过：初版自检挑的是文档里第一个 vertex，也就是标题的
        text 节点 —— 它本来就不参与 C3/C5，于是三个负对照全报 MISSED，
        看起来像校验器失效，其实是被检对象选错了。
        """
        st = c.get("style", "")
        return c.get("vertex") == "1" and "container=1" not in st and not st.startswith("text;")

    # N1：把某个节点挪到与另一个节点重叠
    t1 = f"{base}.neg-overlap.drawio"
    tree = ET.parse(src)
    model = tree.getroot().find(".//mxGraphModel")
    verts = [c for c in model.findall(".//mxCell") if is_box(c)]
    if len(verts) >= 2:
        g0 = verts[0].find("mxGeometry")
        g1 = verts[1].find("mxGeometry")
        g1.set("x", g0.get("x"))
        g1.set("y", g0.get("y"))
    tree.write(t1, encoding="utf-8", xml_declaration=False)
    cases.append(("N1 两节点重叠", t1, "C3"))

    # N2：把节点宽度砍到一半（文字必然溢出）
    t2 = f"{base}.neg-narrow.drawio"
    tree = ET.parse(src)
    model = tree.getroot().find(".//mxGraphModel")
    for c in model.findall(".//mxCell"):
        if is_box(c):
            g = c.find("mxGeometry")
            g.set("width", str(float(g.get("width")) * 0.5))
            break
    tree.write(t2, encoding="utf-8", xml_declaration=False)
    cases.append(("N2 节点过窄", t2, "C5"))

    # N3：把一条边的折点挪进某个节点内部
    t3 = f"{base}.neg-cross.drawio"
    tree = ET.parse(src)
    model = tree.getroot().find(".//mxGraphModel")
    verts = {c.get("id"): c for c in model.findall(".//mxCell") if is_box(c)}
    for c in model.findall(".//mxCell"):
        if c.get("edge") == "1":
            arr = c.find(".//Array[@as='points']")
            if arr is None:
                g = c.find("mxGeometry")
                arr = ET.SubElement(g, "Array")
                arr.set("as", "points")
                ET.SubElement(arr, "mxPoint", x="0", y="0")
            pt = arr.findall("mxPoint")[0]
            victim = None
            for vid, v in verts.items():
                if vid not in (c.get("source"), c.get("target")):
                    victim = v
                    break
            if victim is not None:
                g = victim.find("mxGeometry")
                pt.set("x", str(float(g.get("x")) + float(g.get("width")) / 2))
                pt.set("y", str(float(g.get("y")) + float(g.get("height")) / 2))
                break
    tree.write(t3, encoding="utf-8", xml_declaration=False)
    cases.append(("N3 折点穿节点", t3, "C4"))

    rc = 0
    for name, path, expect in cases:
        errs = check(path, verbose=False)
        hit = any(e.startswith(expect) for e in errs)
        print(f"  负对照 {name}: {'CAUGHT' if hit else 'MISSED'}（期望 {expect}，实际 {len(errs)} 条）")
        if not hit:
            rc = 1
    for _, path, _ in cases:
        try:
            os.remove(path)
        except OSError:
            pass
    return rc


def main(argv: List[str]) -> int:
    if "--self-test" in argv:
        figs = [a for a in argv[1:] if a.endswith(".drawio")]
        if not figs:
            figs = [f for f in os.listdir(".") if f.endswith(".drawio")
                    and ".neg-" not in f]
        bad = 0
        for f in figs:
            print(f"== 自检负对照：{f} ==")
            bad |= self_test(f)
        print("自检结论：" + ("PASS（三个负对照全部被抓）" if not bad else "FAIL（校验器漏判）"))
        return bad

    files = [a for a in argv[1:] if a.endswith(".drawio")]
    if not files:
        files = sorted(f for f in os.listdir(".") if f.endswith(".drawio")
                       and ".neg-" not in f)
    total = 0
    for f in files:
        total += len(check(f))
    print(f"\n总计 FAIL {total} 条")
    return 0 if total == 0 else 1


if __name__ == "__main__":
    sys.exit(main(sys.argv))
