"""A file row's Text button shows the text.

The row's reading is a `div`, which never has `open`, so the closed-`details`
rule hid its body for good and the button opened an empty strip
(`scratchpad/ui-sweeps/uitrio.js`, 289: 0 lines).
"""

import re

from tests._app_js import frontend_text
from tests._css_paths import css_text


def test_only_a_details_reading_is_hidden_for_being_closed():
    assert 'createElement(image._isImage ? "details" : "div")' in frontend_text("library.js")
    selectors = re.findall(r"[^\s{},]*\.library-image-reading:not\(\[open\]\)", css_text())
    assert selectors == ["details.library-image-reading:not([open])"]
