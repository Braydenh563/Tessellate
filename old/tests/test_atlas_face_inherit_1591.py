"""The face's numbers do not inherit (INBOX 1591, the owner's lag log).

A mood, an act or a pose writes custom properties on each Atlas drawing's root.
As inherited properties every one restyled the whole subtree (600 to 1,244
elements, 450 to 630ms on a slow machine), the body's 400 paths that read none
of them. They are registered not to inherit and pass down by `inherit` through
the groups and the named readers (atlas-lazy.css, "The face's numbers").

What goes wrong when this drifts is silent: a rule that reads one of them and is
not in the readers list gets the initial value, so a part simply stops
following the mood. These tests keep the three lists one list.
"""

from __future__ import annotations

import re

from tests._css_paths import CSS_DIR

ANCHOR = r"(?:(?<=[{}])|\A)"
RULE = re.compile(r"(?:(?<=[{}])|\A)([^{}]+)\{([^{}]*)\}")
PROP = re.compile(r"(--atl-[\w-]+)\s*:")
READ = re.compile(r"var\(\s*(--atl-[\w-]+)")
#: Registered before this change, each with its own `inherit` path (07-whiteboard-misc.css, "The
#: pose's four numbers"); the arms' two numbers are written on the arm itself.
OWN_PATH = {"--atl-lean", "--atl-sx", "--atl-sy", "--atl-tail", "--atl-lean-dir", "--atl-v1", "--atl-v2", "--atl-chin", "--atl-head-y", "--atl-tilt"}
#: Theme, not state: written once per theme, read by the drawing's fills, so it stays inherited.
THEME = {"--atl-aura-a"}


def _css() -> str:
    text = "\n".join(re.sub(r"/\*.*?\*/", "", (CSS_DIR / name).read_text(encoding="utf-8"), flags=re.S) for name in ("07-whiteboard-misc.css", "atlas-lazy.css"))
    return text


def _split(selectors: str) -> list[str]:
    parts, depth, cur = [], 0, ""
    for ch in selectors:
        depth += (ch == "(") - (ch == ")")
        if ch == "," and not depth:
            parts.append(" ".join(cur.split()))
            cur = ""
        else:
            cur += ch
    parts.append(" ".join(cur.split()))
    return [p for p in parts if p]


#: The readers rule leads with the groups. L-ui-modernisation-465: one `:where()` per reader, not one
#: `:where()` around the list, so each lands in its class's bucket instead of being tried against every
#: element in the document; the groups' half is split at the combinator so the ancestor filter rejects it.
HEAD = ":where(.nm-atlas) :where(:not(:empty)),"


def _readers(selector: str) -> list[str]:
    items = _split(selector)
    assert all(i.startswith(":where(") and i.endswith(")") for i in items[1:]), "each reader is its own :where"
    return [i[len(":where(") : -1] for i in items[1:]]


def _inherit_rule() -> tuple[list[str], set[str]]:
    for selector, body in RULE.findall(_css()):
        if selector.strip().startswith(HEAD):
            return _readers(selector), set(re.findall(r"(--atl-[\w-]+)\s*:\s*inherit\s*;", body))
    raise AssertionError("the face's inherit rule is missing")


def _registered() -> set[str]:
    return set(re.findall(ANCHOR + r"\s*@property\s+(--atl-[\w-]+)\s*\{\s*syntax:\s*\"\*\";\s*inherits:\s*false;\s*\}", _css()))


def test_every_passed_property_is_registered_not_to_inherit():
    _, passed = _inherit_rule()
    assert len(passed) >= 40, "the face's numbers are passed down"
    assert passed <= _registered(), f"not registered with inherits: false: {sorted(passed - _registered())}"


def test_every_state_property_the_drawing_reads_is_passed():
    """A new mood number is registered and passed, or a part would not follow the mood."""
    _, passed = _inherit_rule()
    written, read = set(), set()
    for selector, body in RULE.findall(_css()):
        read.update(READ.findall(body))
        if re.search(r"data-atlas-mood|nmb-act-|nmb-sleep|nmb-attend|nmb-watch|data-pose", selector):
            written.update(PROP.findall(body))
    missing = sorted(p for p in written & read if p not in passed and p not in OWN_PATH and p not in THEME)
    assert not missing, f"written by a mood, act or pose and read, but not registered and passed: {missing}"


def test_every_rule_that_reads_a_passed_property_is_a_named_reader():
    """The readers list is the rules that read the numbers, or the part reads the initial value."""
    readers, passed = _inherit_rule()
    named = set(readers)
    unnamed = []
    for selector, body in RULE.findall(_css()):
        if selector.strip().startswith(HEAD):
            continue
        if not any(p in passed for p in READ.findall(body)):
            continue
        for one in _split(selector):
            if one not in named:
                unnamed.append(one)
    assert not unnamed, f"read a face number and not in the readers list (atlas-lazy.css): {sorted(set(unnamed))}"


#: L-ui-modernisation-469: the head's two numbers have one reader, `.nm-atlas .atl-head`, so they pass
#: along the groups above it and no further. Passed through every group, an act writing them on the
#: roots restyled 449 elements (the whole figure) and the hand-over forced it (87 to 666ms at 4x). Only
#: the drawings with a head carry the link: in the other layers of the figure the path stopped at the root.
HEADED = ".nm-atlas:is(.atl-layer-head, .atl-layer-hair, .atl-layer-lids, :not(.atl-layer))"
HEAD_PATH = (".atl-pose", ".atl-mood", ".atl-rig", ".nm-buddy-head", ".atl-head-lag", ".atl-face", ".atl-head")


def test_the_heads_two_numbers_pass_only_along_the_path_to_the_head():
    _, passed = _inherit_rule()
    assert not {"--atl-head-y", "--atl-tilt"} & passed
    chars = (CSS_DIR / "characters-lazy.css").read_text(encoding="utf-8")
    link = ", ".join(f"{HEADED} {c}" for c in HEAD_PATH) + " { --atl-head-y: inherit; --atl-tilt: inherit; }"
    assert link in chars
    readers = [sel for sel, body in RULE.findall(re.sub(r"/\*.*?\*/", "", chars, flags=re.S)) if re.search(r"var\(--atl-(head-y|tilt)\)", body)]
    assert [" ".join(r.split()) for r in readers] == [".nm-atlas .atl-head"], "a new reader needs its own link"


def test_the_readers_rule_has_no_weight():
    """`:where`, so a part that writes a number itself (a pupil's look) still wins."""
    for selector, _body in RULE.findall(_css()):
        if selector.strip().startswith(HEAD):
            _readers(selector)
            return
    raise AssertionError("the face's inherit rule is missing")


def test_the_face_numbers_are_registered_at_boot_not_in_the_lazy_sheet():
    """L-whiteboard-79: registered in atlas-lazy.css, the sheet landing mid-session
    invalidated every element's style (572 to 737ms at 4x over a 500-topic map,
    a first-zoom jank); at boot the registration happens before there is a document."""
    lazy = re.sub(r"/\*.*?\*/", "", (CSS_DIR / "atlas-lazy.css").read_text(encoding="utf-8"), flags=re.S)
    boot = re.sub(r"/\*.*?\*/", "", (CSS_DIR / "07-whiteboard-misc.css").read_text(encoding="utf-8"), flags=re.S)
    assert "@property" not in lazy
    assert len(re.findall(r"@property\s+--atl-[\w-]+\s*\{\s*syntax:\s*\"\*\";\s*inherits:\s*false;\s*\}", boot)) == 57
