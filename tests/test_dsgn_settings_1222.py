"""Source text: the arrangement and edges are markup and CSS, measured in a browser this suite does not run.

The 1222 design pass over Settings: one edge for every control, one arrangement, one way back."""

import json
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
HTML = (ROOT / "frontend" / "surfaces" / "settings.html").read_text(encoding="utf-8")
CSS = (ROOT / "frontend" / "css" / "settings-controls-lazy.css").read_text(encoding="utf-8")


def _js(name: str) -> str:
    return (ROOT / "frontend" / "js" / name).read_text(encoding="utf-8")


def test_every_switch_ends_its_row():
    """The switch stood at the row's start and the menus at its end: two edges in one group."""
    assert re.search(r"#settings-modal \.setting-check:not\(\.tool-picker > \*\) > input\[type=\"checkbox\"\] \{\s*grid-column: 4;", CSS)


def test_a_switch_is_the_row_not_a_control_in_a_help_head():
    """A switch in a `.help-head` was as wide as its words, so it could not end the row (the lint of the recipe)."""
    for head in re.findall(r'<div class="[^"]*help-head[^"]*">(.*?)</div>', HTML, re.S):
        assert 'class="setting-check"' not in head, head[:200]


def _pane(name: str) -> str:
    body = HTML.split(f'<template data-surface="settings-{name}">', 1)[1]
    return body.split("</template>\n          </section>", 1)[0]


def test_filing_has_a_page_and_background_tasks_keeps_what_runs():
    """The switches that decide where a note goes were two groups inside Background tasks, the 18th page of 20."""
    filing, tasks = _pane("filing"), _pane("tasks")
    for control in ("pref-filing-style", "pref-ai-first-filing", "pref-ask-when-unsure", "pref-filing-wait", "pref-auto-caption-images"):
        assert f'id="{control}"' in filing and f'id="{control}"' not in tasks
    assert 'id="pref-autonomous-tasks"' in tasks
    fill = _js("settings-sections.js").split('if (name === "filing")', 1)[1][:260]
    assert "renderAutonomousSettings.filing()" in fill, "the page shows what is saved, not the markup's own defaults"


def test_the_search_boxes_switches_sit_with_search():
    assert 'id="pref-search-suggest"' in _pane("searchindex") and 'id="pref-before-includes-day"' in _pane("searchindex")
    assert '$("pref-search-suggest").checked' in _js("settings-sections.js").split('if (name === "searchindex")', 1)[1][:300]


def test_the_guide_names_the_page_a_setting_is_on():
    """A moved setting's old path is a dead end in the Guide."""
    for path in (ROOT / "src" / "tessellate" / "ai").glob("help_topics*.py"):
        text = path.read_text(encoding="utf-8")
        assert "Settings, General, Search" not in text, path.name
        assert "Filing's switches, in Settings, Background tasks" not in text, path.name
def test_every_saved_choice_has_a_way_back():
    """The resets audit: a choice kept in this browser or by its own route had no way back to its default."""
    rows = _js("settings-rows.js")
    for key in ("hideOfflineNotice", "read-aloud-rate", "avatar-buddy-size", "status-autohide", "search_provider", "dashboard_persona", "backup-retention"):
        assert re.search(rf'\b"?{re.escape(key)}"?\b', rows), key
    assert "Reset to default: " in rows, "the button says what the default is"


def test_one_switch_stops_all_learning_and_the_bench_keeps_its_own():
    """L-ui-modernisation-2930: two switches stopped learning, and the model test was one of the things "learning" held."""
    memory, models = _pane("memory"), _pane("models")
    assert 'id="pref-learn-all"' in memory and "Two switches" not in memory
    assert 'id="pref-model-bench"' in models
    learned = _js("settings-controls-learned.js")
    assert "SC.paintLearnAll" in _js("settings-controls-adapt.js") and "paintLearnAll" in learned


