"""Settings, 2026-12-22: the design pass's behaviour and shape, page by page.

Source text: Settings is markup in a lazy template and classic scripts with no build, so the wiring is read from the
source; what it renders was measured in a browser at 1440, 1024 and 390.
"""

from __future__ import annotations

import re
from pathlib import Path

FRONTEND = Path(__file__).resolve().parents[1] / "frontend"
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
    body = _js("settings-sections.js").split("function fillSettingsSection(name)", 1)[1][:600]
    assert "collapseLongSettingHints($(`settings-${name}`))" in body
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
