"""Source text: a Settings pane switch records a history entry (`history.pushState`), and the browser
saves the form state of every control in the document into that entry, on the click's own frame.
Settings holds about 580 of the app's 690 controls; each costs on the order of 20 microseconds, so
a switch paid 13 to 15 ms at 4x CPU for it (the setswitch sweep, L-ui-modernisation-1366).
A control with `autocomplete="off"` is left out of that save (and every pane is filled by script,
so a restored value was never wanted); the pane's controls get it before the entry is recorded."""

from __future__ import annotations

import re
from pathlib import Path

JS = (Path(__file__).resolve().parents[1] / "frontend" / "js" / "settings.js").read_text(encoding="utf-8")


def _switch_body() -> str:
    start = JS.index("function showSettingsSection(")
    return JS[start : JS.index("\n}\n", start)]


def test_the_pane_is_marked_before_the_history_entry_is_recorded():
    body = _switch_body()
    mark = body.index("settingsPaneKeepsNoFormState(")
    assert mark < body.index('recordTabVisit("settings", name)')


def test_the_helper_leaves_passwords_and_set_autocomplete_alone():
    helper = JS[JS.index("function settingsPaneKeepsNoFormState(") :]
    helper = helper[: helper.index("\n}\n")]
    assert "autocomplete" in helper
    assert re.search(r":not\(\[autocomplete\]\)", helper)
    assert ":not([type=password])" in helper
    assert '"off"' in helper
