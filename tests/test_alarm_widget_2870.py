"""Source text: where the button sits is layout, which only a browser measures (dashfit.js and the row's numbers).

L-ui-modernisation-2870: the dashboard's Alarm widget keeps Set alarm in view with alarms listed (at 1440 the
button sat 33px under a 328px body with one alarm): the list is capped in a widget and the form's button sticks
to the widget's foot."""

from __future__ import annotations

from pathlib import Path

from tests._app_js import frontend_text

CSS = (Path(__file__).resolve().parents[1] / "frontend" / "css" / "utilities-lazy.css").read_text(encoding="utf-8")


def _rule(selector: str) -> str:
    assert f"\n{selector} {{" in CSS, selector
    return CSS.split(f"\n{selector} {{", 1)[1].split("}")[0]


def test_set_alarm_sticks_to_the_foot_of_a_widget():
    rule = _rule(".dash-body .clock-alarm > .clock-actions")
    assert "position: sticky;" in rule and "bottom: calc(-1 * var(--space-1));" in rule and "background:" in rule


def test_the_alarms_listed_in_a_widget_scroll_rather_than_push_the_form_away():
    assert "max-height:" in _rule(".dash-body .clock-list.clock-alarms")
    assert 'clockEl("ul", "clock-list clock-alarms")' in frontend_text("clock-panel.js")
