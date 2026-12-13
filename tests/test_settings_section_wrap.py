"""Source text: the wrapper copying helpers from the original function is a property of frontend JS globals, which pytest cannot run.

settings-controls.js replaces `showSettingsSection` with a wrapper; the
helpers settings.js hangs on the original (`.loadCurrencyRates`) must be
copied over, or opening Search and index throws "is not a function" (touch.js
at 390, L606)."""

from tests._app_js import with_pieces
from pathlib import Path

JS = Path(__file__).resolve().parent.parent / "frontend" / "js"


def test_wrapper_keeps_helpers_hung_on_the_original() -> None:
    controls = with_pieces("settings-controls.js")
    assert "Object.assign(showSettingsSection, show);" in controls
    assert "showSettingsSection.loadCurrencyRates = loadCurrencyRates;" in (JS / "settings-sections.js").read_text()
