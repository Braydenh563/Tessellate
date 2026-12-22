"""Source text: the markup and script are asserted as text, the live numbers are in the CHANGELOG line. L-ui-modernisation-604: a blocked notification permission stops reminders firing, so it is a `.notice` with its action, not muted text."""

from __future__ import annotations

from pathlib import Path

from tests._app_js import frontend_text

HTML = (Path(__file__).resolve().parent.parent / "frontend" / "index.html").read_text(encoding="utf-8")


def test_the_blocked_line_is_a_warn_notice_with_a_how_to_allow_button():
    start = HTML.index("notif-blocked")
    block = HTML[HTML.rindex("<div", 0, start) : HTML.index("</div>", start)]
    assert 'class="notice notice-warn notif-blocked hidden"' in block
    assert "ph-bell-slash" in block and ">How to allow</button>" in block
    # The worded action stays worded; the only icon-only button is the closing x (2026-12-21).
    allow = block[block.index("<button") : block.index(">How to allow</button>")]
    assert 'data-help-for="reminders-notif-help"' in allow and "icon-only" not in allow


def test_the_reminders_line_closes_on_this_device():
    """The owner, 2026-12-21: "can I close this notification". The closable notice recipe
    (DESIGN.md): the icon-only x is the last child; it hides the Reminders line on this
    device, and Settings keeps its line (the boot size cap left no room to forget it)."""
    start = HTML.index("notif-blocked")
    block = HTML[HTML.rindex("<div", 0, start) : HTML.index("</div>", start)]
    assert block.rstrip().endswith('<i class="ph ph-x" aria-hidden="true"></i></button>')
    assert 'id="notif-x" class="ghost small icon-only" data-dismiss="notice"' in block
    #: The stated intent moved (owner, 2026-12-22, an Allow button and this browser's
    #: steps): the logic left boot JS for reminder-notify.js. The x still holds its pref.
    js = frontend_text("reminder-notify.js")
    assert '!(mine && (prefs.get("notifOff")' in js
    assert 'event.target.closest("#notif-x")' in js and 'prefs.set("notifOff", 1)' in js
