"""L-ui-modernisation-3121: a Settings pane whose read failed offers Try again where it says so."""

from __future__ import annotations

import pytest

from tests._app_js import frontend_text

#: (file, the words or field the failure branch draws, what Try again reads again)
PLACES = [
    ("settings-controls-panes.js", "Couldn't read the account state.", "renderAccount"),
    ("settings-exports.js", "The exports folder could not be read.", "renderExportsList"),
    ("status-settings.js", "slow: \"The model server is slow to answer.", "refreshModelStatus"),
    ("settings-controls-about.js", "const aboutHealth = ", "refreshAboutPane"),
    ("settings-controls-maintenance.js", "Couldn't read this computer's state.", "renderMaintenance"),
    ("settings-rows.js", "async function paintSync(request)", "paintSync"),
]


@pytest.mark.parametrize(("name", "failure", "again"), PLACES)
def test_a_failed_read_offers_try_again(name: str, failure: str, again: str) -> None:
    text = frontend_text(name)
    at = text.index(failure)
    near = text[at : at + 1400]
    button = near.find("Try again")
    assert button >= 0, f"{name}: no Try again after {failure!r}"
    assert again in near[button : button + 300], f"{name}: Try again does not run {again}"
