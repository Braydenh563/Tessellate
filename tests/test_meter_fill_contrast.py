"""Source text: a bar's share is read by where its fill stops, so the fill stands 3 to 1 from its track (WCAG 1.4.11).
Measured in the browser (15 looks, 14 accents, both themes): `--accent` on `--border` fell to 2.5:1, `--accent-text`,
the accent already darkened or lightened for words, holds 3.3:1 or more. What is pinned is the colour each fill takes."""

import re
from pathlib import Path

import pytest

CSS = Path(__file__).resolve().parents[1] / "frontend" / "css"


@pytest.mark.parametrize(
    "sheet, fill",
    [
        ("reply-kit-lazy.css", "reply-meter-fill"),
        ("meetings-lazy.css", "mic-level-fill"),
        ("02-chat-graph.css", "evidence-signal-fill"),
        ("utilities-lazy.css", "clock-bar-fill"),
    ],
)
def test_a_fill_on_a_border_track_is_the_accent_for_words(sheet, fill):
    css = (CSS / sheet).read_text(encoding="utf-8")
    body = re.search(rf"\n\.{fill} \{{([^}}]*)\}}", css).group(1)
    assert "background: var(--accent-text);" in body
