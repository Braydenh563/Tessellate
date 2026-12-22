"""The 1222 design pass over Settings: one edge for every control, one arrangement, one way back."""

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
    assert "renderFilingSettings()" in fill, "the page shows what is saved, not the markup's own defaults"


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
    note = ai_client.post("/entries", json={"content": "Sam prefers the window seat. The kettle leaks from the base."}).json()["id"]
    ai_client.post("/night/run", json={"budget": 2000})
    row = next(r for r in ai_client.get("/learned").json()["items"] if r["kind"] == "claim" and r["entry_id"] == note)
    done = ai_client.post(f"/learned/{row['id']}/verdict", json={"verdict": "wrong"})
    assert done.status_code == 201, done.text
    assert row["id"] not in [r["id"] for r in ai_client.get("/learned").json()["items"]]
    assert ai_client.delete(f"/learned/{done.json()['id']}").status_code == 204
    assert ai_client.post(f"/learned/{row['id']}/restore").status_code == 200
    assert row["id"] in [r["id"] for r in ai_client.get("/learned").json()["items"]]
