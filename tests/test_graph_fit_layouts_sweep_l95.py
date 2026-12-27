"""Source text: the committed fit sweep (L-graph-95) covers every layout of the picker, at four widths, with its threshold.

`scratchpad/ui-sweeps/graphfitlayouts.js` measures what was painted against what lies over it. It must keep naming each
layout the picker offers and the widths the owner asked for on 2026-12-26, or a drift in the fit would stop being
measured. Changed that day: the 90% fill went (a Matrix, a Subway and a Timeline are not made to fill the map), and
"nothing is covered" now asks the page what is on top, so it holds for every bar and button and not two named ones.
"""

from __future__ import annotations

import re
from pathlib import Path

from tests._app_js import index_html_text

SWEEP = Path(__file__).resolve().parent.parent / "scratchpad" / "ui-sweeps" / "graphfitlayouts.js"


def test_the_fit_sweep_names_every_layout_size_and_threshold():
    text = SWEEP.read_text(encoding="utf-8")
    page = index_html_text()
    select = page[page.index('id="graph-layout"') :]
    offered = re.findall(r'<option value="([\w-]+)"', select[: select.index("</select>")])
    listed = re.search(r"process\.env\.LAYOUTS \|\| '([^']+)'", text).group(1).split(",")
    assert len(offered) > 8 and set(offered) <= set(listed), set(offered) - set(listed)
    for width in ("390x844", "1366x768", "1920x1080", "2560x1440"):
        assert width in text
    assert "> 0.02" in text and "r.hits > 0" in text
    assert "elementFromPoint" in text and "actualBoundingBoxRight" in text
    assert not (SWEEP.parent / "graphfitmargins.js").exists()