def test_what_this_browser_keeps_never_clears_words_or_the_sign_in():
    """The list clears by name: a draft, the sign-in, a shortcut or an alarm is not in what "Clear page choices" removes."""
    kept = _js("browser-kept.js")
    places = re.search(r"const PLACES = \[(.*?)\];", kept, re.S).group(1)
    named = set(re.findall(r'"([^"]+)"', places))
    drafts = set(re.findall(r'"([^"]+)"', re.search(r"const DRAFTS = \[(.*?)\];", kept, re.S).group(1)))
    assert len(named) > 20 and not named & (drafts | {"token", "noteOutbox", "keyboardShortcuts", "utility-alarms", "theme", "doc-edit-drafts"})
    data = _pane("data")
    for control in ("clear-diagrams", "clear-steps", "clear-places"):
        assert f'id="{control}"' in data
    assert 'id="kept-drafts"' not in data, "unsaved words are counted, never cleared from here"


def test_the_kept_stores_are_opened_as_their_owners_open_them():
    """Opening a store that is not there yet makes it: without its table, the diagrams and the undo history would never be kept again."""
    kept = _js("browser-kept.js")
    for name, file in (("memorymap-mermaid", "mermaid-draw.js"), ("memorymap-undo", "undo-store.js")):
        table = re.search(rf'db: "{name}", table: "(\w+)"', kept).group(1)
        owner = _js(file)
        assert f'"{name}"' in owner and f'"{table}"' in owner, name


def test_the_master_pause_leaves_the_model_test_alone():
    """The bench measures models; it learns nothing about a person, so "Learn about me" off must not switch it off."""
    from tessellate.ai import facts

    class Config:
        kept: dict = {}

        def get_preference(self, key, default=None):  # noqa: ANN001, ANN202
            return self.kept.get(key, default)

    config = Config()
    config.kept = {facts._pref_key(facts.MASTER): True}
    now = facts.switches(config)
    assert now["paused"] and now["model_bench"] and not now["night_shift"]


def test_a_worked_out_row_takes_a_verdict_and_gives_it_back(ai_client, fake_ollama):
    """L-ui-modernisation-2932: a row under Learned from your notes could be edited or deleted, never said right or wrong."""
    note = ai_client.post("/entries", json={"content": "The batch size should stay at 32. The kettle was repaired in March by the shop on Elm Street."}).json()["id"]
    ai_client.post("/night/run", json={"budget": 2000})
    row = next(r for r in ai_client.get("/learned").json()["items"] if r["kind"] == "claim" and r["entry_id"] == note)
    done = ai_client.post(f"/learned/{row['id']}/verdict", json={"verdict": "wrong"})
    assert done.status_code == 201, done.text
    gone = ai_client.get("/learned").json()["items"]
    assert row["id"] not in [r["id"] for r in gone]
    dropped = ai_client.delete(f"/learned/{done.json()['id']}")
    assert dropped.status_code == 204
    restored = ai_client.post(f"/learned/{row['id']}/restore")
    assert restored.status_code == 200
    back = ai_client.get("/learned").json()["items"]
    assert row["id"] in [r["id"] for r in back]


def _node(script: str):
    import subprocess

    done = subprocess.run(["node", "-e", script], capture_output=True, text=True, timeout=30)
    assert done.returncode == 0, done.stderr[-800:]
    return json.loads(done.stdout)


def _function(source: str, name: str) -> str:
    """A top-level or nested function's whole text, by its own indent."""
    found = re.search(rf"^( *)(?:async )?function {name}\(.*?^\1}}$", source, re.M | re.S)
    assert found, name
    return found.group(0)


