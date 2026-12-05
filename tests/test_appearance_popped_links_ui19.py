"""Source text: "Finish the Appearance panel leftovers: deep links, door, search, peek."

L-ui-modernisation-19, from appearance-1435.md: "Deep links while popped out
... lands on Settings' 'Appearance is open in its own panel' note, not on the
control; it should focus the control in the panel" and "Settings' search index
... while the panel holds them they find nothing in Settings. Searching a
setting while popped out should open the panel at that setting." Driven at
1440: a link to #ui-motion-toggle and a search for "motion" both focus the
control inside the panel's visible body with Settings closed."""

from tests._app_js import frontend_text

JS = frontend_text("settings.js")
FIND = frontend_text("settings-find.js")


def _body(name: str, text: str = JS, size: int = 2400) -> str:
    start = text.index(name)
    return text[start : start + size]


PANEL = frontend_text("appearance-panel.js")


def test_a_link_into_appearance_lands_in_the_panel_before_the_window_opens() -> None:
    # Ported to the other branch's shape (merge of PR 227): the panel's own `reveal`
    # takes the control, so the check reads the popped panel, not a body class.
    body = _body("async function openSettingsModal(", size=4000)
    popped = body.index("window.openAppearancePanel?.reveal?.($(scrollToId))")
    # Before the window opens, not before the body is built: the control lookup reads the
    # lazy body, so `surfaceBuild("settings")` comes first (327e9480, the settings build order).
    assert body.index('surfaceBuild("settings")') < popped
    assert popped < body.index('$("settings-modal").classList.remove("hidden")')
    assert "return" in body[popped:popped + 80]
    reveal = _body("function appearanceReveal(el)", PANEL)
    assert 'el?.closest("#appearance-panel")' in reveal and "flashRevealed(target)" in reveal


def test_the_search_reads_the_panel_and_opens_a_row_there() -> None:
    scan = _body("function settingRowsScan()", FIND)
    assert '"#settings-modal .settings-section, #appearance-panel .appearance-panel-body"' in scan
    row = _body("function openSettingRow(row)", FIND)
    assert "window.openAppearancePanel?.reveal?.(row.el)) return;" in row
    reveal = _body("function appearanceReveal(el)", PANEL)
    assert "closeSettingsModal()" in reveal
