"""Source text: the silent check must not call the builder, an absence in the code; the boot timing it saves was measured in a browser.

L-ui-modernisation-319: the silent startup update check must not build the Settings surface.

`$` builds the surface that holds an id it cannot find; the check read Settings' two elements with it, so
the first boot after the lazy `updates` file loaded spent 284 ms (median, 4x CPU) building Settings from
that script's onload. The silent check reads what is already in the page, and About's open applies the
last result to the apply button instead.
"""

from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
JS = (ROOT / "frontend" / "js" / "update-dialogs.js").read_text(encoding="utf-8")
ABOUT = (ROOT / "frontend" / "js" / "settings-controls-about.js").read_text(encoding="utf-8")


def _check() -> str:
    start = JS.index("async function checkForUpdate(")
    return JS[start : JS.index("\n}\n", start)]


def test_the_silent_check_reads_settings_elements_without_building_them():
    body = _check()
    assert 'const get = silent ? (id) => document.getElementById(id) : $;' in body
    assert 'get("update-check-status")' in body and 'get("update-apply-now")' in body
    assert '$("update-' not in body


def test_about_applies_the_last_check_to_the_apply_button():
    assert "checkForUpdate.last = result;" in _check()
    assert 'checkForUpdate.last?.update_available && checkForUpdate.last.can_auto_apply' in ABOUT
