"""Source text: the order of a row's states and what its menu holds are markup built in
the browser, which pytest has none of; the real page was driven by a one-off sweep on
2026-12-22 (CHANGELOG). The server's half (the lock, the status) is asserted by calling it.

Settings, Packages on what came with the app (LEDGER 2900): its own state, its own
menu, and no install or removal that would not mean anything."""

from __future__ import annotations

from pathlib import Path

import pytest

from tessellate.ai.help_topics_more_gaps import GAPS_TOPICS
from tessellate.core import deps, egress
from tests import _bundled
from tests._app_js import index_html_text


ROOT = Path(__file__).resolve().parents[1]
JS = (ROOT / "frontend/js/settings-packages.js").read_text(encoding="utf-8")
CHOICES = (ROOT / "frontend/js/embed-choices.js").read_text(encoding="utf-8")


def _fn(name: str, source: str = JS) -> str:
    start = source.index(f"function {name}(")
    return source[start : source.index("\n  }\n", start)]


def test_the_row_says_it_comes_with_the_app_before_it_says_installed():
    row = _fn("packagesRow")
    assert "title.appendChild(packagesHereChip(extra));" in row
    state = _fn("packagesHereChip")
    assert state.index("extra.off") < state.index("extra.bundled") < state.index("ph:check-circle Installed")
    assert 'chip("ph:check-circle Comes with the app", "item-label is-ok")' in state
    assert 'chip("ph:minus-circle Turned off", "item-label")' in state
    #: Version, size and licence stay on a row that is turned off: it is still there.
    assert "const facts = packagesHere(extra)" in row
    assert "Boolean(extra.installed || extra.bundled)" in JS


def test_its_menu_turns_it_off_or_on_checks_and_replaces():
    menu = _fn("packagesBundledItems")
    for words in ("Turn off", "Turn on", "Check for a newer version", "Remove your own copy"):
        assert words in menu, words
    assert "body.offline_lock" in menu
    assert "extra.own_copy" in menu
    assert 'openSettingsModal("searchindex")' in menu


def test_a_check_only_runs_on_a_press():
    assert JS.count("/newer`") == 2, "one check and one update, both in packagesCheckNewer"
    check = _fn("packagesCheckNewer")
    assert check.index("/newer`") < check.index("confirmDialog(") < check.rindex("/newer`")
    assert "packagesCheckNewer(" not in _fn("renderExtras")


def test_bulk_actions_leave_it_alone():
    can = _fn("packagesCan")
    assert 'if (extra.bundled && action !== "uninstall") return false;' in can
    assert "if (extra.bundled && !extra.own_copy) return null;" in _fn("packagesPick")


def test_the_list_says_when_the_offline_lock_is_on(client):
    before = client.get("/extras").json()
    assert before["offline_lock"] is False
    egress.set_offline_lock(True)
    try:
        locked = client.get("/extras").json()
        assert locked["offline_lock"] is True
    finally:
        egress.set_offline_lock(False)


def test_search_and_index_says_it_too():
    row = _fn("embedStateChip", CHOICES)
    assert row.index("choice.bundled") < row.index("ph:hard-drives Downloaded")
    assert 'chip("ph:check-circle Comes with the app", "item-label")' in row
    assert "nothing is downloaded" in _fn("embedChoiceUse", CHOICES)


@pytest.mark.parametrize("off", [True, False])
def test_the_status_tells_turned_off_from_never_allowed(client, tmp_path, monkeypatch, off):
    _bundled.lay_out(monkeypatch, tmp_path)
    deps.get_config().set_preference("bundled_off", ["semantic"] if off else [])
    status = client.get("/models/status").json()
    assert status["semantic_turned_off"] is off


def test_missing_files_are_on_the_row_with_a_way_to_fetch_them():
    assert "Files missing" in _fn("packagesHereChip")
    items = _fn("packagesBundledItems")
    assert "extra.damaged" in items and "Download the missing files" in items
    assert "packagesFetchMissing" in items and "locked || busy" in items.split("Download the missing files")[1][:60]
    #: The screen keeps itself up to date while a model comes, as it does for a package.
    assert "body.model_downloading" in _fn("packagesPollAgain") and "packagesPollAgain(body)" in _fn("renderExtras")
    assert '"/embedding-models/bge-small/download"' in _fn("packagesFetchMissing")


def test_the_help_and_the_guide_say_what_comes_with_the_app():
    html = " ".join(index_html_text().split())
    guide = next(topic["body"] for topic in GAPS_TOPICS if topic["id"] == "app-packages")
    for words in ("Comes with the app", "Check for a newer version", "Turn off", "Files missing"):
        assert words in html, words
        assert words in guide, words
