"""Source text plus node: the ink files are their own bundle, fetched on first need, and the first stroke is not lost.

L-whiteboard-145 (owner, 2026-12-21: "split it, ink and the library panel load only when used"). The smoothed pen, the
shape clean-up and the replay (`whiteboard-ink-*.js`, 55 KB gzip with the files they shared a bundle with) left the
`boards` bundle for `boardInk`. Every reader of `wbFmtState.inkMore` is optional-chained, so a board paints without
them; `wbInkWarm` fetches them on a drawing tool, at a stroke's end and for the first ink or hollow-ended line a
render meets. A stroke begun before they arrived waits for them at its end and is smoothed whole."""

from __future__ import annotations

import json
import re
import shutil
import subprocess

import pytest

from tests._app_js import frontend_text
from tests import test_lazy_bundle_calls as bundles

INK = ["whiteboard-ink-more.js", "whiteboard-ink-recognise.js", "whiteboard-ink-replay.js"]


def _node(script: str):
    node = shutil.which("node")
    if not node:
        pytest.skip("node is not installed")
    return json.loads(subprocess.run([node, "-e", script], capture_output=True, text=True, timeout=30, check=True).stdout)


def test_ink_is_its_own_bundle_and_not_in_boards():
    lazy = bundles._lazy_files()
    assert lazy["boardInk"][-3:] == INK and lazy["boardInk"][: len(lazy["boards"])] == lazy["boards"], "the board files first: its own call into them is then nothing to fetch"
    assert not set(INK) & set(lazy["boards"]), "a file in both bundles is fetched twice"
    entries = frontend_text("lazy-entries.js")
    assert "perfect-freehand.min.js" in entries[entries.index("boardInk: [") :][:600] and "perfect-freehand" not in entries[entries.index("boards: ["):entries.index("boardInk: [")]


def _caps_helper():
    src = frontend_text("whiteboard-caps.js")
    start = src.index("const wbInk = ")
    return src[start : src.index("function wbShaftEnd", start)]


def _hollow():
    src = frontend_text("whiteboard-caps.js")
    a = src.index("const WB_HOLLOW_INSET")
    return src[a : src.index("}\n", src.index("function wbHollowInset(")) + 2]


def test_a_render_asks_for_ink_only_for_ink_or_a_hollow_end_and_redraws_once():
    out = _node(
        _hollow()
        + "const wbFmtState = {}; const calls = []; let draws = 0;\n"
        + "const ensureModule = (n) => { calls.push(n); return Promise.resolve(true); };\n"
        + "const renderWhiteboard = () => { draws++; };\n"
        + _caps_helper()
        + """
        wbInkNeeded({ d: 'M 0 0', color: '#000' });
        wbInkNeeded({ d: 'M 0 0', endCap: 'arrow' });
        const plain = calls.length;
        wbInkNeeded({ d: 'M 0 0', ink: 1 });
        wbInkNeeded({ d: 'M 0 0', endCap: 'diamond' });
        setTimeout(() => { wbFmtState.inkMore = {}; wbInkNeeded({ ink: 1 }); console.log(JSON.stringify({ plain, calls, draws })); }, 5);
        """
    )
    assert out == {"plain": 0, "calls": ["boardInk", "boardInk"], "draws": 1}, out


def test_the_first_stroke_waits_for_the_bundle_and_is_smoothed_not_lost():
    src = frontend_text("whiteboard-strokes.js")
    helpers = src[src.index("function wbInkAdopt(") : src.index("function wbInitStrokes(")]
    up = src[src.index('wbInstances.on("pointerup"') :]
    finish = src[src.index("async function wbInkFinish(") : src.index("function wbInitStrokes(")]
    assert "wbInkFinish(wbPen" in up and up.index("wbInkFinish(wbPen") < up.index('getAttribute("d")'), "the stroke's end runs before it is saved"
    assert finish.index("wbInkSettle(wbPen)") < finish.index("wbInkLiveD(true)"), "the wait comes before the stroke's outline is settled"
    out = _node(
        "const WB_HIGHLIGHTER_ALPHA = 0.4; const wbFmtState = {}; const window = { currentTool: 'draw', currentDashStyle: 'solid', currentStrokeColor: '#111' };\n"
        "const wbPen = { path: {} }; let live = 0; let asked = 0;\n"
        "const wbInkWarm = () => { asked++; return new Promise((go) => setTimeout(() => { wbFmtState.inkMore = { takesInk: () => true, liveStyle: () => { live++; } }; go(true); }, 5)); };\n"
        + helpers
        + """
        (async () => {
          wbInkBegin(wbPen, { pointerType: 'pen' });
          const during = { ink: Boolean(wbPen.path.__ink), late: wbPen.inkLate, asked };
          const kept = await wbInkSettle(wbPen);
          const gone = { path: null, inkLate: true };
          console.log(JSON.stringify({ during, kept, after: wbPen.path.__ink, live, abandoned: await wbInkSettle(gone) }));
        })();
        """
    )
    assert out == {"during": {"ink": False, "late": True, "asked": 1}, "kept": True, "after": {"pointer": "pen"}, "live": 1, "abandoned": False}, out


def test_every_ink_reader_outside_the_bundle_is_optional_chained():
    #: A command's `run` is behind its `needs` gate (`inkReplay?.strokes()`), which is false while the bundle is absent.
    bad = []
    for f in bundles._lazy_files()["boards"]:
        if not f.endswith(".js"):
            continue
        for i, line in enumerate(frontend_text(f.rsplit("/", 1)[-1]).splitlines(), 1):
            if re.search(r"wbFmtState\.ink(More|Replay|Recognise)\.", line) and "run:" not in line and "inkReplay.exportGif" not in line and "inkMore.liveStyle" not in line and "inkMore.outline" not in line and "inkMore.keepPoints" not in line:
                bad.append(f"{f}:{i}")
    assert not bad, "an ink call that would throw while the bundle is absent: " + ", ".join(bad)