def test_an_error_on_a_phone_is_moved_never_hidden():
    """L-ui-modernisation-2931: a row menu gave the focus back to its ⋯ under the notice, which then went to
    opacity 0 and stayed there: an act that was not done said nothing."""
    body = _function(_js("status.js"), "toastYield")
    run = """
    const list = (...on) => { const s = new Set(on); return { s, add: (...n) => n.forEach((x) => s.add(x)), remove: (...n) => n.forEach((x) => s.delete(x)),
      contains: (n) => s.has(n), toggle: (n, on) => (on ? s.add(n) : s.delete(n)) }; };
    const rect = (x, y, w, h) => ({ left: x, top: y, right: x + w, bottom: y + h, width: w, height: h });
    const out = {};
    for (const [name, wide, kind] of [["phone", 390, "error"], ["desk", 1440, "error"]]) {
      globalThis.innerWidth = wide; globalThis.innerHeight = 844;
      const box = { id: "toast-box", children: [{ className: `toast ${kind}`, classList: list("toast", kind), getBoundingClientRect: () => (box.classList.contains("is-yielding") ? rect(8, 12, 370, 110) : rect(8, 700, 370, 110)) }], classList: list(),
        contains: () => false, offsetHeight: 110, getBoundingClientRect: () => rect(8, 700, 370, 110) };
      globalThis.$ = (id) => (id === "toast-box" ? box : null);
      const target = { closest: () => null, matches: () => false, getBoundingClientRect: () => rect(330, 720, 24, 24) };
      globalThis.document = { body: {}, activeElement: target, querySelectorAll: () => [], querySelector: () => null };
      toastYield(target);
      toastYield(target); //: a second focus: still read at the top, not dropped back onto the control
      out[name] = [...box.classList.s];
    }
    console.log(JSON.stringify(out));
    """
    said = _node(body + run)
    assert said == {"phone": ["is-yielding"], "desk": ["is-yielding"]}
    css = (ROOT / "frontend" / "css" / "01-forms-settings.css").read_text(encoding="utf-8")
    #: An Undo is moved with it since 2026-12-26: it too was gone where nothing hovers.
    touch = css[css.index("#toast-box.is-yielding:has(> .error, .toast-action) {"):]
    assert "top: calc(" in touch[:200]
    assert re.search(r"is-yielding:has\(> \.error, \.toast-action\) > \.toast\.toast \{\s*opacity: 1;", touch)


def test_a_button_the_app_focused_after_a_tap_does_not_hide_the_undo():
    """Blind trial, 2026-12-26, 390: "Not a guess" moved the focus to the next row's menu, under the notice, and its
    Undo could not be seen or pressed. The button that was itself tapped still sends the notice away."""
    body = _function(_js("status.js"), "toastYield")
    run = """
    globalThis.innerWidth = 390; globalThis.innerHeight = 844;
    const rect = (x, y, w, h) => ({ left: x, top: y, right: x + w, bottom: y + h, width: w, height: h });
    const out = [];
    for (const own of [false, true]) {
      const on = new Set();
      const box = { children: [{ getBoundingClientRect: () => rect(8, 700, 370, 110) }], contains: () => false, offsetHeight: 110,
        classList: { remove: (...n) => n.forEach((x) => on.delete(x)), toggle: (n, yes) => (yes ? on.add(n) : on.delete(n)) } };
      globalThis.$ = (id) => (id === "toast-box" ? box : null);
      const target = { closest: () => null, matches: (s) => s === "button", contains: () => own, getBoundingClientRect: () => rect(330, 720, 44, 44) };
      globalThis.document = { body: {}, activeElement: target, querySelectorAll: () => [], querySelector: () => null };
      toastYield.pressed = {};
      toastYield(target);
      out.push([...on]);
    }
    console.log(JSON.stringify(out));
    """
    assert _node(body + run) == [[], ["is-yielding"]]


def test_a_phone_has_the_row_menus_sheet_before_the_server_can_go():
    """2931: a row's ⋯ on a phone is drawn by a bundle fetched on first use; offline the press did nothing."""
    assert 'innerWidth < 600 && ensureModule("gestureKit")' in _js("lazy-entries.js")


def test_settings_search_reads_a_lists_choices_and_its_small_line():
    """L-general-4739: "24 hour" is a choice of Clock, and nothing found it."""
    body = _function(_js("settings-find.js"), "settingRowChoices")
    run = """
    const row = { querySelectorAll: () => ["In  searches.", "24 hour (15:05)", ...Array(60).fill("x")].map((textContent) => ({ textContent })) };
    const el = (inRow) => ({ matches: () => true, closest: () => (inRow ? row : null) });
    const said = settingRowChoices(el(true));
    console.log(JSON.stringify([said.startsWith("In searches. 24 hour (15:05) x"), said.split(" x").length <= 40, settingRowChoices(el(false))]));
    """
    assert _node(body + run) == [True, True, ""]
    assert "${beside}`.toLowerCase()" in _js("settings-find.js")
    for words in ("date format", "startup start up launch"):
        assert words in HTML


