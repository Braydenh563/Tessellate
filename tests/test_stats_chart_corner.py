"""UI_MODERNISATION statistics row 3: no tick label overlap at 390.

Measured 2026-12-05 (Statistics page, 320 and 390, both themes): two
overlaps, each the y axis's "0" against the first month or feature name under
it. The "0" sits on the plot's floor (baseline floor + 4) and the names were
12 units below it, under one 12px line box (14.4), so at a narrow chart,
where the first slot's name reaches back under the axis, the boxes met.

Reads source text because: the two baselines are offsets in `askChartSvg`, and
the sweep that measures the boxes (`scratchpad/ux` stats3 probe, in HISTORY)
needs a browser and a filled notebook.
"""

import re
from pathlib import Path

JS = Path("frontend/js/ask-chart.js").read_text(encoding="utf-8")


def test_the_first_name_clears_the_zero_line_box():
    zero = int(re.search(r'y: y\(tick\) \+ (\d+), "text-anchor": "end"', JS).group(1))
    name = int(re.search(r'y: ASK_CHART_H - pb \+ (\d+), "text-anchor": "middle"', JS).group(1))
    #: Both from the plot's floor (`ASK_CHART_H - pb`); a 12px line box is 14.4.
    assert name - zero >= 15, (zero, name)
