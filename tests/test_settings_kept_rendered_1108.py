"""L-general-1108: a closed Settings window is skipped, not discarded. `display: none` dropped the style and
layout of ~4,000 elements, so every open restyled about 400 of them and every close detached them again
(4x CPU, w-general9 trace: open style 120-186 ms to 73-109, close 95-123 to 68-102). The window stays out of
sight, out of the hit test and out of the focus order by `visibility: hidden`.

Source text: the cost is a browser rendering trace, which no unit test can run; the sweep is named in CHANGELOG."""

from __future__ import annotations

import re

from tests._css_paths import css_text


def _rule() -> str:
    css = re.sub(r"/\*.*?\*/", "", css_text(), flags=re.S)
    found = re.search(r"#settings-modal\.hidden\s*\{([^}]*)\}", css)
    assert found, "no #settings-modal.hidden rule"
    return found.group(1)


def test_closed_settings_is_skipped_not_discarded():
    body = _rule()
    assert "content-visibility: hidden" in body
    assert "display" not in body, "the window keeps the overlay's own display"


def test_the_hidden_utility_leaves_settings_alone_and_keeps_its_weight():
    css = re.sub(r"/\*.*?\*/", "", css_text(), flags=re.S)
    assert re.search(r"\.hidden:where\(:not\(#settings-modal(?:, \.page-ahead)?\)\)\s*\{\s*display: none !important;", css)


def test_closed_settings_is_out_of_sight_and_out_of_reach():
    assert "visibility: hidden" in _rule()
