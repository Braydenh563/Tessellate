"""Source text: what is drawn and where the focus lands need a browser, and the
sweep named below measures them; these hold the rules that sweep rests on. The
status bar speaks when something changed (L-ui-modernisation-6975).

At rest the bar drew 15 controls at 1440. The seven that only open something
sit behind one ⋯; each comes back out while it has something to say. Measured
with `scratchpad/ui-sweeps/statusmore.js` at 1440, 1024, 820, 700, 600 and 390, both
modes, keyboard only.
"""

from __future__ import annotations

import re
from pathlib import Path

from tessellate.core import lanlive, lantrust
from tests._app_js import frontend_text

ROOT = Path(__file__).resolve().parents[1]
SHELL = (ROOT / "frontend" / "css" / "00-tokens-shell.css").read_text(encoding="utf-8")
INDEX = (ROOT / "frontend" / "index.html").read_text(encoding="utf-8")
FOOTER = INDEX.split('<footer id="status-bar"', 1)[1].split("</footer>", 1)[0]
STATUS = (ROOT / "frontend" / "js" / "status-bar.js").read_text(encoding="utf-8")

#: The Guide joined them so the bar is back to three doorways (`test_control_counts_646`).
#: Behind the ⋯ at rest, and the way each says it has news.
TUCKED = {"status-notes", "status-command", "status-agent", "status-guide", "status-tray", "status-lan", "status-nav-history"}


def _tag(ident: str) -> str:
    found = re.search(rf'<button id="{ident}"[^>]*>', FOOTER)
    assert found, f"{ident} left the status bar"
    return found.group(0)


def test_the_seven_that_only_open_something_are_tucked_and_nothing_else_is():
    """Source text: which controls carry `data-tuck`."""
    tucked = {re.search(r'id="([^"]+)"', tag).group(1) for tag in re.findall(r"<button[^>]*\bdata-tuck\b[^>]*>", FOOTER)}
    assert tucked == TUCKED


def test_each_tucked_control_is_a_row_of_a_group_the_menu_draws():
    """Source text: the markup is the menu's only list, so a group it does not draw would lose a control."""
    drawn = set(re.findall(r'"(\w+)"', re.search(r"const tucked = \(\) => \[([^\]]*)\]", STATUS).group(1)))
    assert {re.search(r'data-tuck="(\w+)"', _tag(ident)).group(1) for ident in TUCKED} == drawn


def test_news_brings_a_control_back_out():
    """Source text: the one rule that tucks lets four things through, and each owner sets its own."""
    rule = re.search(r"(?:(?<=[{}])|\A)[^{}]*#status-bar \[data-tuck\]:not\(([^{]*)\) \{\s*display: none;", SHELL)
    assert rule, "the tuck rule is gone"
    for way in ("[data-live]", ".has-count", ".status-reveal", '[aria-haspopup="dialog"][aria-expanded="true"]'):
        assert way in rule.group(1), way
    #: A carried card is dropped on the tray, so the tray is there while one is held.
    assert re.search(r":root\.obj-dragging #status-tray[^{]*\{\s*display: inline-flex;", SHELL)
    assert 'const { dataset } = $("status-agent");' in frontend_text("agent-activity.js")
    assert '$("status-lan")?.toggleAttribute("data-live", lanHasNews(state));' in frontend_text("lan-watch.js")


def test_a_switched_off_control_is_in_neither_place():
    """Source text: the slot switched off in Settings wins over news and over the menu."""
    assert ".status-slot-off" in STATUS.split("const tucked = ", 1)[1].split("\n", 1)[0]
    off = SHELL.index("[data-status-slot].status-slot-off {")
    assert "display: none;" in SHELL[off : SHELL.index("}", off)]


def test_the_bar_is_one_ink_in_three_groups():
    """Source text: no ground on the AI dot, `--space-6` between the zones, no drawn seam."""
    dot = SHELL[SHELL.index("#status-bar .ai-status {") :]
    assert "background: none;" in dot[: dot.index("}")]
    bar = SHELL[SHELL.index("\n#status-bar {") :]
    assert "gap: var(--space-6);" in bar[: bar.index("\n}")]
    seam = re.search(r'\.status-zone\[data-status-zone="control"\] \{([^}]*border-left:[^}]*)\}', SHELL)
    assert not seam, "the seam before the history group is drawn again"


def test_other_devices_is_news_only_while_one_is_using_the_app(monkeypatch):
    lantrust.reset_for_tests()
    try:
        monkeypatch.setitem(lanlive._state, "server", None)
        clock = {"now": 1_000_000.0}
        monkeypatch.setattr(lantrust.time, "time", lambda: clock["now"])
        assert lanlive.in_use() is False
        before = lantrust.version()
        lantrust.note_used()
        assert lanlive.in_use() is True
        assert lantrust.version() > before, "the window waiting in lan-watch is told at once"
        #: A page asking for its files is one arrival, not one wake each.
        after = lantrust.version()
        clock["now"] += 5
        lantrust.note_used()
        assert lantrust.version() == after
        clock["now"] += lantrust.IN_USE_SECONDS + 1
        assert lanlive.in_use() is False
        #: A phone holding a stream open makes no new connection and is still there.
        server = type("S", (), {"server_state": type("T", (), {"connections": {object()}})()})()
        monkeypatch.setitem(lanlive._state, "server", server)
        assert lanlive.in_use() is True
    finally:
        lantrust.reset_for_tests()


def test_a_press_before_the_tray_has_loaded_is_answered_when_it_has():
    """Source text: the tray's script is lazy, and a press it was not there for was lost with the button left out."""
    tray = frontend_text("obj-tray.js")
    wired = tray.index("wireHelpPopover(button, panel);")
    late = tray[wired:].split('if (button.classList.contains("status-reveal")', 1)[1]
    assert 'matches("body, #status-bar *")) button.click();' in late, "it opens over whatever the person went on to"


def test_the_more_menu_is_read_after_the_frame_not_in_the_observers_turn():
    """Source text: the cost is a forced restyle inside a MutationObserver callback, which no fake DOM has (L-general-6366)."""
    source = frontend_text("status-bar.js")
    assert "if (ours.length) syncSoon();" in source
    assert "if (!due) afterFrames(() => ((due = false), sync()));" in source


def test_a_bar_still_over_after_shedding_drops_the_guide_label():
    """Source text: 600px with an agent running cut Redo by 23px (statusmore.js)."""
    js = frontend_text("js/shell-reminders.js")
    assert 'bar.classList.add("status-tight")' in js
    assert 'bar.classList.remove("status-tight")' in js
    assert "#status-bar.status-tight #status-guide > span" in SHELL
