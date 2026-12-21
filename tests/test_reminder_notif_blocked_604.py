"""Source text: the markup and script are asserted as text, the live numbers are in the CHANGELOG line. L-ui-modernisation-604: a blocked notification permission stops reminders firing, so it is a `.notice` with its action, not muted text."""

from __future__ import annotations

from pathlib import Path

from tests._app_js import app_js_text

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
    js = app_js_text()
    body = js[js.index("function syncNotifBlocked()") :]
    body = body[: body.index("\n}\n")]
    assert '!blocked || prefs.get("notifOff") && line.querySelector("#notif-x")' in body
    assert 'e.target.closest("#notif-x") && (prefs.set("notifOff", 1), syncNotifBlocked())' in js
