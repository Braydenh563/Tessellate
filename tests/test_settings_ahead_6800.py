"""A Settings section is built and read while the pointer is on its way to its row (L-ui-modernisation-6800).

First visit, press to section, 2,000 notes at 1x: Web search 513 to 107 ms, Tools 307 to 192, Filing 347 to 98. The rule is
run here in node with stand-ins for what a section draws."""

from __future__ import annotations

import json
import re
import subprocess

from tests._app_js import JS_DIR

SRC = (JS_DIR / "settings-sections.js").read_text(encoding="utf-8")


def _run(body: str):
    start = SRC.index("  const SECTIONS_READ_AHEAD = ")
    rule = SRC[start : SRC.index('  document.getElementById("settings-nav")?.addEventListener("pointerover"', start)]
    head = SRC[SRC.index("  function fillSettingsSection(name) {") : SRC.index("    collapseLongSettingHints(pane);")]
    script = (
        """
let now = 0, currentSettingsSection = "general", asked = [], built = [];
const performance = { now: () => now }, panes = {};
const $ = (id) => (panes[id] ??= { id, dataset: {} });
const surfaceBuild = (name) => built.push(name);
const enhanceAllSelects = () => {}, ensureSettingsPaneTitle = () => {}, ensureSettingsFoldAll = () => {};
const pageArrives = { over: () => null };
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
const said = [asked, built];
""")
    assert said == [["tools", "tools"], ["settings-tools"]]


def test_a_section_that_fills_every_field_is_built_but_never_read_by_a_passing_pointer():
    """`renderPrefs` writes to every open field: a word being typed in one pane would go as the pointer crossed the list."""
    said = _run('sectionAhead("preferences"); currentSettingsSection = "logs"; sectionAhead("tools"); const said = [asked, built];')
    assert said == [[], ["settings-preferences", "settings-tools"]]
    ahead = set(re.findall(r'"(\w+)"', SRC.split("const SECTIONS_READ_AHEAD = ", 1)[1].split(";", 1)[0]))
    fills_all = set(re.findall(r'"(\w+)"', re.search(r"const read = \[([^\]]*)\]", SRC)[1]))
    assert ahead and not ahead & fills_all
