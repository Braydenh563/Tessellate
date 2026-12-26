"""A sibling rule names a class on one side of its `+` or `~`.

`button + button`, `> :not(summary) + :not(summary)`, `h2 ~ * button`: with no class, id or attribute on the left the browser
cannot tell which new element could start the rule, so ANY element put in or taken out anywhere looks for the right-hand side
in everything after it, and with nothing to look for there either it restyles all of it. The loading outline is put in before
a page's content and taken out again on every slow visit: 1,082 elements each way on Notes, 730 on Reminders, 393 on Chat
(style passes of 62 and 35 ms at 4x), 7 or fewer with these rules rewritten (L-general-6851, 2026-12-26). The same few were
paid by every other insertion in the app.

`A ~ A` is `:nth-child(n + 2 of A)`, and `x + x` among like children is `x:nth-child(n + 2)`: the browser keeps those by
parent, so only a parent that has such children pays. Where the count would change what is drawn, name the left side: the class
of the element before, or `input:where([type])`, which adds no weight (L-general-8554: a node put in front of the page's last
children restyled 837 elements on the Dashboard, 26 after).
"""

from __future__ import annotations

import re

import pytest

from tests.test_css_invalidation import FRONTEND_DIR, _nested_selectors, _split_top


_NESTED = re.compile(r":(is|where|not|has)\(")


def _argument(text: str, opened: int) -> int:
    """The index of the bracket that closes the one at `opened`."""
    depth = 0
    for i in range(opened, len(text)):
        depth += {"(": 1, ")": -1}.get(text[i], 0)
        if depth == 0:
            return i
    raise AssertionError(f"unbalanced: {text}")


def _compounds(selector: str) -> list[str]:
    """`.a > b + c` as [".a", ">", "b", "+", "c"]; a descendant step is " "."""
    norm = re.sub(r"\s+", " ", selector.strip())
    out: list[str] = []
    for part in _split_top(re.sub(r" ?([>+~]) ?(?![^\[]*\])", r" \1 ", norm), " "):
        if not part:
            continue
        if out and part not in ">+~" and out[-1] not in (">", "+", "~"):
            out.append(" ")
        out.append(part)
    return out


def _named(compound: str) -> bool:
    """A class, id or attribute this compound cannot match without. `:not()` and `:has()` say what is not there or is elsewhere."""
    own, at, any_list = "", 0, False
    while found := _NESTED.search(compound, at):
        end = _argument(compound, found.end() - 1)
        own += compound[at : found.start()]
        if found[1] in ("is", "where"):
            any_list = any_list or all(_named(_compounds(one)[-1]) for one in _split_top(compound[found.end() : end], ","))
        at = end + 1
    own = re.sub(r"\[class[*^$|]?=[^\]]*\]", "", own + compound[at:])
    return any_list or bool(re.search(r"[.#\[]", own))


def _nameless_siblings(selector: str) -> bool:
    parts = _compounds(selector)
    for i, part in enumerate(parts):
        if part in ("+", "~") and i and not _named(parts[i - 1]) and not _named(parts[-1]):
            return True
        for found in _NESTED.finditer(part):
            inner = part[found.end() : _argument(part, found.end() - 1)]
            # `:has(+ p + .x)` looks outward from its own element: the browser files it another way.
            if found[1] != "has" and any(_nameless_siblings(one) for one in _split_top(inner, ",")):
                return True
    return False


@pytest.mark.parametrize("bad", [".a > button + button", ".a > :not(summary) + :not(summary)", ".row > h2 ~ * button:not(.x)", ".b > * + *::before", '.d > [class*="help"] + [class*="help"]', ".n > :not(button) + button", ".c :is(li + li)", ":is(h1, .x) + p"])
def test_the_detector_knows_the_shape(bad: str) -> None:
    assert _nameless_siblings(bad)


@pytest.mark.parametrize("good", [".a > button:nth-child(n + 2)", ".a > .x + button", ".a > :not(.x) + .y", ".a > :nth-child(n + 2 of button:not(.hidden))", ':is(.a, .b) + p', '[type="radio"]:checked + i', ".a > input:where([type]):checked + i", ":is(h1, h2):where(.head) + *", ".a:has(+ p + .b)"])
def test_the_detector_passes_a_named_side(good: str) -> None:
    assert not _nameless_siblings(good)


def test_no_sibling_rule_is_nameless_on_both_sides() -> None:
    offenders = []
    for path in sorted((FRONTEND_DIR / "css").glob("*.css")):
        for line, selector in _nested_selectors(path.read_text(encoding="utf-8")):
            if any(_nameless_siblings(one) for one in _split_top(selector, ",")):
                offenders.append(f"{path.name}:{line}: {selector}")
    assert not offenders, "Name a class on one side, or count children (`:nth-child(n + 2 of x)`):\n" + "\n".join(offenders)
