"""Source text: the tick's hit target and the count's filter exist only in a laid out page, and this suite has no browser.

The server side of the same feature is covered by behaviour in
`test_tidy_shelves.py`.
"""

from __future__ import annotations

from pathlib import Path


def test_the_screen_counts_and_offers_what_the_server_will_do():
    css = Path("frontend/css/tidy-lazy.css").read_text(encoding="utf-8")
    tick = css.split(".shelf-tick {", 1)[1].split("}", 1)[0]
    assert "var(--target-min)" in tick
    js = Path("frontend/js/tidy-shelves.js").read_text(encoding="utf-8")
    assert 'toLowerCase() !== "uncategorised"' in js
    assert "waiting for your tick" in js
