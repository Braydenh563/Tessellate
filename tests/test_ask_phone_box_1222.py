"""Source text: on a phone the end of the question is not under its Clear button, and a stopped answer leaves no blank card.

Below 600 px `#ask-clear` lies over the box's first line, and the field ran under it: the last letters typed and the
caret were hidden behind the icon. Stop before the first word left an empty tinted bar where the answer goes (chat
hunt, 2026-12-22, measured at 390x844).
"""

from __future__ import annotations

import re

from tests._css_paths import CSS_DIR


def _css(name: str) -> str:
    return re.sub(r"/\*.*?\*/", "", (CSS_DIR / name).read_text(encoding="utf-8"), flags=re.S)


def test_the_question_ends_before_its_clear_button():
    """Read from the stylesheet: nothing in this suite lays a page out."""
    css = _css("07-whiteboard-misc.css")
    clear = css.index("#ask-clear {")
    phone = css[css.rindex("@media (max-width: 599.98px)", 0, clear) : css.index("\n}", clear)]
    rule = re.search(r"\.ask-composer > #question:not\(:placeholder-shown\) \{([^}]*)\}", phone)
    assert rule and "padding-right" in rule.group(1), "the caret goes under the icon"
    assert clear > css.rindex(".ask-composer > #question:focus-visible"), "a tie with the shared rule is won by order"


def test_an_answer_with_nothing_in_it_is_not_drawn():
    """Read from the stylesheet: nothing in this suite lays a page out."""
    assert re.search(r"^\.answer:empty \{\s*display: none;", _css("01-forms-settings.css"), re.M)
