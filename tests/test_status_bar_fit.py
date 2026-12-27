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


def test_a_job_label_is_sized_from_nothing_and_grows_into_the_room():
    task = _rule(SHELL, "#status-bar #status-task")
    assert "width: 0;" in task
    assert "max-width: max-content;" in task
    assert "min-width: calc(var(--status-h) + var(--space-3));" in task
    # The zone takes the free room so the bar needs no spacer.
    state = SHELL[SHELL.index('.status-zone[data-status-zone="state"] {') :][:4000]
    assert "flex-grow: 1000;" in state[: state.index("}")]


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
    """Source text: the words go only while a job runs in a window under 1024, and the sheet says so whatever is running."""
    # 2026-10-03, errors.js at 820: the filing model warming up (a spinner,
    # "1 running") put Redo at 854 in an 820 window. Below 1024 reminders and
    # the running count keep their icon and number; the words stay readable to
    # a screen reader (clipped, never `display: none`). The key hint went with
    # the Commands button's own chip: it is a row of the ⋯ now, keys beside it
    # (L-ui-modernisation-6975).
    block = SHELL[SHELL.index("@media (max-width: 1023.98px) {") :]
    block = block[: block.index("\n}\n")]
    # INBOX 618: Agent, Guide and Find are icons at every width now
    # (tests/test_bars_618.py), so only the two counts' words go here.
    for selector in (
        "#status-reminders > span:not(:first-child)",
        "#status-activity > span:not(:first-child)",
    ):
        assert selector in block, selector
    hidden = block[block.index("#status-activity > span:not(:first-child) {") :]
    hidden = hidden[: hidden.index("}")]
    assert "clip-path: inset(50%);" in hidden and "display: none" not in hidden
