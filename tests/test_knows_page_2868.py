"""Source text: Settings is markup in a lazy template and classic scripts with no build, so the page's order and wiring are
read here from the source.

What it knows about you (L-ui-modernisation-2868): What it remembers, What it learned and Adapt to me are one page.
What it renders, and that each old way in lands on its own group, was driven in a browser.
"""

from __future__ import annotations

import re
from pathlib import Path

from tessellate.ai import help_chat

FRONTEND = Path(__file__).resolve().parents[1] / "frontend"
HTML = (FRONTEND / "surfaces" / "settings.html").read_text(encoding="utf-8")
INDEX = (FRONTEND / "index.html").read_text(encoding="utf-8")

#: The page, in the order a person needs it: see it, correct it, stop it, forget it.
ORDER = [
    "What it remembers",
    "Learned from you",
    "Learned from your notes",
    "Stop learning",
    "Export or forget",
]


def _js(name: str) -> str:
    return (FRONTEND / "js" / name).read_text(encoding="utf-8")


def _page() -> str:
    raw = HTML.split('<template data-surface="settings-memory">', 1)[1].split("</template>", 1)[0]
    return re.sub(r"<!--.*?-->", "", raw, flags=re.S)


def _group(title: str) -> str:
    """One fold's markup, from its title to the next fold's."""
    page = _page().split("</nav>", 1)[1]
    at = page.index(f">{title}</h3>")
    later = [page.find(f">{t}</h3>") for t in ORDER if page.find(f">{t}</h3>") > at]
    return page[at : min(later, default=len(page))]


def test_one_page_in_the_nav_and_the_two_old_panes_are_gone():
    assert '<button data-section="memory">What it knows about you</button>' in INDEX
    for old in ("learned", "adapt"):
        assert f'data-section="{old}"' not in INDEX
        assert f'<template data-surface="settings-{old}">' not in HTML
        assert f'"{old}"' not in re.search(r"const SETTINGS_SECTIONS = \[(.*?)\]", _js("settings.js")).group(1)


def test_what_it_knows_comes_first_the_switches_after_and_forget_everything_last():
    page = _page().split("</nav>", 1)[1]
    assert re.findall(r'<h3 class="inline-h3"[^>]*>([^<]+)</h3>', page) == ORDER
    assert page.index('type="checkbox"') > page.index('id="learned-list"') > page.index('id="adapt-sources"') > page.index('id="memory-list"')
    assert page.rindex("<button") < page.index('id="knows-forget"')
    assert "danger" in page[page.index('id="knows-forget"') :].split(">", 1)[0]


def test_what_it_knows_is_open_and_the_switches_and_the_forgetting_are_folded():
    folds = dict(re.findall(r'data-fold-key="([^"]+)"( open)?', _page().split("</nav>", 1)[1]))
    assert [bool(v) for v in folds.values()] == [True, True, True, False, False]


def test_every_control_of_the_three_pages_is_on_this_one_in_its_group():
    where = {
        "What it remembers": ["memory-budget", "memory-new", "memory-add", "memory-status", "memory-list", "memory-empty"],
        "Learned from you": ["adapt-status", "adapt-sources", "learned-from-you"],
        "Learned from your notes": [
            "learned-check", "learned-check-result", "learned-check-summary", "learned-check-list", "learned-check-undo", "learned-kind",
            "learned-search", "learned-status", "learned-selectbar", "learned-bulk-reset", "learned-bulk-delete", "learned-bulk-done",
            "learned-list", "learned-empty", "learned-pager", "learned-prev", "learned-count", "learned-next",
        ],
        "Stop learning": [
            "pref-adapt-on", "adapt-off-note", "learned-paused-banner", "learned-switches", "pref-learned-audit", "learned-run-now", "learned-run-note",
        ],
        "Export or forget": ["learned-export", "learned-forget", "knows-forget"],
    }
    for title, ids in where.items():
        for one in ids:
            assert f'id="{one}"' in _group(title), (title, one)
    for body in ("memory-help", "learned-help", "adapt-help"):
        assert f'id="{body}"' in _page() and f'data-help-for="{body}"' in _page()


