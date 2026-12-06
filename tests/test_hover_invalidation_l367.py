"""Source text: a `:hover` rule never ends in a compound that names nothing (L-ui-modernisation-367).

The browser keeps one invalidation set for `:hover`, merged from every rule that has it. A rule whose part
after the hovered compound ends in `*` or a bare `:not(...)` names no class, id, attribute or tag to look
for, so the merged set becomes "the whole subtree": every hover anywhere restyled everything inside the
hovered element. The companion's face is a button over a 930 to 1,600 part figure: pointer onto it was a
928-element style recalc, 18 to 33 ms at 1x (Atlas, scratch hover probe, four entries); with
`.graph-minimap:hover > *` and `#tab-reminders li:hover .entry-actions > :not(.menu-wrap)` naming their
targets it is about 230 elements, 4.5 to 7.4 ms. pytest runs no style engine, so the rule text is the check.
"""

import re
from pathlib import Path

CSS_DIR = Path(__file__).resolve().parents[1] / "frontend" / "css"
BUTTONS = (CSS_DIR / "01-forms-settings.css").read_text(encoding="utf-8")


def _split(s, seps):
    out, depth, cur = [], 0, ""
    for ch in s:
        depth += ch in "(["
        depth -= ch in ")]"
        if depth == 0 and ch in seps:
            if cur.strip():
                out.append(cur.strip())
            cur = ""
        else:
            cur += ch
    if cur.strip():
        out.append(cur.strip())
    return out


def _names_nothing(compound):
    bare = re.sub(r":(?:not|has)\((?:[^()]|\([^()]*\))*\)", "", compound)
    bare = re.sub(r"::?[a-z-]+(?!\()", "", bare)
    return not re.search(r"[.#\[]|^[a-zA-Z&]|\(\s*[.#\[a-zA-Z]", bare)


def _hover_tails():
    for path in sorted(CSS_DIR.glob("*.css")):
        text = re.sub(r"/\*.*?\*/", "", path.read_text(encoding="utf-8"), flags=re.S)
        for m in re.finditer(r"([^{};]+)\{", text):
            for part in _split(m.group(1), ","):
                if ":hover" not in part or part.startswith("@"):
                    continue
                compounds = _split(part, " >+~")
                last_hover = max(i for i, c in enumerate(compounds) if ":hover" in c)
                if last_hover < len(compounds) - 1:
                    yield path.name, part, compounds[-1]


def test_the_scan_reads_hover_rules_with_a_tail():
    assert sum(1 for _ in _hover_tails()) > 50


def test_no_hover_rule_ends_in_a_compound_that_names_nothing():
    bad = [f"{name}: {part}" for name, part, last in _hover_tails() if _names_nothing(last)]
    assert not bad, bad


def test_the_scan_catches_the_two_shapes_it_was_written_for():
    assert _names_nothing("*")
    assert _names_nothing(":not(.menu-wrap)")
    assert not _names_nothing("button:not(.menu-wrap)")
    assert not _names_nothing(":is(button, svg)")


def test_the_button_ground_does_not_inherit():
    # Written on `button:hover`, read only by the button that set it; inherited, it restyled the button's contents.
    assert re.search(r"@property --button-ground \{ syntax: \"\*\"; inherits: false; \}", BUTTONS)


SVG_TAGS = r"svg|g|path|rect|circle|ellipse|line|polyline|polygon|use|text|tspan|defs|mask|clipPath"
FIGURE = re.compile(r"\.(?:atl-|nm-atlas|name-mark|nm-figure|nm-char)")


def _bare_tag(compound):
    bare = re.sub(r"::?(?!is\(|where\()[a-z-]+(?:\((?:[^()]|\([^()]*\))*\))?$", "", compound)
    return re.fullmatch(rf"(?:{SVG_TAGS})|:is\(\s*(?:{SVG_TAGS})(?:\s*,\s*[a-zA-Z]+)*\s*\)|:is\((?:[a-zA-Z]+\s*,\s*)+(?:{SVG_TAGS})\s*\)", bare)


def test_no_hover_rule_reaches_an_svg_tag_or_a_figure_part():
    # `.graph-minimap:hover > :is(button, svg)` put `svg` in the shared :hover set, and the Atlas
    # motion gate (`:is(li, ...):hover .nm-atlas` with `& .atl-rig` and the rest nested under it) put
    # every figure class there: a hover onto the companion's face restyled 260 of its parts
    # (scratch invalidation trace, 17-step pointer pass). The hovered row is `[data-nm-hover]` now.
    bad = [f"{name}: {part}" for name, part, last in _hover_tails() if _bare_tag(last) or FIGURE.search(part.split(":hover", 1)[1])]
    assert not bad, bad
    assert _bare_tag(":is(button, svg)") and _bare_tag("rect") and not _bare_tag(".dsec-box")


def test_the_hover_motion_gate_is_an_attribute_set_by_script():
    chars = (CSS_DIR / "characters-lazy.css").read_text(encoding="utf-8")
    assert '[data-avatar-motion="hover"]:not([data-motion="reduced"]) .nm-atlas[data-nm-hover]' in chars
    js = (CSS_DIR.parent / "js" / "avatars.js").read_text(encoding="utf-8")
    assert 'document.addEventListener("pointerover", nameMarkHoverRows' in js
    assert "mark.dataset.nmHover = \"\"" in js and "delete mark.dataset.nmHover" in js
