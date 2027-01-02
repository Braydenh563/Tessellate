"""Source text: which state opens the stacked notices is a CSS rule, and pytest has no layout engine.

On a phone the first tap on a notice's button set hover before its click, "+1 more" became "All notifications", the
front card grew 48px and the press landed beside the button (measured at 390 with touch: two taps, none taken)."""

from __future__ import annotations

import re

from tests._css_paths import CSS_DIR

STACK = ":is(#toast-box, .toast-host)"


def _rules(css: str) -> list[tuple[str, str, str]]:
    """(state, subject, declarations) of every rule on the stack: `STACK<state> <subject> { declarations }`."""
    found = []
    for selectors, body in re.findall(r"(?:(?<=[{}])|\A)([^{}]+)\{([^{}]*)\}", css):
        for selector in re.split(r",\s*\n", selectors.strip()):
            selector = selector.strip()
            if not selector.startswith(STACK):
                continue
            #: The state is what is stuck to the box, up to the first space outside brackets.
            rest, depth = selector[len(STACK) :], 0
            at = next((i for i, c in enumerate(rest) if (depth := depth + (c == "(") - (c == ")")) == 0 and c == " "), len(rest))
            found.append((rest[:at], rest[at:].strip(" >"), " ".join(body.split())))
    return found


def test_a_tap_does_not_open_the_stack_on_touch():
    css = re.sub(r"/\*.*?\*/", "", (CSS_DIR / "01-forms-settings.css").read_text(encoding="utf-8"), flags=re.S)
    blocks = re.findall(r"@media \(hover: none\) \{((?:[^{}]*\{[^{}]*\})*)\s*\}", css)
    touch = [rule for block in blocks for rule in _rules(block)]
    pointer = [rule for rule in _rules(css) if ":hover" in rule[0]]
    assert len(pointer) >= 3, "the stack's folding rules were not found"
    #: A tap is :hover and :focus-within, so on touch neither may decide: only the keyboard or the "+N more" button.
    assert touch and all(":hover" not in s and ":focus-within" not in s and ":focus-visible" in s and ".toast-more-open:focus" in s for s, _, _ in touch)
    #: Each thing hover folds or swaps has its touch answer for the same closed stack.
    answers = {subject: body for state, subject, body in touch if state.startswith(":not(")}
    for state, subject, body in pointer:
        assert subject in answers, subject
        if state.startswith(":not("):
            assert answers[subject] == body, subject
        else:
            assert answers[subject] != body, f"{subject} stays hidden under a resting tap"
