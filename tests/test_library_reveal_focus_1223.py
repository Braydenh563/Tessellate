"""L-ui-modernisation-3252: opening Archived notes or the bin puts the keyboard on the list's chip."""

from tests._app_js import frontend_text


def test_the_bin_and_archived_reveals_take_the_focus():
    text = frontend_text("reveal-targets.js")
    for key in ("library-bin", "library-archived"):
        entry = text.split(f'    "{key}": {{')[1].split("built:")[0]
        assert "focus: true" in entry, key
