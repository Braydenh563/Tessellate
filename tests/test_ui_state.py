"""The interface's own settings survive a shell that loses localStorage (§35E).

Reported as two bugs, *"the theme resets to default on every start"* and
*"onboarding shows every time"*, and §35E guessed correctly that they were
one: both were stored in `localStorage` and nowhere else, and the desktop shell
does not reliably persist it. pywebview is a different browser with its own
profile, and if that profile is not stable across launches then everything kept
there is something the app forgets.

The fix is a mirror rather than a move. The browser still writes localStorage
first: it is synchronous, it works with the server unreachable, and it is what
every existing appearance read already goes through, and the server keeps a
copy that is seeded back when the local one is empty. These tests cover the
server half; the frontend half is `watchMirroredUiKeys` and
`seedUiStateFromServer` in app.js.
"""

from __future__ import annotations

import pytest
from tests._app_js import JS_DIR, app_js_text

from tessellate.api.routes_settings import UI_VALUE_MAX


def test_ui_state_round_trips(client):
    state = {"theme": "dark", "palette": "ocean", "onboardingDone": "1"}
    client.put("/preferences", json={"ui_state": state})
    assert client.get("/preferences").json()["ui_state"] == state


def test_ui_state_starts_empty_rather_than_missing(client):
    """The frontend reads `prefsCache.ui_state` unconditionally. An absent key
    would be an exception on a brand-new notebook, which is the one install
    where nothing has ever been saved."""
    assert client.get("/preferences").json()["ui_state"] == {}


def test_updating_one_setting_replaces_the_whole_map(client):
    """The browser always sends every watched key it has, so the map is a
    snapshot rather than a patch, which is what makes *clearing* a setting
    (falling back to the system theme) survive a restart as well as setting
    one does."""
    client.put("/preferences", json={"ui_state": {"theme": "dark", "font": "serif"}})
    client.put("/preferences", json={"ui_state": {"font": "serif"}})
    assert client.get("/preferences").json()["ui_state"] == {"font": "serif"}


def test_ui_state_does_not_disturb_other_preferences(client):
    client.put("/preferences", json={"recycle_bin_days": 7})
    client.put("/preferences", json={"ui_state": {"theme": "dark"}})
    body = client.get("/preferences").json()
    assert body["recycle_bin_days"] == 7
    assert body["ui_state"] == {"theme": "dark"}


@pytest.mark.parametrize(
    "bad",
    [
        {f"key{n}": "x" for n in range(81)},        # too many keys
        {"theme": "x" * (UI_VALUE_MAX + 1)},                        # one value too long
        {"k" * 41: "dark"},                          # one key too long
    ],
)
def test_an_unbounded_ui_state_is_refused(client, bad):
    """A preferences file that can be grown without limit from the browser is
    a way to fill a disk. Nothing the interface stores here is ever large."""
    refused = client.put("/preferences", json={"ui_state": bad})
    assert refused.status_code == 422


def test_a_long_value_goes_whole_or_not_at_all(client):
    """Your own character and a sheet of custom CSS reach the next browser whole (L-general-8500, L-general-9800): the
    copy used to cut every value at 400 characters, half a stylesheet on the second browser."""
    import re

    js = app_js_text()
    assert int(re.search(r"const UI_VALUE_MAX = (\d+);", js).group(1)) == UI_VALUE_MAX
    body = js.split("function uiStatePayload()", 1)[1].split("\n}", 1)[0]
    assert ".slice(" not in body and "UI_VALUE_MAX" in body
    css = ".card { color: red; }" * 60
    client.put("/preferences", json={"ui_state": {"custom-css": css}})
    assert client.get("/preferences").json()["ui_state"]["custom-css"] == css
    extras = js.split("const MIRRORED_UI_EXTRAS = [", 1)[1].split("];", 1)[0]
    assert '"avatar-buddy-custom"' in extras
    assert "nameMarkBuddyCustomReset" in js.split("function applyRestoredLook()", 1)[1].split("\n}", 1)[0]


def test_the_frontend_watches_the_keys_it_promises_to(client):
    """The list is the contract: adding a key to MIRRORED_UI_KEYS is the whole
    of making a new setting persistent, and the reported two are the reason
    this exists."""
    import re

    source = app_js_text()
    # The watched list is the look's own keys plus these extras, derived, not
    # a second hand-written copy. The first draft *was* a copy and guessed two
    # key names wrong, which would have left the background art as the one
    # setting that still did not survive a restart.
    extras = re.search(r"const MIRRORED_UI_EXTRAS = \[(.*?)\];", source, re.S)
    assert extras, "MIRRORED_UI_EXTRAS not found in app.js"
    assert "onboardingDone" in extras.group(1)
    assert "return [...LOOK_KEYS, ...MIRRORED_UI_EXTRAS].filter(" in source, (
        "the appearance half of the watched list must be derived from "
        "LOOK_KEYS rather than re-typed"
    )
    # And `theme` reaches it through LOOK_KEYS → OVERRIDABLE_KEYS.
    overridable = re.search(r"const OVERRIDABLE_KEYS = \[(.*?)\];", source, re.S)
    assert overridable and '"theme"' in overridable.group(1)
    # And the watch has to be installed before anything can write one. Every
    # load now opens on Dashboard (user-requested: it used to restore
    # whichever tab was last active) rather than reading `activeTab` to
    # decide where to start, but the boot call still *writes* it via
    # `revealTab`'s own `localStorage.setItem`, so the ordering still matters.
    # (The boot call used to be `switchTab("dashboard")` directly; it's
    # `revealTab` now, switchTab's DOM-only half, so the boot doesn't fire
    # renderDashboard()'s fetches before a token exists. See its own comment
    # in app.js for the full story.)
    assert "watchMirroredUiKeys();" in source
    # `\nrevealTab("dashboard");` (unindented, right after a newline) is the
    # boot call specifically.
    assert source.index("watchMirroredUiKeys();") < source.index(
        '\nrevealTab("dashboard");'
    ), "the watch must be installed before the boot revealTab writes activeTab"


def test_every_appearance_row_follows_the_person_or_is_the_machines():
    """WORLD_CLASS 25f, LEDGER L670: each Appearance row is mirrored to the
    notebook (so a second browser gets it) unless it is the machine's: sizes
    and places (`DEVICE_ONLY_KEYS`) and performance mode. Driven in two real
    browsers on 2026-11-21: 31 of 31 mirrored rows reached the second one."""
    import re

    source = app_js_text()

    def quoted(name: str) -> set[str]:
        body = re.search(rf"const {name} = \[(.*?)\];", source, re.S).group(1)
        return set(re.findall(r'"([^"]+)"', body))

    rows_source = (JS_DIR / "settings-rows.js").read_text(encoding="utf-8")
    rows = re.search(r"const LOOK_ROWS = \[(.*?)\n\s*\];", rows_source, re.S).group(1)
    keys = set(re.findall(r'\{ key: "([^"]+)"', rows))
    device = quoted("DEVICE_ONLY_KEYS")
    mirrored = (quoted("OVERRIDABLE_KEYS") | {"bgArt"} | quoted("MIRRORED_UI_EXTRAS")) - device
    assert len(keys) > 30
    assert keys - mirrored - device == {"perf"}
