"""Adding or removing an element restyles that element, not the page around it (L-general-8554).

A browser files each sibling rule (`a + b`, `a ~ b`) under the class, id or attribute of the element on its left, so putting an element
in or taking one out asks only the rules about *it*. A left side with none of those (`button + button`, `:not(summary) + ...`,
`h2 ~ * button`) is filed under everything: any element put in or taken out, anywhere, restyles what stands after it, by the name on the
right. With no class or id on the right either, that is every element after it and everything inside them.

Measured in the running app at 1920x1080 (a `div` that shows nothing, put in front of the body's last children): 837 elements and 12.7 ms a
time on the Dashboard, 1,303 and 21 ms with Settings open; after, 26 and 1.5 ms, 113 and 9 ms. A toast, a menu, a background's canvas and
each batch of a list are such an insertion.

So: one side of a `+` or `~` names a class, an id or an attribute. The left is better: `li:not(:first-child)` for `li + li`, the class of the
element before, or `input:where([type])`, which adds no weight. And `[class*="x"]` on the left names nothing: every element with a class has one.
"""

from __future__ import annotations

import re

from tests._css_paths import FRONTEND_DIR
from tests.test_css_invalidation import _selectors, _split_top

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


def _reaches_everything(selector: str) -> bool:
    parts = _compounds(selector)
    for i, part in enumerate(parts):
        if part in ("+", "~") and i and not _named(parts[i - 1]) and not _named(parts[-1]):
            return True
        for found in _NESTED.finditer(part):
            inner = part[found.end() : _argument(part, found.end() - 1)]
            # `:has(+ p + .x)` looks outward from its own element: the browser files it another way.
            if found[1] != "has" and any(_reaches_everything(one) for one in _split_top(inner, ",")):
                return True
    return False


def test_the_detector_knows_the_shape() -> None:
    for bad in (
        ".a > button + button",
        ".a > li + li::before",
        ".a > :not(summary) + :not(summary)",
        ":is(#a, #b) > .row > h2 ~ * button:not(.c)",
        ".b > * + *::before",
        ".c :is(li + li)",
        ':is(h1, .x) + p',
        '[class*="help"] + *',
    ):
        assert _reaches_everything(bad), bad
    for good in (
        ".a > li:not(:first-child)::before",
        ".a > .b + button",
        ".a > input:where([type]):checked + i",
        ":is(h1, h2):where(.head) + *",
        ".a > summary + .row",
        ".a:has(+ p + .b)",
        "#a ~ *",
    ):
        assert not _reaches_everything(good), good


def test_no_sibling_rule_reaches_every_element() -> None:
    """Source text: the cost is the browser's for a rule being there at all, whatever page is open, so every sheet is read."""
    offenders = [
        f"{path.name}:{line}: {' '.join(one.split())}"
        for path in sorted((FRONTEND_DIR / "css").glob("*.css"))
        for line, prelude in _selectors(path.read_text(encoding="utf-8"))
        for one in _split_top(prelude, ",")
        if _reaches_everything(one)
    ]
    assert not offenders, "neither side of the + or ~ names a class (see this file's first lines):\n  " + "\n  ".join(offenders)
