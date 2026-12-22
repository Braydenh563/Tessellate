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
