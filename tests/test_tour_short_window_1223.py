"""On a short window the tour's card is narrow, so it stands beside its control (L-ui-modernisation-3000)."""

import re

from tests._css_paths import css_glob_text


def test_a_short_window_narrows_the_card():
    assert re.search(r"@media \(min-width: 600px\) and \(max-height: 480px\) \{\s*\.tour-card \{\s*width: min\(12rem,", css_glob_text())
