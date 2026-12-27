"""Source text: each pane being its own surface and a closed window parking them is frontend JS and markup that pytest cannot run.

L675 and L676: each Settings pane is a surface of its own, and a closed window parks them.

The window's body was one surface: the first open (or the first `$` of any of its
784 ids) put all 21 panes in the page, 5,000 to 7,000 elements, and the ~240
listeners of settings-controls.js each asked `$` for their control, so loading
that file built all of it. Now each `<section class="settings-section">` holds
its own `<template data-surface="settings-<pane>">`, nested under the window's
surface (`data-nests`); a listener waits for its pane (`SURFACES.wire`); a
visit builds the one pane; a search builds them all (their text is what it
reads). Closing the window parks every built pane: its nodes move into a
fragment with their listeners and what was typed in them, and the next visit
moves the same nodes back. The numbers are in CHANGELOG.md.
"""

from __future__ import annotations

from tests._app_js import raw_with_pieces

import json
import re
import shutil
import subprocess
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
JS = ROOT / "frontend" / "js"
INDEX = (ROOT / "frontend" / "index.html").read_text(encoding="utf-8")
BODY_JS = (JS / "settings-body.js").read_text(encoding="utf-8")
CONTROLS = raw_with_pieces("settings-controls.js")
SETTINGS = (JS / "settings.js").read_text(encoding="utf-8")
needs_node = pytest.mark.skipif(not shutil.which("node"), reason="needs node")


def _sections() -> list[str]:
    return re.findall(r'<section class="settings-section[^"]*"[^>]*\bid="(settings-[\w-]+)"', INDEX)


def test_every_pane_holds_its_own_template_named_after_it():
    sections = _sections()
    assert len(sections) == 21, sections  # 22 until three panes became What it knows about you (L-ui-modernisation-2868)
    for name in sections:
        start = INDEX.index(f'id="{name}"')
        head = INDEX[start : INDEX.index("\n", INDEX.index("\n", start) + 1)]
        assert f'<template data-surface="{name}">' in head, f"{name} does not open with its own template"


def test_the_window_names_every_pane_as_nested_and_the_code_knows_the_same_list():
    nests = re.search(r'data-surface="settings"\s+data-nests="([^"]+)"', INDEX)
    assert nests, "the window's surface no longer pre-registers its panes"
    assert nests.group(1).split() == _sections()
    listed = re.search(r"const SETTINGS_SECTIONS = \[([^\]]+)\]", SETTINGS)
    assert listed, "SETTINGS_SECTIONS moved"
    #: The nav's order, not the page's: the same panes either way.
    assert sorted(f"settings-{n}" for n in re.findall(r'"([\w-]+)"', listed.group(1))) == sorted(_sections())


def test_no_listener_in_settings_controls_asks_for_its_control_at_load():
    # Each `$("id").addEventListener` at the file's top level built the pane holding it,
    # and the file's ~240 of them built all 21 when it loaded with the first open.
    asks = re.findall(r'^  \$\(\s*"[\w-]+"\s*\)\??\.addEventListener\(', CONTROLS, re.M)
    assert not asks, f"{len(asks)} listeners build their pane at load; use wire(id): {asks[:3]}"
    assert len(re.findall(r'^  wire\("[\w-]+"\)\.addEventListener\(', CONTROLS, re.M)) > 200


def test_a_visit_builds_its_pane_and_a_search_builds_every_pane():
    show = SETTINGS[SETTINGS.index("function showSettingsSection(") :]
    assert "surfaceBuild(`settings-${name}`)" in show[:400], "a visit no longer builds its own pane first"
    search = (JS / "settings-pane-tools.js").read_text(encoding="utf-8")
    search = search[search.index("function filterSettings(") :]
    search = search[: search.index("\n  }\n")]
    assert "for (const name of SETTINGS_SECTIONS) surfaceBuild(`settings-${name}`)" in search


def test_closing_parks_the_panes_and_the_close_button_goes_through_the_wrapper():
    # The button bound the first `closeSettingsModal` at load, so a wrapper added by the
    # lazy file never ran from it: every way out must call the name, not hold the function.
    assert '$("settings-close").addEventListener("click", closeSettingsModal)' not in SETTINGS
    wrapper = CONTROLS[CONTROLS.index("function closeSettingsModalEndingPreview(") :][:700]
    assert "SURFACES.park(`settings-${left.shift()}`)" in wrapper
    assert 'classList.contains("hidden")' in wrapper, "a window opened again before the park must keep its panes"


