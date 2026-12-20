"""Source text: the palette registry is JS, so aliases are read from its text."""
from tests._app_js import frontend_text

ROWS = {
    "New sketch": "quick sketch",
    "Write a note from rough thoughts": "writing room",
    "Statistics": "what you use",
    "Settings, Account & security": "recovery key",
    "Customise the dashboard": "customize",
}


def test_features_are_found_by_their_own_names():
    text = frontend_text("js/app-features.js")
    for label, alias in ROWS.items():
        line = next(ln for ln in text.splitlines() if f" {label}\"" in ln and "label:" in ln)
        assert alias in line, (label, alias)