def test_an_old_way_in_lands_on_its_own_group():
    """`#/settings/learned` is in saved chats and bookmarks: the name is now a group's id, and the opener goes to it."""
    page = _page()
    for old in ("learned", "adapt"):
        assert re.search(rf'<details[^>]*id="settings-{old}"', page)
    opener = _js("settings.js").split("async function openSettingsModal", 1)[1].split("showSettingsSection(section)", 1)[0]
    assert "scrollToId = settingsLanding(section, scrollToId);" in opener
    assert 'named?.matches("details") ? named.id' in _js("settings.js")


def test_a_remembered_line_keeps_what_adapt_to_me_could_do_to_it():
    """Adapt to me listed the same lines with Edit and a warmer or shorter step: they are in the line's own menu now."""
    assert "toldActions(" in _js("settings-controls-lan.js")
    adapt = _js("settings-controls-adapt.js")
    assert "toldActions" in adapt and 'source.id !== "memory"' in adapt


def test_forget_everything_covers_all_three_and_undoes_as_one_step():
    body = _js("settings-controls-adapt.js").split("async function forgetEverything", 1)[1].split("\n  }\n", 1)[0]
    assert "confirmDialog(" in body and "forgetMany(" in body and '"/learned"' in _js("settings-controls-adapt.js")
    many = _js("settings-controls-adapt.js").split("async function forgetMany", 1)[1].split("\n  }\n", 1)[0]
    assert many.count("offerUndo(") == 1 and "reverse()" in many


def test_the_guide_sends_each_topic_to_its_own_group():
    badges = {t["id"]: t["badge"] for t in help_chat.HELP_TOPICS if t["id"] in ("memory", "learned", "adapt")}
    assert badges["memory"]["section"] == "memory"
    assert badges["learned"]["section"] == "memory" and badges["learned"]["target"] == "settings-learned"
    assert badges["adapt"]["section"] == "memory" and badges["adapt"]["target"] == "settings-adapt"


def test_every_learning_switch_is_on_when_it_learns():
    """Blind test 2026-12-22: one switch was turned off and the other on to stop learning. The server still stores `paused`."""
    learned = _js("settings-controls-learned.js")
    assert '"Learn from your notes"' in learned and "Pause learning" not in learned
    assert "master.box.checked = !paused;" in learned
    assert "learnedSetSwitch(LEARNED_MASTER, !master.box.checked)" in learned


def test_undoing_a_first_edit_gives_the_row_back_to_the_model():
    """A PATCH of the old words left "Edited by you" on it, so no later run could correct it."""
    edit = _js("settings-controls-learned.js").split("function learnedEdit", 1)[1].split("\n  }\n", 1)[0]
    assert 'fact.edited_by_user ? [path, "PATCH"' in edit and '[`${path}/reset`, "POST"]' in edit


def test_the_old_page_names_lead_to_their_groups_in_the_palette():
    """"What it learned" and Enter opened Chat: an act's label holds those words."""
    features = _js("app-features.js")
    assert re.search(r'was: "what it learned", reveal: "learned-from-notes"', features)
    assert re.search(r'was: "adapt to me", reveal: "learned-from-you"', features)
    assert "[place].concat(row.was || [], row.names || []).some(" in _js("app-palette.js").split("function paletteScore", 1)[1]


def test_undo_is_promised_for_as_long_as_it_lasts():
    for name in ("settings-controls-adapt.js", "settings-controls-learned.js"):
        for line in _js(name).splitlines():
            if "Undo brings it" in line:
                assert "reloaded or closed" in line, line.strip()[:120]


def test_a_section_shown_again_marks_its_first_tab():
    assert 'new Event("settings-section-shown")' in _js("settings.js")
    assert 'addEventListener("settings-section-shown"' in _js("settings-controls-panes.js")
