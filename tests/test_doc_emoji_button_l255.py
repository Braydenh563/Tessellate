"""Source text: the button's click opens a picker that needs the running app, so this pins the source. L-documents-255: the formatting bar has an emoji button that opens the one icon picker (measured in the app:
a 32 px button after Link opens `.icon-picker-list`); `:name` completion already existed (documents-prose.js)."""
from pathlib import Path


def test_the_formatting_bar_carries_the_emoji_button():
    html = Path("frontend/index.html").read_text(encoding="utf-8")
    bar = html.split('id="doc-toolbar"', 1)[1].split('id="doc-toolbar-insert"', 1)[0]
    assert 'data-md="emoji"' in bar and 'aria-label="Emoji or icon"' in bar
    assert ":emoji:` shortcodes" in Path("frontend/js/documents-prose.js").read_text(encoding="utf-8")
