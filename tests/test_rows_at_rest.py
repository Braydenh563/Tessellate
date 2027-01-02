"""Source text: pytest has no layout engine (`heads.js rest` measures it); what is kept here is the shared part and its callers.
Rows and cards are quiet at rest (DESIGN.md, "At rest"; L-ui-modernisation-6952).

A row or a card is a name and one line of facts. Its tick and its ⋯ are what there is to press; the rest comes on hover and
focus, moves nothing, and is in the ⋯ for a finger. A fact that is the same on every row is not drawn.
"""

from __future__ import annotations

import re
from pathlib import Path

from tests.test_ui_recipes import _css_all, _function_body

JS = Path(__file__).resolve().parent.parent / "frontend" / "js"


def _js(name: str) -> str:
    return (JS / name).read_text(encoding="utf-8")


def test_a_rows_quick_action_is_in_its_menu_too() -> None:
    body = _function_body(_js("sheets-selects.js"), "rowActions")
    assert 'classList.add("row-quick")' in body
    assert "kebabMenu(answer ? actions.slice(1) : actions, ariaLabel)" in body, "a finger has the ⋯ alone, so it lists every act"


def test_a_quick_action_waits_for_the_pointer_or_the_keyboard_and_moves_nothing() -> None:
    css = _css_all()
    rest = re.search(r"\n\.row-quick \{([^}]*)\}", css)
    assert rest and "opacity: 0" in rest.group(1)
    assert "display" not in rest.group(1) and "visibility" not in rest.group(1), "Tab reaches it, and its room is kept"
    shown = re.search(r"\n:is\(li, [^{]*\):is\(:hover, :focus-within\) \.row-quick \{([^}]*)\}", css)
    assert shown and "opacity: 1" in shown.group(1)
    touch = re.search(r"@media \(hover: none\), \(max-width: 599\.98px\) \{\s*\.row-quick \{([^}]*)\}", css)
    assert touch and "display: none" in touch.group(1)


def test_a_reminder_shows_its_tick_and_its_menu() -> None:
    row = _js("shell-reminders.js")
    assert 'button.classList.add("row-quick")' in row
    assert "vertical: true" not in _function_body(row, "reminderItem"), "one ⋯ in the app"


def test_a_skill_card_says_what_differs() -> None:
    card = _function_body(_js("library-create-skills.js"), "skillCard")
    assert '"Built-in"' not in card, "true of nearly every card: the filter names it once"
    assert "Never run" not in card
    assert '"ph:play Run"' in card and "runSkill(skill)" in card
    menu = "".join(line for line in card.splitlines() if "makeMenuItem(" in line)
    assert "ph:play Run" in menu, "Run is in the ⋯ for a finger"
    assert "ph:pencil-simple Edit" in menu


def test_an_age_every_card_shares_is_not_drawn() -> None:
    """Thirteen cards each said "9 min ago". `sameOnEvery` hides a fact when three rows or more all say the same."""
    helper = re.search(r"\nrowActions\.sameOnEvery = .*?\n\};", _js("sheets-selects.js"), re.S)
    assert helper and '"data-same-fact"' in helper.group(0) and "words.length > 2" in helper.group(0)
    css = _css_all()
    rule = re.search(r"\n(\[data-same-fact\] [^{}]*)\{\s*display: none;", css)
    assert rule
    for name, what in (("library-render.js", ".library-card-when"), ("library-docs-images.js", ".doc-list-when"), ("library.js", ".library-image-age")):
        assert "rowActions.sameOnEvery(" in _js(name) and f"[data-same-fact] {what}" in rule.group(1), name


def test_no_separator_dot_is_left_when_the_age_is_hidden() -> None:
    """On a phone "6 words ·" ended in a dot with nothing after it: the dot is drawn before the age, and a list
    that hides the age (`data-same-fact`) has to drop the dot with it."""
    dots = re.findall(r"(?:(?<=[{}])|\A)([^{}]*(?:library-card-when|doc-list-when)[^{}]*::after[^{}]*)\{\s*content: \"\\00b7\"", _css_all())
    assert dots
    for rule in dots:
        for selector in (part.strip() for part in rule.split(",\n") if "::after" in part):
            assert ":not([data-same-fact])" in selector, selector
