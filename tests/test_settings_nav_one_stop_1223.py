"""L-ui-modernisation-3122: the Settings page list is one Tab stop; the arrows walk it."""

from __future__ import annotations

from tests._app_js import frontend_text
from tests._js_run import function, run


def test_showing_a_page_leaves_one_stop() -> None:
    stands = """
    const buttons = ["general", "data", "about"].map((section) => ({
      dataset: { section }, tabIndex: 0, ariaCurrent: "page",
      classList: { on: true, toggle(name, on) { if (name === "active") this.on = on; } } }));
    const document = { querySelectorAll: () => buttons };
    const showSettingsSection = {};
    """
    seen = run(function("settings.js", "showSettingsSection.markNav"), stands,
               'showSettingsSection.markNav("data"); return buttons.map((b) => [b.tabIndex, b.ariaCurrent, b.classList.on]);')
    assert seen == [[-1, None, False], [0, "page", True], [-1, None, False]]


def test_a_filtered_list_keeps_a_stop() -> None:
    text = frontend_text("settings-pane-tools.js")
    assert text.count("oneTabStop(buttons);") == 2
