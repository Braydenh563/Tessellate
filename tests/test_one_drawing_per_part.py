"""Source text: pytest has no layout engine (`heads.js rest` measures the looks); what is kept here is that each part has one rule.
One part is drawn one way (docs/DESIGN.md, Sizes, Type, "At rest"; L-ui-modernisation-6955): one overflow glyph, one size for
the name of a thing, a select's look from its place, one no-model notice.
"""

from __future__ import annotations

import re
from pathlib import Path

from tests.test_ui_recipes import _css_all

FRONT = Path(__file__).resolve().parent.parent / "frontend"


def _bodies(selector: str) -> str:
    """Every declaration block whose selector list names exactly this selector."""
    css = re.sub(r"/\*.*?\*/", "", _css_all(), flags=re.S)
    return " ".join(body for sels, body in re.findall(r"(?:(?<=[{}])|\A)([^{}]+)\{([^{}]*)\}", css) if selector in [s.strip() for s in sels.split(",\n")])


def test_the_overflow_glyph_is_one() -> None:
    for path in [FRONT / "index.html", *sorted(FRONT.glob("surfaces/*.html")), *sorted(FRONT.glob("js/*.js"))]:
        text = path.read_text(encoding="utf-8")
        assert not re.search(r"\bph[-:]dots-three-vertical\b|vertical: true \}", text), f"{path.name} draws a second overflow glyph"


def test_the_name_of_a_thing_is_one_size() -> None:
    for name in (".reminder-text", ".timeline-row-title", ".contents-row .contents-label"):
        assert "font-size: var(--text-lg)" in _bodies(name), name


def test_a_select_in_a_bar_or_a_head_is_the_bars_inset() -> None:
    for bar in (".dock", ".ask-header-actions", ".ask-composer", ".timeline-daystrip-head", ".chat-dock-controls"):
        body = _bodies(f"{bar} .select-shell > .select-opener")
        assert "background: var(--field-inset)" in body and "border: 1px solid transparent" in body, bar
        assert "background: transparent" not in body, bar


def test_the_no_model_notice_is_one_drawing() -> None:
    css = _css_all()
    assert ".chat-dock > .ai-offline-note.notice" not in css, "the chat's was a bare line"
    assert ".chat-dock .ai-offline-split" not in css, "and its button had no edge"
