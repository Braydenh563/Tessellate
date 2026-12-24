"""Source text: the pointer states are CSS selectors; pytest runs no style engine, so the rule text is the check (the timing is measured in the browser).

The companion's pointer states restyle one element, not its 950 parts (L-ui-modernisation-367).

Measured at 1x with Atlas on, 500-note notebook: setting `data-nmb-hush` (twice per tab switch) was 24 ms of style
recalc, because `#nm-buddy[data-nmb-hush] *` and the face's inherited `pointer-events: auto` reached every part;
with the figure and emote saying `none` themselves it is 0.25 ms.
"""

import re
from pathlib import Path

CSS = (Path(__file__).resolve().parents[1] / "frontend" / "css" / "characters-lazy.css").read_text(encoding="utf-8")


def test_the_figure_takes_no_pointer_from_the_face():
    assert re.search(r"#nm-buddy \.nm-buddy-face > :not\(\.nmb-size-grip\) \{ pointer-events: none; cursor: default; \}", CSS)


def test_no_pointer_state_rule_selects_every_descendant():
    for m in re.finditer(r"(?:(?<=[{}])|\A)([^{}]+)\{", CSS):
        for sel in m.group(1).split(","):
            if any(flag in sel for flag in ("data-nmb-far", "data-nmb-hush", "data-touring")):
                assert not sel.strip().endswith(" *"), sel