def test_closed_panes_stay_five_minutes_so_a_reopen_reuses_them():
    # L-general-498: parked 600 ms after the close, every reopen rebuilt 3,180 nodes (737 to 807 ms at 4x CPU).
    wrapper = CONTROLS[CONTROLS.index("function closeSettingsModalEndingPreview(") :][:900]
    assert "clearTimeout(settingsControlState.parkTimer)" in wrapper, "one timer, restarted by each close"
    assert "}, 300000);" in wrapper
    assert "}, 600);" not in wrapper


@pytest.mark.skipif(shutil.which("node") is None, reason="node is not installed")
def test_the_panes_park_one_a_task_and_stop_when_settings_opens():
    # The owner's lag log, 2026-12-22: the park of every pane was one timer of 90 to 108 ms, over the Graph or the Library.
    start = CONTROLS.index("closeSettingsModal = function closeSettingsModalEndingPreview(")
    code = (
        """
let closeSettingsModal; const close = () => {}; const parked = []; const timers = []; let open = false;
const windowRows = {}; const SETTINGS_SECTIONS = ["a", "b", "c", "d"]; const settingsControlState = {};
const SURFACES = { park: (name) => parked.push(name) };
const windowRows = {};  // the lists' window: closing Settings wakes it
const $ = () => ({ classList: { contains: () => !open } });
const clearTimeout = (id) => { if (timers[id - 1]) timers[id - 1] = null; };
const setTimeout = (fn) => timers.push(fn);
const run = () => { const at = timers.findIndex(Boolean); const fn = timers[at]; if (!fn) return 0; timers[at] = null; const had = parked.length; fn(); return parked.length - had; };
"""
        + CONTROLS[start : CONTROLS.index("\n    };\n", start) + 7]
        + """
closeSettingsModal();
const first = [run(), run()];
open = true;
const opened = run();
open = false; closeSettingsModal(); closeSettingsModal();
const again = [run(), run(), run(), run(), run(), run()];
console.log(JSON.stringify({ first, opened, again, parked: parked.slice(2).join("") }));
"""
    )
    run = subprocess.run(["node", "-e", code], capture_output=True, text=True, timeout=30)
    assert run.returncode == 0, run.stderr[-1500:]
    assert json.loads(run.stdout) == {
        "first": [1, 1],
        "opened": 0,
        "again": [1, 1, 1, 1, 0, 0],
        "parked": "settings-asettings-bsettings-csettings-d",
    }


def test_the_search_index_reading_stops_when_the_window_is_closed():
    # L-general-152: a queued idle slot of `settingRowsWarm` rebuilt all 21 panes after the close parked them.
    find = (JS / "settings-find.js").read_text(encoding="utf-8")
    body = find[find.index("function settingRowsWarm() {") :][:1800]
    assert 'getElementById("settings-modal")?.classList.contains("hidden")) return' in body
    assert body.index('"settings-modal"') < body.index("surfaceBuild(")


