"""L-general-160: the scroll flag must not restyle the Timeline's 2,000 row shells.

`data-scrolling` on <html> met a rule that names the `li` tag, so every `li` in
the page (the Timeline's row shells included) was restyled twice per gesture:
traced at 4x CPU over 15 wheel ticks, 1,575 ms of style recalc, 926 ms with the
flag off. The Timeline's scroll no longer sets it.
"""

import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SHELL_JS = (ROOT / "frontend/js/shell-reminders.js").read_text(encoding="utf-8")
CSS = (ROOT / "frontend/css/00-tokens-shell.css").read_text(encoding="utf-8")


def test_the_timeline_scroll_sets_no_flag():
    start = SHELL_JS.index('"scroll",', SHELL_JS.index("let pageScrollingTimer"))
    body = SHELL_JS[start : start + 1500]
    assert body.index('event.target.id === "timeline-scroll"') < body.index("setAttribute")


def test_no_root_flag_rule_names_a_timeline_row():
    root_rules = re.findall(r":root\[data-scrolling\][^{]*\{", CSS)
    assert root_rules
    assert not [r for r in root_rules if "timeline-row" in r]
