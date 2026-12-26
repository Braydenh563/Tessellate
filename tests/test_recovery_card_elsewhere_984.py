"""Source text: what renders needs a browser (measured in the running app).

L-world-class-984: on another device the recovery card said "Forgot your
password?, Back to unlock" to a screen reader and never why nothing could be
typed; and it could be minimised on the lock screen, leaving a pill and nothing
else.

The running app's tree over the LAN address is the measure."""

from __future__ import annotations

from pathlib import Path

from tests._app_js import frontend_text

INDEX = (Path(__file__).resolve().parents[1] / "frontend/index.html").read_text(encoding="utf-8")


def test_the_card_is_described_by_its_notice_elsewhere():
    assert 'setAttribute("aria-describedby", "lock-forgot-remote")' in frontend_text("account-recovery.js")


def test_the_card_is_not_a_movable_panel():
    tag = INDEX[INDEX.index('<div id="lock-forgot-card"') :].split(">")[0]
    assert "data-panel-fixed" in tag