#: The least of a DOM that the surface code touches: nodes that move, fragments that
#: answer getElementById, templates that hold a fragment.
FAKE_DOM = r"""
class Node {
  constructor(id) { this.id = id; this.kids = []; this.parentNode = null; this.listeners = []; this.dataset = {}; }
  get childNodes() { return [...this.kids]; }
  get isConnected() { let n = this; while (n.parentNode) n = n.parentNode; return n === root; }
  append(...nodes) { for (const n of nodes) { const list = n.isFrag ? n.childNodes : [n]; for (const k of list) { if (k.parentNode) k.parentNode.kids.splice(k.parentNode.kids.indexOf(k), 1); k.parentNode = this; this.kids.push(k); } } }
  replaceWith(frag) { const p = this.parentNode; const at = p.kids.indexOf(this); p.kids.splice(at, 1); this.parentNode = null; const moved = frag.childNodes; for (const k of moved) { frag.kids.splice(frag.kids.indexOf(k), 1); k.parentNode = p; } p.kids.splice(at, 0, ...moved); }
  getElementById(id) { for (const k of this.kids) { if (k.id === id) return k; const deep = k.getElementById(id); if (deep) return deep; } return null; }
  walk(out = []) { for (const k of this.kids) { out.push(k); k.walk(out); } return out; }
  addEventListener(...args) { this.listeners.push(args[0]); }
}
class Frag extends Node { constructor() { super(null); this.isFrag = true; } }
const root = new Node("root");
const tpls = [];
for (const pane of ["settings-a", "settings-b"]) {
  const section = new Node(pane);
  const tpl = new Node(null);
  tpl.dataset.surface = pane;
  tpl.content = new Frag();
  tpl.content.append(new Node(pane + "-field"));
  section.append(tpl);
  root.append(section);
  tpls.push(tpl);
}
const document = {
  getElementById: (id) => root.getElementById(id),
  querySelectorAll: () => tpls,
  createDocumentFragment: () => new Frag(),
  createElement: () => Object.assign(new Node(null), { content: new Frag(), dataset: {} }),
};
const window = {};
const setTimeout = () => 0;
"""


@needs_node
def test_a_listener_waits_for_its_pane_and_a_parked_pane_comes_back_with_the_same_nodes():
    script = "\n".join(
        [
            FAKE_DOM,
            BODY_JS,
            """
            const out = {};
            const ran = [];
            const once = () => ran.push("once");
            SURFACES.wire("settings-a-field", "click", () => {});
            out.waits = document.getElementById("settings-a-field") === null && !SURFACES.get("settings-b").done;
            onSurface("settings-a", once);
            onSurface("settings-a", once);
            surfaceBuild("settings-a");
            const field = document.getElementById("settings-a-field");
            out.wired = field.listeners.length;
            out.ranOnce = ran.length;
            out.otherPaneUnbuilt = document.getElementById("settings-b-field") === null;
            SURFACES.park("settings-a");
            out.parkedGone = document.getElementById("settings-a-field") === null;
            out.parkedHeld = SURFACES.peek("settings-a", "settings-a-field") === field;
            out.back = surfaceFind("settings-a-field") === field;
            out.wiredAfter = field.listeners.length;
            out.oneCopy = root.walk().filter((n) => n.id === "settings-a-field").length;
            console.log(JSON.stringify(out));
            """,
        ]
    )
    run = subprocess.run(["node", "-e", script], capture_output=True, text=True, timeout=30)
    assert run.returncode == 0, run.stderr
    out = json.loads(run.stdout)
    assert out["waits"], "wire built a pane, or built the wrong one"
    assert out["wired"] == 1 and out["ranOnce"] == 1, out
    assert out["otherPaneUnbuilt"], "building one pane built its neighbour"
    assert out["parkedGone"] and out["parkedHeld"], "a parked pane is still in the page, or lost"
    assert out["back"] and out["wiredAfter"] == 1 and out["oneCopy"] == 1, out


@needs_node
def test_a_fill_waits_for_its_pane_builds_nothing_else_and_the_last_value_wins():
    # Visiting Personas read the preferences, and the read's `$("pref-...")` for the other
    # panes' controls built searchindex, preferences, general, data and account: 4 to 6
    # panes (5 to 20 ms each at 4x CPU) on a visit to a pane that holds none of them.
    script = "\n".join(
        [
            FAKE_DOM,
            BODY_JS,
            """
            const out = {};
            const seen = [];
            SURFACES.fill("settings-a-field", (el) => seen.push("first"));
            SURFACES.fill("settings-a-field", (el) => seen.push("second"));
            out.waits = seen.length === 0 && document.getElementById("settings-a-field") === null;
            out.noneBuilt = !SURFACES.get("settings-a").done && !SURFACES.get("settings-b").done;
            surfaceBuild("settings-a");
            out.applied = seen.join();
            out.neighbour = document.getElementById("settings-b-field") === null;
            SURFACES.fill("settings-a-field", (el) => seen.push("live"));
            out.live = seen.join();
            SURFACES.fill("nowhere", () => seen.push("never"));
            out.unknown = seen.includes("never");
            SURFACES.park("settings-a");
            SURFACES.fill("settings-a-field", () => seen.push("parked"));
            const before = seen.length;
            surfaceFind("settings-a-field");
            out.parkedFilled = seen.slice(before).join();
            console.log(JSON.stringify(out));
            """,
        ]
    )
    run = subprocess.run(["node", "-e", script], capture_output=True, text=True, timeout=30)
    assert run.returncode == 0, run.stderr
    out = json.loads(run.stdout)
    assert out["waits"] and out["noneBuilt"], "a fill built its pane"
    assert out["applied"] == "second", "the last fill for a control must be the one that runs"
    assert out["neighbour"], "filling one pane's control built another pane"
    assert out["live"] == "second,live" and not out["unknown"], out
    assert out["parkedFilled"] == "parked", "a parked pane's fill must run when it comes back"


