"""A sibling rule names a class on one side of its `+` or `~`.

`button + button`, `> :not(summary) + :not(summary)`, `h2 ~ * button`: with no class, id or attribute on the left the browser
cannot tell which new element could start the rule, so ANY element put in or taken out anywhere looks for the right-hand side
in everything after it, and with nothing to look for there either it restyles all of it. The loading outline is put in before
a page's content and taken out again on every slow visit: 1,082 elements each way on Notes, 730 on Reminders, 393 on Chat
(style passes of 62 and 35 ms at 4x), 7 or fewer with these rules rewritten (L-general-6851, 2026-12-26). The same few were
paid by every other insertion in the app.

`A ~ A` is `:nth-child(n + 2 of A)`, and `x + x` among like children is `x:nth-child(n + 2)`: the browser keeps those by
parent, so only a parent that has such children pays.
"""

from __future__ import annotations

import re

import pytest

from tests.test_css_invalidation import FRONTEND_DIR, _nested_selectors, _split_top


def _named(compound: str) -> bool:
    """True when a compound asks for a class, id or attribute of its own (not one only inside `:not()`)."""
    rest = compound
    while (cut := re.sub(r":not\((?:[^()]|\([^()]*\))*\)", "", rest)) != rest:
        rest = cut
    choice = re.search(r":(?:is|where)\(((?:[^()]|\([^()]*\))*)\)", rest)
    if choice:
        if _named(rest.replace(choice[0], "")):
            return True
        return all(_named(part) for part in _split_top(choice[1], ","))
    #: `[class*="x"]` is an attribute every classed element has.
    return bool(re.search(r"[.#][A-Za-z_]|\[", re.sub(r"\[class[*^$~|]?=[^\]]*\]", "", rest)))


def _nameless_siblings(selector: str) -> bool:
    tokens = [t for t in _split_top(re.sub(r"\s*([>+~])\s*(?![^(\[]*[)\]])", r" \1 ", selector.strip()), " ") if t]
    for at, token in enumerate(tokens):
        if token in "+~" and 0 < at < len(tokens) - 1 and not _named(tokens[at - 1]) and not _named(tokens[-1]):
            return True
    return False


@pytest.mark.parametrize("bad", [".a > button + button", ".a > :not(summary) + :not(summary)", ".row > h2 ~ * button:not(.x)", ".b > * + *::before", '.d > [class*="help"] + [class*="help"]', ".n > :not(button) + button"])
def test_the_detector_knows_the_shape(bad: str) -> None:
    assert _nameless_siblings(bad)


@pytest.mark.parametrize("good", [".a > button:nth-child(n + 2)", ".a > .x + button", ".a > :not(.x) + .y", ".a > :nth-child(n + 2 of button:not(.hidden))", ':is(.a, .b) + p', '[type="radio"]:checked + i'])
def test_the_detector_passes_a_named_side(good: str) -> None:
    assert not _nameless_siblings(good)


#: What follows a heading on paper has no name to give, and `+ *` alone asks each next sibling about itself only: an insertion
#: on Notes with every sheet loaded restyles 5 elements with this rule in and 2 without.
PAPER = ".print-flow :is(h1, h2, h3, h4, h5, h6) + *"


def test_no_sibling_rule_is_nameless_on_both_sides() -> None:
    offenders = []
    for path in sorted((FRONTEND_DIR / "css").glob("*.css")):
        for line, selector in _nested_selectors(path.read_text(encoding="utf-8")):
            if selector != PAPER and _nameless_siblings(selector):
                offenders.append(f"{path.name}:{line}: {selector}")
    assert not offenders, "Name a class on one side, or count children (`:nth-child(n + 2 of x)`):\n" + "\n".join(offenders)
