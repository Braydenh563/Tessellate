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


def _body(name: str, start: str) -> str:
    """One function of a file, to the brace at its own indent."""
    text = frontend_text(name)
    at = text.index(start)
    indent = text[text.rfind("\n", 0, at) + 1 : at]
    end = f"\n{indent}}}\n"
    return text[at : text.index(end, at) + len(end)]


@needs_node
def test_skeletons_are_sized_in_the_frames_read_phase_not_in_the_press():
    out = _run(
        """
        let reads = 0; const jobs = [];
        const resizeNextFrame = (job) => jobs.push(job); const prefs = { json: () => ({ list: [2, 40, 100] }) };
        const document = { createElement: () => ({ style: {}, setAttribute() {}, isConnected: true,
          getBoundingClientRect() { reads += 1; return { top: 0, bottom: 80 }; } }) };
        const skeletonRemember = { at: (el) => el.id }; const pageArrives = { over: () => null }; const activeSpaceId = () => "all"; const setTimeout = () => {};
        const kids = []; const list = { id: "list", children: kids, setAttribute() {}, appendChild: (el) => kids.push(el) };
        """
        + _body("notes-list-view.js", "function showSkeletons(")
        + """
        showSkeletons(list); const inPress = reads;
        for (const job of jobs) job.write(job.read());
        const sized = kids.map((el) => el.style.height);
        for (const el of kids) el.isConnected = false; // the answer beat the frame
        for (const job of jobs) job.write(job.read());
        console.log(JSON.stringify({ inPress, sized, after: kids.map((el) => el.style.height) }));"""
    )
    assert out == {"inPress": 0, "sized": ["50px", "50px"], "after": ["50px", "50px"]}


def test_a_later_visit_to_account_keeps_its_facts_until_the_answer():
    body = _body("settings-controls-panes.js", "async function renderAccount(")
    assert "replaceChildren" not in body[: body.index("await ")]
    assert "facts.replaceChildren(...rows.map(" in body


def test_only_a_panel_docked_to_a_side_is_measured_for_the_push():
    body = _body("panel-movable.js", "function panelPushSync(")
    assert body.index('st?.dock !== "left"') < body.index("panelShown(el)")


def test_a_shorter_window_changes_the_density_alone():
    text = frontend_text("settings.js")
    job = text[text.index('DENSITY_SHORT.addEventListener("change"') :][:420]
    assert "dataset.density = effectiveDensity()" in job and "applyDashDensity(dashDensity(), { persist: false })" in job
    assert "applyAppearance()" not in job  # it built the dashboard's art and the graph's colours again


def test_the_timeline_table_counts_its_columns_only_for_an_open_row():
    body = _body("timeline-scrubber.js", "function syncTimelineDetailSpans(")
    assert "cells.length ? timelineTableColumnCount() : 0" in body


PANEL_CHORD = 'document.addEventListener("keydown", (event) => {\n  if (typeof docCmView === "undefined" || !docCmView || !["Ctrl+J"'


@needs_node
def test_a_key_pressed_before_the_editors_own_file_has_come_is_passed_over():
    """`docCmView` is declared by a later part of the bundle: a key between the two threw "docCmView is not defined"."""
    js = frontend_text("documents-code-run.js")
    start = js.index(PANEL_CHORD)
    out = _run(
        """
        let press; const DOC_PANEL_TABS = [];
        const document = { addEventListener: (type, fn) => { press = fn; } }, matchesShortcut = () => true;
        """
        + js[start : js.index("}, true);", start) + 9]
        + """
        console.log(JSON.stringify({ said: String(press({ key: "j" })) }));"""
    )
    assert out == {"said": "undefined"}


@needs_node
def test_a_key_that_is_no_panel_chord_reads_no_box():
    js = frontend_text("documents-code-run.js")
    start = js.index(PANEL_CHORD)
    out = _run(
        """
        let reads = 0, ran = 0, press; const DOC_PANEL_TABS = [{ keys: "none" }, { keys: "Ctrl+Shift+M" }];
        const docCmView = { dom: { getClientRects() { reads += 1; return [1]; }, contains: () => false } };
        const document = { addEventListener: (type, fn) => { press = (keys) => fn({ keys, preventDefault() {}, stopImmediatePropagation() {} }); }, querySelectorAll: () => [] };
        const matchesShortcut = (event, keys) => event.keys === keys, docPanelChord = () => { ran += 1; return true; };
        """
        + js[start : js.index("}, true);", start) + 9]
        + """
        for (const key of ["a", "none", "Escape", "Ctrl+K"]) press(key);
        const plain = reads; press("Ctrl+J"); press("Ctrl+Shift+M");
        console.log(JSON.stringify({ plain, reads, ran }));"""
    )
    assert out == {"plain": 0, "reads": 2, "ran": 2}
