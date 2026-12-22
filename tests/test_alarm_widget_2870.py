"""Source text: where the button sits is layout, which only a browser measures (dashfit.js and the row's numbers).

L-ui-modernisation-2870: the dashboard's Alarm widget keeps Set alarm in view with alarms listed (at 1440 the
button sat 33px under a 328px body with one alarm): with alarms listed the form is behind New alarm, and open it
takes the list's place. A stuck button over the form covered the day chips instead."""

from __future__ import annotations

from pathlib import Path

from tests._app_js import frontend_text

CSS = (Path(__file__).resolve().parents[1] / "frontend" / "css" / "utilities-lazy.css").read_text(encoding="utf-8")


def test_the_form_opens_from_new_alarm_when_alarms_are_listed():
    js = frontend_text("clock-panel.js")
    assert "pane.append(opener, list, empty, form.form);" in js
    assert 'pane.classList.toggle("has-alarms", rows.length > 0);' in js
    assert ".has-alarms > .clock-alarm:not(.is-open)" in CSS
    for part in (".clock-list", ".clock-alarm-new"):
        assert f".has-alarms:has(> .is-open) > {part}" in CSS, part
    assert "position: sticky" not in CSS[CSS.index(".clock-alarm-new,") :][:600]
