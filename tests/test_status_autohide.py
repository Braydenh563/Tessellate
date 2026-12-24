"""Source text: the rule is CSS and the hook is a media query, so the tests read the files. L-ui-modernisation-640: the status bar hides on short screens and by setting."""
from pathlib import Path

CSS = Path("frontend/css/status-hide.css").read_text()
JS = Path("frontend/js/status-bar.js").read_text()
SETTINGS = Path("frontend/surfaces/settings.html").read_text()
ROWS = Path("frontend/js/settings-rows.js").read_text()


def test_short_screen_hides_and_setting_hides():
    assert "(min-width: 600px) and (max-height: 649.98px)" in JS
    assert 'prefs.get("status-autohide", "off") === "on"' in JS
    assert ':root[data-status-hide="on"] {\n  --status-bar-h: 0px;' in CSS
    assert "position: fixed" in CSS.split('[data-status-hide="on"] #status-bar {')[1][:200]


def test_bar_drops_in_on_hover_and_focus():
    assert '#status-bar:is(:hover, :focus-within' in CSS


def test_hidden_bar_keeps_a_height_of_its_own():
    """`--status-bar-h` is 0 while it hides, and the bar took its height from it: 1px, dropping in showed nothing (measured 399 to 400 at 640x400)."""
    body = CSS.split('[data-status-hide="on"] #status-bar {')[1].split("}")[0]
    assert "height: calc(var(--status-h) + var(--space-3));" in body
    assert "z-index: calc(var(--layer-bar) - 1);" in body, "the closed drawer's edge covered the AI dot at 640"
    assert "@media (hover: none)" in CSS and '$("status-bar").tabIndex = -1;' in JS, "a finger sets no hover: a tap focuses the bar"


def test_settings_toggle_wired():
    assert 'id="status-autohide-toggle"' in SETTINGS
    assert '"status-autohide-toggle"' in ROWS


def test_search_field_focus_ring_is_the_two_px_ring():
    """L-ui-modernisation-485: a search well's focus ring is the app's 2 px accent ring, not a 1 px one."""
    css = Path("frontend/css/04-chat-dock-appearance.css").read_text()
    block = css.split(".search-field:focus-within {")[1].split("}")[0]
    assert "outline: 2px solid var(--accent)" in block


def test_tab_switch_and_reminders_are_announced():
    """L-general-689: the live region says the page landed on and the reminders count."""
    nav = Path("frontend/js/navigation-tabs.js").read_text()
    assert 'announce(`${tabLabel} page`' in nav
    assert 'announce(`Reminders: ${nounCount(openRows.length, "open reminder")}`' in Path("frontend/js/shell-reminders.js").read_text()


def test_status_list_redraw_keeps_the_hide_row():
    """`renderStatusBarSettings` redraws `#status-bar-items`: the hide row stands above that box, or settings-rows.js throws at load."""
    page = Path("frontend/surfaces/settings.html").read_text()
    box = page.index('<div id="status-bar-items"')
    assert page.index('id="statusbar-help"') < page.index('id="status-autohide-toggle"') < box
    data = Path("frontend/js/settings-controls-data.js").read_text()
    body = data.split("function renderStatusBarSettings()")[1].split("\n  }\n")[0]
    #: The clock's row is the one still inside it, so it is put back.
    assert '"status-bar-clock-toggle"' in body.split("box.replaceChildren()")[0]
    assert "box.append(...fixedLabels)" in body
