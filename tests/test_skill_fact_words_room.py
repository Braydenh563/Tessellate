"""Source text: a size, clip or fade is measured only in a running browser (the sweeps); this pins the CSS rule that gives it.

A skill fact's words have a line box taller than their glyphs (clip685.js, library/Skills).

`.skill-fact` sets `line-height: 1` on a 12px chip, and its `.ph-text` clips (`overflow: hidden` for the
ellipsis, 08-consistency.css), so "Changes notes" had clientHeight 12 against scrollHeight 13 and the descender
of the g lost its last pixel row (a clip screenshot differs with the clip lifted, measured 2026-11-29). The
same fault was fixed for Ask's record chips (K29): the words get a taller line box and the chip's own
`align-items: center` keeps them level in the fixed-height box."""

import re
from pathlib import Path

CSS = (Path(__file__).resolve().parents[1] / "frontend" / "css" / "library-lazy.css").read_text(encoding="utf-8")
SELECTOR = ".skill-card .skill-card-facts > :is(.chip, button).skill-fact > .ph-text"


def test_the_fact_words_line_box_is_taller_than_the_glyphs():
    """Source text: a line-height value in the stylesheet; the clip itself is measured by the clip685 sweep."""
    block = re.search(re.escape(SELECTOR) + r"\s*\{([^}]*)\}", CSS)
    assert block, "the skill fact words lost their own line-height rule"
    line = re.search(r"line-height:\s*([\d.]+)\s*;", block.group(1))
    assert line and float(line.group(1)) >= 1.3, block.group(1)
