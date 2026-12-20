"""Source text: the markup and script are asserted as text, the live numbers are in the CHANGELOG line. L-ui-modernisation-604: a blocked notification permission stops reminders firing, so it is a `.notice` with its action, not muted text."""

from __future__ import annotations

from pathlib import Path

HTML = (Path(__file__).resolve().parent.parent / "frontend" / "index.html").read_text(encoding="utf-8")


def test_the_blocked_line_is_a_warn_notice_with_a_how_to_allow_button():
    start = HTML.index("notif-blocked")
    block = HTML[HTML.rindex("<div", 0, start) : HTML.index("</div>", start)]
    assert 'class="notice notice-warn notif-blocked hidden"' in block
    assert "ph-bell-slash" in block and ">How to allow</button>" in block
    assert 'data-help-for="reminders-notif-help"' in block and "icon-only" not in block
