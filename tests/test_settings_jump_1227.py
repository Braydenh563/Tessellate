"""A setting opened by a link stands still once it is there (found by the Mac run of 2026-12-27: a press on Forget PIN was
let go over the field above it, because the pane was still moving)."""

from tests._app_js import JS_DIR


def _body(file: str, start: str, end: str) -> str:
    js = (JS_DIR / file).read_text(encoding="utf-8")
    at = js.index(start)
    return js[at:js.index(end, at)]


def test_the_jump_to_a_setting_waits_for_the_models_only_where_they_are():
    body = _body("settings.js", "async function openSettingsModal(", "openSettingsModal.models = ")
    jump = body.index("settingLandOn(scrollToId)")
    assert body.index("closest(\"#settings-models\")) await listed") < jump
    assert "await openSettingsModal.models()" not in body
    assert body.index("await listed;", jump) > jump, "a caller that waits for the window still finds it whole"


def test_the_account_facts_keep_their_room_until_the_new_ones_are_ready():
    body = _body("settings-controls-panes.js", "async function renderAccount()", "function renderPinSettings")
    assert body.rindex("clearSkeletons(facts)") > body.index("await recoveryAccountRow(info)")
    assert body.rindex("clearSkeletons(facts)") > body.index("facts.replaceChildren(...rows")


def test_a_window_still_loading_is_never_taller_than_it_may_be():
    body = _body("page-outline.js", "function standTall(", "function drawLive(")
    assert "Math.min(most," in body and "maxHeight" in body
