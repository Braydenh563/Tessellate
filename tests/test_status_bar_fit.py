"""The status bar fits its window with and without a running job (libtl-0926).

Measured (`errors.js`, then per zone): at 820 the bar's items needed 813px
of 800, so Redo ended at 822.8 and every tab scrolled sideways by 3px; and a
running job's label never shortened, because the state zone's
`min-width: min-content` counted the whole `nowrap` label, so at 1024 a
208px label pushed the page 52px wide (errors.js's seven tabs at 1024, the
first seven it visited while a new server's jobs ran), 30px at 768.
"""

import re
from pathlib import Path

CSS = Path(__file__).resolve().parent.parent / "frontend" / "css"
SHELL = (CSS / "00-tokens-shell.css").read_text(encoding="utf-8")
RESPONSIVE = (CSS / "10-responsive.css").read_text(encoding="utf-8")


def _rule(css: str, selector: str) -> str:
    match = re.search(re.escape(selector) + r"\s*\{([^}]*)\}", css)
    assert match, selector
    return match.group(1)


def _declared(selector: str, within: str = "") -> dict[str, str]:
    """What the sheets declare for exactly `selector`, later rules winning; `within` is the `@media` it must be in."""
    said: dict[str, str] = {}
    for sheet in sorted(CSS.glob("*.css")):
        open_blocks: list[str] = []
        for head, brace in re.findall(r"(?:(?<=[{}])|\A)([^{}]*)([{}])", re.sub(r"/\*.*?\*/", "", sheet.read_text(encoding="utf-8"), flags=re.S)):
            if brace == "{":
                open_blocks.append(" ".join(head.split(";")[-1].split()))
                continue
            names = [n.strip() for n in open_blocks.pop().split(",")]
            media = " ".join(b for b in open_blocks if b.startswith("@media"))
            if selector in names and media == (f"@media {within}" if within else ""):
                for line in head.split(";"):
                    name, colon, value = line.partition(":")
                    if colon:
                        said[name.strip()] = value.strip()
                        if name.strip() == "flex":
                            said["flex-grow"] = value.split()[0]
    return said


def test_a_job_label_is_sized_from_nothing_and_grows_into_the_room():
    """Source text: the suite has no browser to lay the bar out (errors.js at 768 and 1024 measures it)."""
    task = _declared("#status-bar #status-task")
    assert task["width"] == "0", "a nowrap label's own width must not push the bar"
    assert task["max-width"] == "max-content", "it grows to its whole label and no further"
    assert "var(--status-h)" in task["min-width"], "the gear still shows that a job runs"
    #: The state zone takes the free room: no other zone, and no spacer, competes with it for more than a sliver.
    zones = {name: _declared(f'.status-zone[data-status-zone="{name}"]') for name in ("state", "tools", "control")}
    assert float(zones["state"]["flex-grow"]) >= 100
    assert [float(zones[name]["flex-grow"]) for name in ("tools", "control")] == [0.0, 0.0]


def test_no_width_hides_what_the_more_button_holds():
    """The design rule moved (L-ui-modernisation-6975): the count and Commands gave way at some widths only (820 to 959,
    and 600 to 819); they are rows of the bar's ⋯ at every width now, so no width rule names them."""
    for css in (SHELL, RESPONSIVE):
        assert "#status-notes" not in css and "#status-command" not in css


def test_a_tool_row_fills_its_grid_cell_and_keeps_its_lines_packed():
    # Settings, Tools it can use, is two columns; a row only as tall as its
    # own text ended 27.6px above its neighbour's (toolgrid.js, at display
    # scale 1, 1.25 and 1.5), read as offset dividers.
    widgets = (CSS / "03-dashboard-widgets.css").read_text(encoding="utf-8")
    assert "display: grid;" in _rule(widgets, "#tool-list li")
    assert "align-content: start;" in _rule(widgets, ".tool-row.setting-check")


def test_below_1024_the_bar_keeps_slack_for_a_running_job():
    """Source text: a width rule has no behaviour without a browser (errors.js at 820 measures it). Below 1024 each
    count's words take no room on screen and are still there for a screen reader."""
    # 2026-10-03, errors.js at 820: the filing model warming up (a spinner,
    # "1 running") put Redo at 854 in an 820 window. Below 1024 reminders and
    # the running count keep their icon and number. The key hint went with
    # the Commands button's own chip: it is a row of the ⋯ now, keys beside it
    # (L-ui-modernisation-6975).
    # INBOX 618: Agent, Guide and Find are icons at every width now
    # (tests/test_bars_618.py), so only the two counts' words go here.
    for selector in ("#status-reminders > span:not(:first-child)", "#status-activity > span:not(:first-child)"):
        words = _declared(selector, "(max-width: 1023.98px)")
        assert (words.get("position"), words.get("width"), words.get("overflow")) == ("absolute", "1px", "hidden"), (selector, words)
        for rules in (words, _declared(selector)):
            assert rules.get("display") != "none" and rules.get("visibility") != "hidden", (selector, rules)
