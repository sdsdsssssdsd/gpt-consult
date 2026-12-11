# -*- coding: utf-8 -*-
"""G3/G4 figure gate: each SVG must have a same-stem PNG and a README entry,
and the answer body must reference the PNG rather than the SVG.

Usage: python check_figures.py --answer <answer-dir> [--require] [--json]
Exit: 0 PASS; 1 FAIL; 2 BLOCKED.
"""
import argparse
import json
import pathlib
import re
import sys

try:
    sys.stdout.reconfigure(encoding="utf-8")
    sys.stderr.reconfigure(encoding="utf-8")
except Exception:
    pass

HERE = pathlib.Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
from gate_common import PASS, FAIL, BLOCKED, emit, check


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--answer", required=True)
    ap.add_argument("--body", default="", help="explicit body file (relative to --answer); "
                                              "needed when the directory holds several .md files")
    ap.add_argument("--require", action="store_true")
    ap.add_argument("--json", action="store_true")
    a = ap.parse_args(argv)
    d = pathlib.Path(a.answer)
    if not d.exists():
        return emit({"gate": "G3", "nextState": "EXTRACT_VERIFIED", "checks": [check("ANSWER_DIR", False, "ANSWER_MISSING")]}, BLOCKED, a.json)
    assets = d / "assets"
    svgs = sorted(assets.glob("*.svg")) if assets.exists() else []
    checks = []
    if not svgs:
        checks.append(check("FIGURES_PRESENT", not a.require, "FIGURES_MISSING"))
    # 多 md 共存的目录（成品旁边还有别的文档）里 sorted(...)[0] 会取错正文；
    # 允许 --body 显式指定，免得为了"过闸"去挪别人的文件。
    if a.body:
        bp = pathlib.Path(a.body)
        if not bp.is_absolute():
            bp = d / bp
        body = bp.read_text(encoding="utf-8", errors="replace") if bp.exists() else ""
    else:
        bodies = sorted(d.glob("*.md")) + sorted(d.glob("**/*.md"))
        bodies = [x for x in bodies if x.name.lower() != "readme.md" and "assets" not in x.parts]
        body = bodies[0].read_text(encoding="utf-8", errors="replace") if bodies else ""
    readme = (assets / "README.md") if (assets / "README.md").exists() else (d / "README.md")
    readme_text = readme.read_text(encoding="utf-8", errors="replace") if readme.exists() else ""
    for svg in svgs:
        png = svg.with_suffix(".png")
        checks.append(check("PNG_PAIR:" + svg.name, png.exists() and png.read_bytes()[:8] == b"\x89PNG\r\n\x1a\n", "FIGURE_PNG_MISSING", [str(png)]))
        st = svg.read_text(encoding="utf-8", errors="replace")
        checks.append(check("SVG_ROOT:" + svg.name, "<svg" in st, "FIGURE_SVG_INVALID"))
        checks.append(check("SVG_NO_EXTERNAL:" + svg.name, not re.search(r"(?:href|xlink:href)\s*=\s*[\"']https?://", st, re.I), "FIGURE_EXTERNAL_LINK"))
        checks.append(check("README_ENTRY:" + svg.name, svg.stem in readme_text, "FIGURE_README_MISSING"))
        checks.append(check("BODY_REF:" + svg.name, ("assets/" + png.name) in body, "FIGURE_BODY_REF_MISSING"))
    # was: scan the whole body for "X:\" — that flags the source answer *quoting* a local
    # path (a prompt that tells the agent to run node "E:\py\x.js"), which is content, not
    # a broken reference. Only link/image TARGETS must stay relative.
    targets = re.findall(r"!?\[[^\]]*\]\(\s*<?([^)\s>]+)", body)
    targets += re.findall(r"<(?:img|a)\b[^>]*?(?:src|href)\s*=\s*[\"']([^\"']+)", body, re.I)
    absolute = [t for t in targets if re.match(r"(?i)^(?:[a-z]:[\\/]|file://|/mnt/[a-z]/)", t)]
    checks.append(check("NO_ABSOLUTE_PATH", not absolute, "BODY_ABSOLUTE_PATH", absolute[:5]))
    bad = [c for c in checks if c["status"] != "PASS"]
    code = PASS if not bad else FAIL
    if any(c.get("code") == "FIGURES_MISSING" for c in bad):
        code = BLOCKED
    return emit({"gate": "G3", "nextState": "ARCHIVED" if code == PASS else "EXTRACT_VERIFIED", "checks": checks}, code, a.json)


if __name__ == "__main__":
    sys.exit(main())
