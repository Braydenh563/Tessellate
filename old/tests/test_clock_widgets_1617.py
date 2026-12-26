"""The Stopwatch and Alarm dashboard widgets (INBOX 1617, the owner: "additional
alarm and stopwatch widgets"). Each is one tab of the Clock drawn with no strip
through the popup's own build (`only`), over the same running clocks and the
same reminders: no second copy of either. Since the 2026-12-22 redesign the
panel is clock-panel.js and each tab owns its own clocks."""

from __future__ import annotations

import re
from pathlib import Path

from tests._app_js import with_pieces

ROOT = Path(__file__).resolve().parents[1]
CLOCK = (ROOT / "frontend/js/clock-panel.js").read_text(encoding="utf-8")
OPS = (ROOT / "frontend/js/utility-tools.js").read_text(encoding="utf-8")
DASH = with_pieces("dashboard.js")
PANES = (ROOT / "frontend/js/settings-panes.js").read_text(encoding="utf-8")
CSS = (ROOT / "frontend/css/utilities-lazy.css").read_text(encoding="utf-8")


def test_stopwatch_and_alarm_are_widgets_of_their_own():
    table = DASH.split("const POPUP_WIDGETS = {", 1)[1].split("\n  };", 1)[0]
    assert 'openClockPanel.inline("stopwatch", body, { only: true })' in table
    assert 'openClockPanel.inline("alarm", body, { only: true })' in table
    for kind in ("stopwatch", "alarm"):
        assert re.search(rf'^\s+{kind}: \{{ title: "ph:[\w-]+ \w+", description: "[^"]{{20,}}"', table, re.M)


def test_the_tools_name_those_widgets_and_the_clock_keeps_the_timer():
    def widget(tool_id: str) -> str:
        block = PANES.split(f'id: "{tool_id}"', 1)[1].split("\n  },", 1)[0]
        return re.search(r'widget: "(\w+)"', block).group(1)

    assert widget("timer") == "clock"
    assert widget("stopwatch") == "stopwatch"
    assert widget("alarm") == "alarm"


def test_one_pane_no_strip_and_a_list_of_its_own_kind():
    build = CLOCK.split("function clockPanelBuild(", 1)[1].split("\n  }\n", 1)[0]
    assert "only = false" in build and ".filter(([key]) => !only || key === tab)" in build
    # No tab strip is appended for a single pane, and only that tab's pane is built.
    assert "...(only ? [] : [strip]), ...Object.values(panes)" in build
    # Each tab lists its own clocks (it was one shared "running" list, filtered per view).
    for start, kind in (("function timerPane(", "timer"), ("function watchPane(", "stopwatch")):
        assert f'c.kind === "{kind}"' in CLOCK.split(start, 1)[1].split("\n  }\n", 1)[0]
    assert ".clock-only .clock-time {" in CSS


def test_the_alarm_is_still_an_ordinary_reminder_and_the_stopwatch_keeps_laps():
    assert "addReminder(text, local(at)" in OPS
    assert 'clockEl("table", "clock-laps")' in CLOCK and "utilityOps.lapRows(laps)" in CLOCK


def test_lap_never_moves_as_laps_grow_1651():
    # The card is anchored to the window's foot: a list that grew per press lifted the Lap button 18px each
    # time. The popup's height is fixed now and the laps come after the buttons in the card, so nothing
    # above them moves (it was a min-height that reserved the laps' room).
    card = re.search(r"\.sheet-card\.clock-card \{([^}]+)\}", CSS).group(1)
    assert re.search(r"(?<![-\w])height: min\(", card)
    watch = CLOCK.split("function watchItem(", 1)[1].split("\n  }\n", 1)[0]
    assert "el.append(head, figure, clockActions(side, main), laps.wrap)" in watch
