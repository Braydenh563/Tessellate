"""Source text: the design pass of 2026-12-22 over Settings, page by page.

Settings is markup in a lazy template and classic scripts with no build, so the wiring is read from the
source; what it renders was measured in a browser at 1440, 1024 and 390.
"""

from __future__ import annotations

import re
from pathlib import Path

FRONTEND = Path(__file__).resolve().parents[1] / "frontend"
LAZY_CSS = (FRONTEND / "css" / "settings-controls-lazy.css").read_text(encoding="utf-8")
HTML = (FRONTEND / "surfaces" / "settings.html").read_text(encoding="utf-8")


def _js(name: str) -> str:
    return (FRONTEND / "js" / name).read_text(encoding="utf-8")


def _pane(name: str) -> str:
    return HTML.split(f'<template data-surface="settings-{name}">', 1)[1].split("</template>", 1)[0]


def test_account_opened_first_reads_the_saved_values():
    """Auto-lock said "5 minutes" and the private idle field was blank, whatever was saved, until General had been open."""
    body = _js("settings-sections.js").split("function fillSettingsSection(name)", 1)[1]
    panes = re.search(r"const read = \[([^\]]*)\]\.includes\(name\) && renderPrefs\(\)", body).group(1)
    assert '"account"' in panes
    assert 'id="account-idle-ttl"' in _pane("account")


def test_long_hints_collapse_as_each_pane_is_shown():
    """The one pass ran on the window's open, before the first pane was built: About's long hints stood open."""
    body = _js("settings-sections.js").split("function fillSettingsSection(name)", 1)[1].split("\n  }\n", 1)[0]
    assert "const pane = $(`settings-${name}`);" in body and "collapseLongSettingHints(pane);" in body
    assert "collapseLongSettingHints" not in _js("settings.js")


def test_jobs_that_never_ran_are_one_line():
    body = _js("settings-sections.js")
    assert "run.ran || run.can_run || run.report" in body
    assert "Not run yet: ${never.join" in body


def test_privacy_says_nothing_left_once():
    assert "Nothing has left this computer" not in _pane("privacy")
    range_body = _js("settings-data.js").split("function renderPrivacyRange()", 1)[1].split("\n  }\n", 1)[0]
    assert "if (all.length) verdict.append" in range_body, "a link to an empty list goes nowhere"


def test_help_topics_are_one_group_under_the_tours():
    pane = _pane("help")
    group = pane.split('<div class="settings-group help-topics-group"', 1)[1]
    assert group.index("help-manual-row") < group.index('id="help-search"') < group.index('id="help-topics"')


def test_a_page_has_no_more_sections_than_a_reader_can_hold():
    """Import & export was fourteen folds for four jobs; a new group there joins one of these."""
    folds = re.findall(r"<details[^>]*data-fold-key=", _pane("data"))
    assert len(folds) <= 9, len(folds)


def test_the_embedding_models_are_their_own_section():
    """Search engine held the pick, three models, a token and a rebuild; the models are a section with a tab now."""
    pane = _pane("searchindex")
    engine, models = (pane.index(f'data-fold-key="searchindex-{k}"', pane.index("</nav>")) for k in ("search-engine", "embedding-models"))
    assert engine < pane.index('name="emb-backend"') < models < pane.index('id="embed-choices"')


def test_a_missing_search_package_is_said_once():
    body = _js("status-settings.js")
    assert "packageSays" in body, "the notice and the error line named the same missing package"


def test_adapt_names_the_empty_sources_in_one_line():
    body = _js("settings-controls-adapt.js")
    assert "Nothing yet from" in body and "none.join" in body


def test_the_nightly_check_sits_with_the_other_things_that_may_run():
    pane = _pane("memory")
    group = pane.split('id="learned-switches-group"', 1)
    assert 'id="pref-learned-audit"' in group[-1].split("</details>", 1)[0]


def test_every_form_field_in_settings_has_a_name_you_can_still_see_once_it_is_filled():
    """A placeholder was the only name of twelve fields, and it goes at the first letter typed."""
    for name in ("persona-name", "persona-prompt", "skill-name", "skill-description", "skill-prompt", "guide-name",
                 "guide-when", "guide-body", "guide-examples", "template-name", "template-description",
                 "template-body", "memory-new", "llm-base-url", "custom-model-name", "hf-token-models",
                 "mcp-client-name", "mcp-client-cats", "mcp-client-tags", "mcp-client-password", "mcp-use-name",
                 "mcp-use-command"):
        label = re.search(rf'<label([^>]*)for="{name}"', HTML)
        assert label, name
        assert "visually-hidden" not in label.group(1), name


def test_a_form_ends_in_its_button():
    """Make a link sat beside the first of five fields it reads."""
    pane = _pane("tools")
    assert pane.index('id="mcp-client-writes"') < pane.index('id="mcp-client-create"') < pane.index('id="mcp-client-made"')


def test_the_backend_answers_under_connect():
    pane = _pane("models")
    assert pane.index('id="llm-provider-apply"') < pane.index('id="llm-provider-status"') < pane.index('id="local-only-ai"')
    assert pane.index('data-fold-key="models-model-backend" open') < pane.index('id="xn-needle"')