def test_reading_the_preferences_touches_no_pane_through_dollar():
    # `$` builds the pane holding an id. renderPrefs and what it calls (markPrefsSaved,
    # updateProfileCount, mountProfileLook) fill four panes' controls: each goes through
    # `SURFACES.fill`, so the read for Personas builds Personas and nothing else.
    prefs = (JS / "settings-prefs.js").read_text(encoding="utf-8")
    start = prefs.index("const PREFS_FILLS")
    body = prefs[start : prefs.index("// --- Settings, Web search")]
    assert not re.search(r"(?<![\w.])\$\(", body), "renderPrefs asks `$` for a control: it builds that pane"
    saved = (JS / "settings-panes.js").read_text(encoding="utf-8")
    saved = saved[saved.index("function markPrefsSaved(") :][:400]
    assert "$(" not in saved
    assert body.count("SURFACES.fill(") >= 4


def test_watching_a_section_does_not_build_help_to_find_its_topics():
    # `settingsSectionOpened` ran at every visit and asked `$("help-topics")`: the first open
    # built Help (6 to 11 ms at 4x CPU, 92 elements) though Models was the pane shown.
    find = (JS / "settings-find.js").read_text(encoding="utf-8")
    watch = find[find.index("function settingsSectionOpened(") :][:900]
    assert 'document.getElementById("help-topics")' in watch
    assert '$("help-topics")' not in watch


@needs_node
def test_leaving_help_drops_its_topics_after_the_next_frame():
    # The drop must not land on the next pane's switch task (L675). Slicing it (one timer per 60
    # rows) restyled the page once per timer: 30 tasks of 60 to 95 ms at 4x CPU, measured
    # 2026-11-21. One `replaceChildren` of the hidden rows, in a timer after the next frame, is
    # 8 to 22 ms. A visit back before that timer keeps the rows.
    find = (JS / "settings-find.js").read_text(encoding="utf-8")
    start = find.index("function helpTopicsDrop(")
    fn = find[start : find.index("\n  }\n", start) + 5]
    script = (
        r"""
        const queue = [];
        const setTimeout = (fn) => queue.push(["timer", fn]);
        const afterFrames = (fn, n) => queue.push(["frame", fn, n]);
        let helpTopicsLoad = null;
        const mk = () => { const box = { dataset: {}, emptied: 0 }; box.replaceChildren = () => { box.emptied += 1; }; return box; };
        const run = () => { const kinds = []; while (queue.length) { const [k, f] = queue.shift(); kinds.push(k); f(); } return kinds; };
        """
        + fn
        + r"""
        const box = mk();
        helpTopicsDrop(box);
        const sync = { emptied: box.emptied, marked: "dropping" in box.dataset };
        const kinds = run();
        const back = mk();
        helpTopicsDrop(back);
        helpTopicsLoad = Promise.resolve();
        run();
        console.log(JSON.stringify({ sync, kinds, emptied: box.emptied, marked: "dropping" in box.dataset, kept: back.emptied }));
        """
    )
    run = subprocess.run(["node", "-e", script], capture_output=True, text=True, timeout=30)
    assert run.returncode == 0, run.stderr
    out = json.loads(run.stdout)
    # Nothing is removed in the switch's own task; the box is marked "not drawn" at once.
    assert out["sync"] == {"emptied": 0, "marked": True}, out
    # A frame first, then a timer, then one removal; the mark is cleared so a later search draws again.
    assert out["kinds"] == ["frame", "timer"] and out["emptied"] == 1 and not out["marked"], out
    assert out["kept"] == 0, out
