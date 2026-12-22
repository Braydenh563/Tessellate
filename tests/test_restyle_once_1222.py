"""The owner's Windows log, 2026-12-22: "after the handlers" 100 to 450 ms on a tab, a Settings nav button.

Traced at 1280x752, 2x, 4x CPU: one Settings press restyled its 500-element pane three times, because each box the
shared observer watched reported 0 by 0 as its pane was put away, so its job wrote zeros, and wrote the real sizes back
when it was next shown, as custom properties the whole pane inherits. And a tab scrolled earlier was put back at its top
on arrival, which laid the arriving page out inside the press (256 ms over 8 presses, 20 after). Run in node.
"""

from __future__ import annotations

import json
import shutil
import subprocess

import pytest

from tests._app_js import frontend_text

needs_node = pytest.mark.skipif(shutil.which("node") is None, reason="node is not installed")


def _run(src: str) -> dict:
    done = subprocess.run(["node", "-e", src], capture_output=True, text=True, timeout=30)
    assert done.returncode == 0, done.stderr
    return json.loads(done.stdout)


def _phase() -> str:
    prefs = frontend_text("prefs.js")
    start = prefs.index("function afterFrames(")
    return prefs[start : prefs.index("\n})();\n", prefs.index("function observeSize(")) + 6]


@needs_node
def test_a_box_put_away_with_its_surface_runs_no_job_until_it_is_shown():
    out = _run(
        "globalThis.requestAnimationFrame = () => 0; globalThis.window = { addEventListener() {} }; let report;"
        "globalThis.ResizeObserver = class { constructor(cb) { report = cb; } observe() {} unobserve() {} };"
        f"const {{ observeSize }} = new Function({json.dumps(_phase())} + '; return {{ observeSize }};')();"
        """
        const ran = []; let away = false;
        const box = { closest: (q) => { if (!q.includes(".tab-page.hidden") || !q.includes(".settings-section.hidden")) throw q; return away ? {} : null; } };
        observeSize(box, { read: (e) => e[0].contentRect.width, write: (w) => ran.push(w) });
        const say = (width, height) => report([{ target: box, contentRect: { width, height } }]);
        say(300, 20);
        away = true; say(0, 0); const hidden = ran.length;
        away = false; say(300, 20); const shown = ran.length;
        say(0, 0); // folded away inside a surface that still shows: its job hears of it
        console.log(JSON.stringify({ hidden, shown, ran }));"""
    )
    assert out == {"hidden": 1, "shown": 2, "ran": [300, 300, 0]}


@needs_node
def test_a_measured_size_is_written_only_when_it_changed():
    out = _run(
        "globalThis.requestAnimationFrame = () => 0; globalThis.window = { addEventListener() {} };"
        f"const {{ observeSize }} = new Function({json.dumps(_phase())} + '; return {{ observeSize }};')();"
        """
        const held = {}; let writes = 0;
        const el = { style: { getPropertyValue: (n) => held[n] || "", setProperty: (n, v) => { writes += 1; held[n] = v; } } };
        observeSize.vars(el, { "--a": "3px", "--b": "0px" });
        observeSize.vars(el, { "--a": "3px", "--b": "0px" });
        const same = writes;
        observeSize.vars(el, { "--a": "4px", "--b": "0px" });
        console.log(JSON.stringify({ same, writes, held }));"""
    )
    assert out == {"same": 2, "writes": 3, "held": {"--a": "4px", "--b": "0px"}}


def test_the_wide_boxes_write_their_measured_sizes_that_way():
    assert 'observeSize.vars(box, { "--pane-dock-h"' in frontend_text("settings-controls-panes.js")
    assert frontend_text("whiteboard-pan.js").count("observeSize.vars(wbPanelMetricsRoot") == 2
    #: A window resize lands here too, with the same 0 each time.
    assert 'if (root.style.getPropertyValue("--keyboard-inset") !== `${inset}px`)' in frontend_text("phone-shell.js")


@needs_node
def test_a_scrolled_page_goes_to_its_top_as_it_is_left():
    js = frontend_text("navigation.js")
    start = js.index("revealTab.scrolled = new WeakSet();")
    src = js[start : js.index("\n};\n", js.index("revealTab.toTop = ")) + 4]
    out = _run(
        """
        class Element { constructor(id) { this.id = id; this.scrollTop = 0; this.classList = { contains: () => true }; }
          scrollTo({ top }) { calls.push(this.id); this.scrollTop = top; } }
        const calls = []; let on; const document = { addEventListener: (type, fn) => { on = (t) => fn({ target: t }); } };
        let page; const scrollingPage = () => page; function revealTab(next) { revealTab.toTop(); page = next; revealTab.toTop(); }
        """
        + src
        + """
        const a = new Element("a"), b = new Element("b"); page = a;
        revealTab(b); revealTab(a); const still = calls.length;
        a.scrollTop = 400; on(a); revealTab(b); const left = calls.slice();
        on(a); // the reset's own event, once the page is away
        revealTab(a); const back = calls.length;
        a.scrollTop = 90; on(a); revealTab(a); // the tab pressed again while it shows
        console.log(JSON.stringify({ still, left, back, top: a.scrollTop, calls }));"""
    )
    assert out == {"still": 0, "left": ["a"], "back": 1, "top": 0, "calls": ["a", "a"]}


def test_the_arrows_of_a_scrolling_row_read_nothing_after_a_write():
    row = frontend_text("scroll-row.js")
    assert "const [top, left, width] = at ||" in row
    assert row.index("const [top, left, width]") < row.index("start.hidden =")
    fade = frontend_text("shell-reminders.js")
    assert "scrollRowArrows(bar, hidden > 1, seen.at)" in fade
