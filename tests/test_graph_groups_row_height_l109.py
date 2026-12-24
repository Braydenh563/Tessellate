"""Source text: a row's height is the browser's layout of this CSS, which pytest cannot lay out; it was measured in the running app (numbers below).

L-graph-109 (deep audit graph 2026-12-19, G-13): the Groups row in the
graph's Options stood 42 px tall beside 30 px controls everywhere else in the
panel. Measured (`grp2.js`, 1440x900): the search input kept the global
field's 9.6 px block padding under `height: auto`, 41.6 px in all, and the
stretched Add button followed it. The row's height is the token's
(`--control-h`, or the touch floor through the row's min-height), so the input
carries no block padding of its own."""

import re
from pathlib import Path

CSS = (Path(__file__).resolve().parents[1] / "frontend" / "css" / "07-whiteboard-misc.css").read_text(encoding="utf-8")


def test_the_groups_input_has_no_block_padding_so_the_row_is_one_control_high():
    rule = re.search(r"\.graph-group-add-row > \.search-field,\s*\.graph-group-add-row > button \{([^}]*)\}", CSS).group(1)
    assert "min-height: var(--control-h);" in rule and "height: auto;" in rule
    assert "padding-block: 0;" in rule
