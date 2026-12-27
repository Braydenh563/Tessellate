"""Source text: a placeholder's sheen is moved, never repainted (L-graph-8550).

As a `background-position` it painted its box again every frame. The Graph's placeholder is the size of the page, so
at 1920 with 3,000 notes each frame took 107 ms to raster and the map stuttered in: 143 frames in 6 s, p95 133 ms;
moved by `transform`, 333 frames, p95 17 to 33 ms (requestAnimationFrame gaps from `switchTab("graph")`, Chromium
without a GPU)."""

from __future__ import annotations

import re
import subprocess
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
JS = ROOT / "frontend" / "js"
CSS = ROOT / "frontend" / "css"


def test_no_skeleton_animates_a_property_that_paints() -> None:
    css = re.sub(r"/\*.*?\*/", "", "\n".join(p.read_text(encoding="utf-8") for p in sorted(CSS.glob("*.css"))), flags=re.S)
    frames = dict(re.findall(r"@keyframes\s+([\w-]+)\s*\{((?:[^{}]*\{[^{}]*\})*)\s*\}", css))
    used = set()
    for selector, body in re.findall(r"([^{};]+)\{([^{}]*)\}", css):
        if ".skeleton" in selector:
            for value in re.findall(r"animation:\s*([^;]+)", body):
                used |= {name for name in frames if re.search(rf"(?<![\w-]){name}(?![\w-])", value)}
    assert {"skeleton-sweep", "ui-fade"} <= used
    for name in used:
        moved = set(re.findall(r"([\w-]+)\s*:", frames[name]))
        assert moved <= {"transform", "opacity"}, f"@keyframes {name} paints the whole box every frame: {sorted(moved)}"


def test_every_skeleton_is_made_with_its_sheen() -> None:
    made = [p.name for p in sorted(JS.glob("*.js")) if re.search(r"className = [\"'`](?:[^\"'`]* )?skeleton[ \"'`]", p.read_text(encoding="utf-8"))]
    assert made == ["navigation-tabs.js"], "use skeletonBox(tag): a box made by hand stands still"
    source = (JS / "navigation-tabs.js").read_text(encoding="utf-8")
    helper = re.search(r"^function skeletonBox\(tag\) \{.*?^\}", source, re.M | re.S).group(0)
    code = """class El { constructor(tag) { this.tag = tag; this.kids = []; } setAttribute(k, v) { this[k] = v; } appendChild(e) { this.kids.push(e); return e; } }
const document = { createElement: (tag) => new El(tag) };
""" + helper + """
const el = skeletonBox("li"); console.log([el.tag, el.className, el["aria-hidden"], el.kids.map((k) => k.className)].join());"""
    run = subprocess.run(["node", "-e", code], capture_output=True, text=True, timeout=60)
    assert run.stdout.strip() == "li,skeleton,true,skeleton-sheen", run.stderr
