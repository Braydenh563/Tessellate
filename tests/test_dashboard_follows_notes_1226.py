"""A note written while the dashboard is up shows on it (free roam, 2026-12-26).

Ten notes saved with Alt+N from the dashboard left "0 of 3 done" and the empty first-day page until the next visit:
`refreshEntries` patched the list and told nobody. The functions run here as written, over stand-ins.
"""

from __future__ import annotations

from tests._js_run import JS, function, run

_STANDS = """
const calls = [];
let shape = "a", dashEditMode = false, focused = { matches: () => false };
const grid = { dataset: { shape: "a" }, contains: (el) => el === focused };
const document = { get activeElement() { return focused; } };
const dashLayout = () => ({}), dashGridShape = () => shape;
const renderDashboard = () => calls.push("whole page");
renderDashboard.filled = async () => grid;
const renderDashSubmessage = () => calls.push("line"), renderDashGlance = () => {}, renderDashMore = () => {};
const renderFirstStepsLazy = () => calls.push("steps");
const refreshDashWidgets = (_grid, only) => calls.push(["whole", "colours", "notes", "due"].filter((kind) => only({ [kind]: true })).join());
const wait = () => new Promise((done) => setTimeout(done, 340));
"""
_MOVED = function("dashboard-follow.js", "renderDashboard.moved")


def test_a_burst_of_saves_is_one_draw_of_what_reads_the_notes():
    said = run(_MOVED, _STANDS, "renderDashboard.moved(); renderDashboard.moved(); await wait(); return calls;")
    assert said == ["line", "steps", "whole,colours,notes"]


def test_the_first_note_draws_the_page_whole():
    assert run(_MOVED, _STANDS, "shape = 'b'; renderDashboard.moved(); await wait(); return calls;") == ["whole page"]


def test_a_box_being_typed_in_is_never_drawn_over():
    body = """
      let left = null;
      focused = { matches: () => true, addEventListener: (_name, fn) => (left = fn) };
      renderDashboard.moved(); await wait();
      const during = calls.length;
      focused = { matches: () => false }; left(); await wait();
      return [during, calls.length > 0];"""
    assert run(_MOVED, _STANDS, body) == [0, True]


def test_only_a_patched_list_on_the_open_dashboard_asks_for_it():
    source = (JS / "dashboard-activity.js").read_text(encoding="utf-8")
    hook = source[source.index('appState.subscribe("notes"') :]
    stands = """
      let told, entriesComplete = false, count = 0;
      const appState = { subscribe: (_slice, fn) => (told = fn) };
      const document = { body: { dataset: { tab: "dashboard" } } };
      const renderDashboard = { moved: () => (count += 1) };
      const lazyScript = () => ({ then: (go) => go(true) });"""
    body = """
      told(); const loading = count;
      entriesComplete = true; told(); const patched = count;
      document.body.dataset.tab = "notes"; told();
      return [loading, patched, count];"""
    assert run(hook, stands, body) == [0, 1, 1]