def test_a_skills_facts_have_their_own_line_on_a_phone():
    """No separator is left hanging at the end of a wrapped line."""
    phone = LAZY_CSS.split("#settings-modal .skill-row::before {", 1)[1][:600]
    assert "flex: 0 0 100%" in phone.split("}", 1)[0]
    assert "content: none" in phone.split(".item-fact::after {", 1)[1].split("}", 1)[0]


def test_what_a_model_is_reads_as_words_not_code():
    rule = LAZY_CSS.split("#settings-searchindex .extras-meta {", 1)[1].split("}", 1)[0]
    assert "font-family: inherit" in rule


def test_the_microphones_switches_share_the_rows_edge():
    rule = LAZY_CSS.split("#mic-settings-controls > :is(.setting-row, .setting-check) ~ .setting-check:has(> input[", 1)[1].split("}", 1)[0]
    assert "background-size: 100% 1px" in rule and "border-inline-width: 0" in rule


def test_a_long_list_of_sessions_waits_behind_one_press():
    """Forty-six rows of "Chrome on Linux" pushed Other devices off the page."""
    body = _js("settings-controls-lan.js").split("async function renderSessions()", 1)[1].split("\n  }\n", 1)[0]
    assert "keepRowsShort(list, 6)" in body
    assert "`Show ${rest.length} more`" in _js("settings-pane-tools.js").split("function keepRowsShort(", 1)[1]


def test_the_settings_file_row_has_one_question_mark():
    """A hint over 90 characters becomes a second '?' beside the row's own."""
    row = _pane("data").split('id="settings-file-export"', 1)[0].rsplit('<small class="muted">', 1)[1].split("</small>", 1)[0]
    assert len(row) <= 90


def test_a_press_rows_hint_runs_the_full_width_on_a_phone():
    """Beside a long button the hint was a 144px column of three-word lines."""
    rule = LAZY_CSS.split(".setting-row.is-act > .setting-label > small {", 1)[1].split("}", 1)[0]
    assert "grid-column: 1 / -1" in rule


def test_a_head_of_no_height_does_not_float_its_buttons_over_the_page():
    """On a phone the title goes and the dock shrinks to nothing; sticky, its "Expand all" stood over the rows."""
    rule = LAZY_CSS.split("h3.jump-echo:only-child):has(> .dock-actions) {", 1)[1].split("}", 1)[0]
    assert "position: static" in rule and "height: 0" in rule


def test_packages_has_a_page_title_and_its_groups():
    """Its one fold wore the page's name, so the page had no head, no jump row and no Collapse all."""
    pane = _pane("extras")
    assert pane.index('data-dock-name="settings-extras"') < pane.index('id="extras-tabs"') < pane.index('id="extras-bundles"')
    #: "Running code" joined with core/runtable.py's summary (L-general-4516): three groups became four.
    groups = ["bundles", "packages", "dictation", "run"]
    assert re.findall(r'data-fold-key="extras-(\w+)"', pane.split("</nav>", 1)[1]) == groups
    #: The jump row names them in the order they stand on the page.
    assert re.findall(r'data-fold-key="extras-(\w+)"', pane.split("</nav>", 1)[0]) == groups


def test_the_three_longest_help_texts_stay_short():
    """They ran 330 to 616 words in a popover 280px tall; the Guide's topics hold the detail."""
    html = "".join(_pane(name) for name in ("tools", "appearance", "account"))
    for ident in ("mcp-config-help", "desktop-companion-help", "lan-help"):
        body = html.split(f'id="{ident}"', 1)[1].split(">", 1)[1].split("</div>", 1)[0]
        assert len(re.sub(r"<[^>]+>", " ", body).split()) <= 250, ident


def test_a_guide_answer_opens_on_its_first_line():
    """The list was held at its end, so a long answer opened on its last paragraph."""
    follow = _js("help-chat.js").split("function helpChatFollow(", 1)[1].split("\n}\n", 1)[0]
    assert "Math.min(top - 8, list.scrollHeight - list.clientHeight)" in follow
    assert "helpChatReaderMoved(list)" in follow
    stream = _js("help-chat-stream.js")
    assert "keepAtBottom" not in stream and "scrollTop = list.scrollHeight" not in stream


def test_the_tour_toast_does_not_cover_the_first_steps():
    offer = _js("onboarding.js").split("function offerTour()", 1)[1].split("\n  }\n", 1)[0]
    assert offer.index(".first-steps") < offer.index("toastAction(")
    assert '"first-steps-tour"' in _js("first-run.js")


def test_a_phone_tour_starts_at_the_phones_own_tabs():
    tabs = _js("tour-sections.js").split('target: "#phone-tab-dock"', 1)[1].split("},", 1)[0]
    assert "under More" in tabs and "(max-width: 599.98px)" in tabs


def test_a_finished_tasks_logs_button_shows_at_rest():
    rule = LAZY_CSS.split("#settings-modal #task-history .entry-actions {", 1)[1].split("}", 1)[0]
    assert "opacity: 1" in rule


def test_a_switchs_question_mark_stands_beside_its_name():
    """Loose in a column flex it took a line of its own on a phone (Offline lock)."""
    for label in re.findall(r'<label class="setting-check"[^>]*>.*?</label>', HTML, re.S):
        if "data-help-for" in label and "<small" in label:
            #: Beside it by the label's own grid (settings-controls-lazy.css: the '?' is
            #: column 2 of the words' row), or, for one a script moves in, by its hint row.
            assert "setting-hint-row" in label or "graph-help-toggle" in label, label[:200]
