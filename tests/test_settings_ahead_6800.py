"""A Settings section is built and read while the pointer is on its way to its row (L-ui-modernisation-6800).

First visit, press to section, 2,000 notes at 1x: Web search 513 to 107 ms, Tools 307 to 192, Filing 347 to 98. The rule is
run here in node with stand-ins for what a section draws."""

from __future__ import annotations

import json
import re
import subprocess

from tests._app_js import JS_DIR

GEAR = (JS_DIR / "settings.js").read_text(encoding="utf-8")
SRC = (JS_DIR / "settings-sections.js").read_text(encoding="utf-8")


def _run(body: str):
    start = SRC.index("  const SECTIONS_READ_AHEAD = ")
    rule = SRC[start : SRC.index('  document.getElementById("settings-nav")?.addEventListener("pointerover"', start)]
    head = SRC[SRC.index("  function fillSettingsSection(name, filling = null) {") : SRC.index("    collapseLongSettingHints(pane);")]
    script = (
        """
let now = 0, currentSettingsSection = "general", asked = [], built = [], open = true;
const performance = { now: () => now }, panes = {};
const $ = (id) => (panes[id] ??= { id, dataset: {}, classList: { contains: () => !open } });
const surfaceBuild = (name) => built.push(name);
const enhanceAllSelects = () => {}, ensureSettingsPaneTitle = () => {}, ensureSettingsFoldAll = () => {};
const pageArrives = { over: () => null }, openSettingsModal = {};
let prefsDirty = false, prefsSaveInFlight = null;
const renderPrefs = async (kept) => { asked.push(kept ? "fields, from the answer kept" : "fields"); };
renderPrefs.regions = async () => {};
const loadPreferences = { ahead: () => (asked.push("/preferences"), (loadPreferences.kept = Promise.resolve({}))) };
"""
        + rule
        + head
        + 'asked.push(name); comes(new Promise((go) => setTimeout(go, 5, "drawn"))); }\n(async () => {'
        + body
        + "console.log(JSON.stringify(said)); })();"
    )
    done = subprocess.run(["node", "-e", script], capture_output=True, text=True, timeout=30)
    assert done.returncode == 0, done.stderr
    return json.loads(done.stdout)


def test_the_press_takes_what_the_pointer_asked_for_and_asks_once():
    said = _run("""
sectionAhead("tools"); sectionAhead("tools");
const said = [[...built], [...asked]];
said.push(await openSettingsSection("tools"), [...asked]);
openSettingsSection("tools"); said.push([...asked]);
""")
    assert said == [["settings-tools"], ["tools"], ["drawn"], ["tools"], ["tools", "tools"]]


def test_an_old_answer_is_asked_for_again_and_a_drawn_section_is_left_alone():
    said = _run("""
sectionAhead("tools"); now = 5000; openSettingsSection("tools");
$("settings-skills").dataset.arrived = "1"; sectionAhead("skills"); sectionAhead("general");
const said = [[...asked], [...built]];
open = false; sectionAhead("general"); said.push(built.at(-1));
""")
    assert said == [["tools", "tools"], ["settings-tools"], "settings-general"], "shut, the one it opens on is made ready"


def test_a_section_that_fills_every_field_asks_ahead_and_writes_only_at_the_press():
    """`renderPrefs` writes to every open field: a word being typed in one pane would go as the pointer crossed the list."""
    said = _run("""
sectionAhead("preferences"); const said = [[...asked]];
await openSettingsSection("preferences"); said.push([...asked]);
prefsDirty = true; asked = []; sectionAhead("personas"); said.push([...asked]);
openSettingsSection("personas"); said.push([...asked]);
""")
    assert said[0] == ["/preferences", "preferences"], "asked for, nothing written"
    assert said[1] == ["/preferences", "preferences", "fields, from the answer kept"]
    assert said[2] == [], "a change is still to be saved: it waits for the press"
    assert said[3] == ["fields", "personas"]


def test_no_section_is_read_while_the_log_is_open_and_a_crossing_pointer_builds_nothing():
    assert _run('currentSettingsSection = "logs"; sectionAhead("tools"); const said = [asked, built];') == [[], ["settings-tools"]]
    assert "clearTimeout(sectionAhead.rests)" in SRC and "sectionAhead.rests = setTimeout(sectionAhead, 40, name)" in SRC
    ahead, fills_all = (set(re.findall(r'"(\w+)"', SRC.split(f"const {name} = ", 1)[1].split(";", 1)[0])) for name in ("SECTIONS_READ_AHEAD", "SECTIONS_OF_PREFS"))
    assert ahead and fills_all and not ahead & fills_all


def test_the_gear_under_the_pointer_brings_the_whole_window_a_step_at_a_time():
    """Only its body was fetched, so the press still built it, wired it and ran its files: longest task 193 ms at 4x, 73 with
    each done on the way there (L-ui-modernisation-6800). One long task before the press would hold the press itself up."""
    start = GEAR.index("openSettingsModal.ahead = async () => {")
    code = GEAR[start : GEAR.index("\n", GEAR.index("for (const type of", start))]
    script = (
        """
const log = [], openSettingsModal = { section: (name) => log.push(`section ${name}`) }, on = [];
const $ = (id) => ({ addEventListener: (type, run, how) => on.push([id, type, how.once, how.passive, run]) });
const SURFACES = { load: async (name) => log.push(`load ${name}`) };
const surfaceBuild = (name) => log.push(`build ${name}`), ensureModule = async (name) => log.push(name);
"""
        + code
        + """
const wait = setTimeout;
globalThis.setTimeout = (run, ms) => (log.push("|"), wait(run, ms)); //: a task of its own starts here
on[0][4]();
wait(() => console.log(JSON.stringify([on.map((o) => o.slice(0, 4)), log.join(" ")])), 80);
"""
    )
    done = subprocess.run(["node", "-e", script], capture_output=True, text=True, timeout=30)
    assert done.returncode == 0, done.stderr
    heard, order = json.loads(done.stdout)
    assert heard == [["settings-btn", kind, True, True] for kind in ("pointerover", "focusin", "touchstart")]
    assert order == "load settings | build settings | settingsControls | section general | settingsUi"
