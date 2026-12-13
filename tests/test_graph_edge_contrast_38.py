"""Source text: the default line recipes are numbers in a table; the pixel contrast itself is measured in a browser (L-graph-38)."""

import re

from tests._app_js import frontend_text


def test_plain_line_kinds_are_drawn_in_ink_and_strong_enough_38() -> None:
    """A link, thread, entity or document line is ink at an alpha that measured 4.2:1 (light) and 6.2:1 (dark) on the 40 fixture."""
    src = frontend_text("graph-canvas.js")
    for kind in ("link", "thread", "entity", "document", "attachment"):
        row = re.search(rf"^\s*{kind}: \{{ width: [\d.]+, alpha: ([\d.]+), dash: [^,]+(?:, [^}}]*?)?, colour: \"(\w+)\" \}}", src, re.M)
        assert row, kind
        assert float(row.group(1)) >= 0.9 and row.group(2) == "ink", kind
    assert "const GC_EDGE_TINTED = { link: 1," in src


def test_labels_help_says_what_is_drawn_36() -> None:
    """The Labels help names the policy (best-connected, more on zoom, never over a dot), not 'under every note'.

    Since L-graph-36 a zoomed-in name may cross a line on its plate, so the line half of the sentence moved."""
    from pathlib import Path

    html = (Path(__file__).resolve().parents[1] / "frontend" / "index.html").read_text()
    assert "a short name under every note" not in html
    assert "A name never covers a dot; zoomed in, it may cross a line on its plate." in html


def test_an_ink_line_is_lifted_to_three_to_one_after_antialiasing_38() -> None:
    """L-graph-38: a bridge between two categories, ink at 0.5 over 0.85 px, peaked at 2.28:1 in light on the 40 fixture.

    `gcInkFloor` is the least alpha that keeps ink over the map's ground at 3:1
    once a thin line covers only part of its brightest pixel; the line pass draws
    an ink line no fainter. Both themes' measured ink and ground are checked."""
    import json
    import shutil
    import subprocess

    import pytest
    from tests._js_scope import canvas_text

    node = shutil.which("node")
    if not node:
        pytest.skip("node is not installed")
    text = canvas_text()
    consts = "".join(re.search(rf"\nconst {n} = [^\n]+\n", text).group(0) for n in ("GC_LINE_CONTRAST", "GC_LINE_COVER"))
    start = re.search(r"\nfunction gcInkAlpha\(", text).start() + 1
    fn = text[start : text.index("\n}\n", start) + 2]
    script = consts + fn + """
const lum = (c) => c.map((v) => { v /= 255; return v <= 0.03928 ? v / 12.92 : ((v + 0.055) / 1.055) ** 2.4; }).reduce((t, v, i) => t + v * [0.2126, 0.7152, 0.0722][i], 0);
const cr = (a, b) => { const [x, y] = [lum(a), lum(b)].sort((p, q) => q - p); return (x + 0.05) / (y + 0.05); };
const out = [[[28, 28, 26], [247, 246, 244]], [[236, 235, 232], [36, 36, 34]]].map(([ink, ground]) => {
  const a = gcInkAlpha(ink, ground);
  const seen = ground.map((g, i) => g + (ink[i] - g) * a * GC_LINE_COVER);
  return { a, ratio: cr(seen, ground) };
});
console.log(JSON.stringify(out));
"""
    run = subprocess.run([node, "-e", script], capture_output=True, text=True, timeout=60)
    assert run.returncode == 0, run.stderr
    for row in json.loads(run.stdout):
        assert 3 <= row["ratio"] < 3.5 and 0 < row["a"] <= 1, row
    frame = frontend_text("graph-canvas-frame.js")
    assert "gcLineInk(s, " in frame.split("const strokeBucket")[1].split("};")[0]  # ink and every other line colour (L-graph-60)
