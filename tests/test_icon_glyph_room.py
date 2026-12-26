"""Source text: the clip is a Windows raster fault this sandbox cannot draw, so these hold the CSS rule and the font metrics.

A lone icon is drawn in a box wider than its glyph (the owner, 2026-12-13:
"the icons are cut off", the Timeline's view switch on Windows).

The glyph box was exactly `1em` (15.625px against a 15.64px em), so a clip or
layer snapped to it had nothing to spare. The font is sound and Linux Chromium
never clipped at device scale 1.25 to 1.75 or page zoom 67 to 125% (ink within
1px on all three view-switch glyphs), so the rule gives every `.icon-only` glyph
room instead, with equal negative margins so the layout footprint stays 1em.
These tests hold the rule and refuse the things that would clip a glyph again.
"""

from __future__ import annotations

import re
from pathlib import Path

CSS = Path(__file__).resolve().parents[1] / "frontend" / "css"
PHOSPHOR = Path(__file__).resolve().parents[1] / "frontend" / "vendor" / "phosphor"
ROOT_RULE = ":is(.icon-only, .icon-button) > i.ph"


def _rules():
    for path in sorted(CSS.glob("*.css")):
        text = re.sub(r"/\*.*?\*/", "", path.read_text(encoding="utf-8"), flags=re.S)
        for m in re.finditer(r"([^{}@]+)\{([^{}]*)\}", text):
            yield path.name, " ".join(m.group(1).split()), m.group(2)


def _em(value: str) -> float:
    return float(value.strip().removesuffix("em"))


def test_an_icon_only_glyph_has_room_and_keeps_its_footprint() -> None:
    """Source text: the clip is a Windows raster fault this sandbox cannot draw, so the rule itself is held."""
    hits = [body for _, sel, body in _rules() if sel == ROOT_RULE]
    assert len(hits) == 1, "the icon-only glyph box rule is missing or declared twice"
    decl = {k.strip(): v for k, v in (d.split(":", 1) for d in hits[0].split(";") if ":" in d)}
    margin = _em(decl["margin-inline"])
    pad = _em(decl["padding-inline"])
    assert pad > 0, "the glyph box must be wider than the glyph's em"
    assert abs(margin + pad) < 1e-9, "the margins must give back what the padding adds"


def test_nothing_clips_the_glyph_of_an_icon_only_button() -> None:
    """Source text: a clip rule on the glyph is the cause to refuse, and only the CSS shows it."""
    bad = []
    for name, sel, body in _rules():
        for one in (s.strip() for s in sel.split(",")):
            if re.search(r"\.(icon-only|icon-button)[^,]*>\s*\.ph\b", one) and re.search(
                r"(^|;)\s*(overflow[a-z-]*|clip-path|contain|mask[a-z-]*)\s*:\s*(?!visible|none)", body
            ):
                bad.append((name, one))
    assert not bad, f"a rule clips an icon-only glyph: {bad}"


def test_the_icon_font_draws_every_glyph_inside_its_advance() -> None:
    """The first suspect for a sliced glyph is the font: its ink must sit inside the advance."""
    import pytest

    pytest.importorskip("fontTools")
    from fontTools.pens.boundsPen import BoundsPen
    from fontTools.ttLib import TTFont

    css = (PHOSPHOR / "style.css").read_text(encoding="utf-8")
    codes = {}
    for cls in ("list-dashes", "table", "calendar-blank"):
        m = re.search(r"\.ph\.ph-%s:before\s*\{\s*content:\s*\"\\([0-9a-f]+)\"" % cls, css)
        assert m, cls
        codes[cls] = int(m.group(1), 16)
    for face in ("Phosphor.woff2", "Phosphor-full.woff2"):
        font = TTFont(PHOSPHOR / face)
        cmap, glyphs = font.getBestCmap(), font.getGlyphSet()
        for cls, code in codes.items():
            pen = BoundsPen(glyphs)
            glyphs[cmap[code]].draw(pen)
            xmin, _, xmax, _ = pen.bounds
            assert 0 <= xmin and xmax <= glyphs[cmap[code]].width, (face, cls, pen.bounds)


def test_a_link_leaves_a_gap_between_its_icon_and_its_words():
    """"What can you change?" stood 0px from its compass: a link is no flex box, and buttons zero the icon's own margin."""
    css = "".join(path.read_text(encoding="utf-8") for path in sorted(CSS.glob("*.css")))
    rule = css[css.index(":is(.linklike, .link-button) > .ph-lead {") :][:120]
    assert "margin-inline-end: 0.35em" in rule
