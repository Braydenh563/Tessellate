"""A sibling rule (`+`, `~`) whose subject names nothing restyles every later
sibling, and everything under it, whenever a child is inserted (L-whiteboard-2502).

Traced on a 500-topic map with 300 links: picking up a branch inserts one drag
layer, and two settings rules ending in a bare `:nth-child()` made Chrome
restyle 494 off-screen topics (a 62ms move against 31ms without them).

A ratchet, like test_has_invalidation.py: the ones left are listed to be cut
down, never added to.
"""

from __future__ import annotations

import re

from tests.test_has_invalidation import CSS, _outside_parens, _split_top

#: Selectors with `+` or `~` before a subject with no tag, class, id or
#: attribute. Only ever lowered.
CEILING = 12


def _subject(selector: str) -> tuple[str, str]:
    """The combinator before the rightmost compound, and that compound."""
    selector = re.sub(r"\s*([>+~])\s*", r"\1", " ".join(selector.split()))
    depth, last, combinator = 0, 0, ""
    for i, ch in enumerate(selector):
        depth += ch in "(["
        depth -= ch in ")]"
        if depth == 0 and ch in " >~+":
            last, combinator = i + 1, ch
    return combinator, selector[last:]


def _keyed(compound: str) -> bool:
    bare = _outside_parens(compound)
    if re.match(r"[a-zA-Z]", bare) or re.search(r"[.#\[]", bare):
        return True
    # `:is()` and `:where()` key the subject when every alternative does.
    for args in re.findall(r":(?:is|where)\(((?:[^()]|\((?:[^()]|\([^()]*\))*\))*)\)", compound):
        if all(_keyed(_subject(one)[1]) for one in _split_top(args, ",")):
            return True
    return False


def offenders() -> list[str]:
    found = []
    for path in CSS:
        text = re.sub(r"/\*.*?\*/", "", path.read_text(encoding="utf-8"), flags=re.S)
        for prelude in re.findall(r"(?:(?<=[{};])|\A)([^{};]+)\{", text):
            if prelude.strip().startswith("@"):
                continue
            for selector in _split_top(prelude, ","):
                combinator, subject = _subject(selector)
                if combinator in ("+", "~") and not _keyed(subject):
                    found.append(f"{path.name}: {' '.join(selector.split())}")
    return found


def test_the_setting_rows_name_their_control():
    joined = "\n".join(offenders())
    assert ".setting-label:first-child" not in joined, joined


def test_no_setting_row_sibling_rule_ends_in_a_bare_tag():
    # Every map topic holds two buttons, so `+ :where(button)` restyled 998 of
    # them at a branch-drag pick-up: 23ms became 73ms on CI, in about half the runs.
    bare = re.compile(r"\.setting-label[^,{]*[+~]\s*(?::where\()?(?:button|input|select|span|i)\)?(?::[\w-]+(?:\([^)]*\))?)*\s*[,{]")
    found = [m.group(0) for path in CSS for m in bare.finditer(re.sub(r"/\*.*?\*/", "", path.read_text(encoding="utf-8"), flags=re.S))]
    assert found == []


def test_no_new_sibling_rule_with_a_universal_subject():
    found = offenders()
    assert len(found) <= CEILING, "\n".join(found)


def _compounds(selector: str) -> list[str]:
    selector = re.sub(r"\s*([>+~])\s*", r"\1", " ".join(selector.split()))
    depth, last, out = 0, 0, []
    for i, ch in enumerate(selector):
        depth += ch in "(["
        depth -= ch in ")]"
        if depth == 0 and ch in " >~+":
            out.append(selector[last:i])
            last = i + 1
    return [*out, selector[last:]]


def test_no_positional_ancestor_without_a_name_reaches_a_map_icon():
    # `span:first-child > .ph` names nothing Chrome can key on, so an element
    # that stopped being a first child had every `.ph` under it restyled: the
    # map's `+` layer, 499 icons at a branch-drag pick-up (1,001 elements).
    positional = re.compile(r":(?:first|last|only|nth)[a-z-]*")
    found = []
    for path in CSS:
        text = re.sub(r"/\*.*?\*/", "", path.read_text(encoding="utf-8"), flags=re.S)
        for prelude in re.findall(r"(?:(?<=[{};])|\A)([^{};]+)\{", text):
            if prelude.strip().startswith("@"):
                continue
            for selector in _split_top(prelude, ","):
                *above, subject = _compounds(selector)
                if not re.match(r"(?:i|button)\b|\.ph(?![\w-])|i?\.ph-plus", subject):
                    continue
                for one in above:
                    if positional.search(_outside_parens(one)) and not re.search(r"[.#\[]", _outside_parens(one)):
                        found.append(f"{path.name}: {' '.join(selector.split())}")
    assert found == [], "\n".join(found)