def test_a_kept_row_is_good_for_one_clock_only():
    """L-general-4738: the reminders list kept its rows, and their times, when the clock changed form."""
    text = _js("row-window.js")
    body = text[text.index("windowRows.keyed = function keyed") :]
    body = body[: body.index("\n  };\n") + 5]
    run = """
    const box = { offsetParent: {} };
    const node = () => ({ classList: { add() {}, remove() {} }, parentNode: null });
    const rows = windowRows.keyed();
    const draw = () => { rows.begin("open", box); const n = rows.row(1, "same", node); rows.end?.(box); return n; };
    const a = draw(), b = draw(); choice = "24"; const c = draw();
    console.log(JSON.stringify([a === b, b === c]));
    """
    setup = 'const windowRows = {}; let choice = "auto"; const clockOptions = { choice: () => choice }; const document = { activeElement: null };\n'
    assert _node(setup + body + run) == [True, False]
    assert 'if (key === "time_format") refreshActiveTab();' in _js("settings-panes.js")


def test_packages_that_cannot_be_read_say_so_with_try_again():
    """Two empty boxes under Bundles and Each package read as "nothing here"."""
    body = _function((ROOT / "frontend" / "js" / "settings-packages.js").read_text(encoding="utf-8"), "packagesFailed")
    assert 'surfaceFailed(failed, "the packages", renderExtras)' in body


def test_a_mark_on_a_one_line_switch_sits_beside_its_name():
    """"On this device" went under Simple mode's name, at the end of the words, when the switch had no small line."""
    body = _function((ROOT / "frontend" / "js" / "settings-rows.js").read_text(encoding="utf-8"), "settingMarkHost")
    assert "if (words) return { host: settingNameLine(words), before: null };" in body


def test_the_search_results_are_made_at_the_first_search_not_at_boot():
    assert 'id="settings-results"' not in (ROOT / "frontend" / "index.html").read_text(encoding="utf-8")
    assert 'list.id = "settings-results"' in (ROOT / "frontend" / "js" / "settings-find.js").read_text(encoding="utf-8")


def _whole_days(value: str) -> list:
    """`savePrefs.days` run in node: what it returns, what the field then shows, and whether it said so."""
    text = (ROOT / "frontend" / "js" / "settings-prefs.js").read_text(encoding="utf-8")
    body = text[text.index("savePrefs.days = ") :]
    body = body[: body.index("\n};\n") + 4]
    setup = "const savePrefs = {}; " + f'const box = {{ value: {json.dumps(value)}, min: "1", max: "365" }}; let said = 0; const $ = () => box; const toast = () => (said += 1);\n'
    return _node(setup + body + 'console.log(JSON.stringify([savePrefs.days("x", 30), String(box.value), said]));')


def test_a_number_of_days_is_never_changed_without_a_word():
    """2.5 became 3, 99999999 became 365 and an empty box 30, silently (blind test)."""
    assert _whole_days("10") == [10, "10", 0]
    for wrong in ("2.5", "", "0", "-5", "99999999", "abc"):
        assert _whole_days(wrong) == [30, "30", 1], wrong


def test_a_change_made_while_the_server_is_away_is_saved_when_it_is_back():
    text = (ROOT / "frontend" / "js" / "settings-prefs.js").read_text(encoding="utf-8")
    body = text[text.index("window.keepPreferences = ") :]
    body = body[: body.index("\n};\n") + 4]
    run = """
    const said = [keepPreferences({ status: 422 }, { x: 0 }), keepPreferences({}, { a: 1 }), keepPreferences({}, { a: 2, b: 3 })];
    heard.forEach((f) => f());
    console.log(JSON.stringify([said.map(Boolean), heard.length, sent]));
    """
    setup = (
        "const heard = [], sent = []; const window = globalThis; let prefsCache; const document = { addEventListener: (n, f) => heard.push(f) };\n"
        "const apiJson = (path, o) => (sent.push(JSON.parse(o.body)), Promise.resolve({}));\n"
    )
    assert _node(setup + body + run) == [[False, True, True], 1, [{"a": 2, "b": 3}]]


def test_the_search_says_how_many_match_and_stays_in_sight():
    js = ROOT / "frontend" / "js"
    assert "`First ${found} of ${renderSettingResults.total} matches`" in (js / "settings-find.js").read_text(encoding="utf-8")
    assert 'if (!$("settings-search").value) afterFrames(() => nearestScrollParent.reveal(' in (js / "settings.js").read_text(encoding="utf-8")
