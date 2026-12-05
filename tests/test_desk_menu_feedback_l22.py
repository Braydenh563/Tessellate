"""The desk menu says what it could not do (L-ui-modernisation-22): a refused figure request keeps the menu open with
one line, "Sit on a window" is greyed when the last scan found no window, and the menu says how long a snooze has left.

Reads source text because the menu wording and its greyed row are drawn by `desk-companion.js` in the desk overlay window, which cannot run here; the Python half is asserted as behaviour.
"""

from __future__ import annotations

from pathlib import Path

from tessellate.core import desk_companion as dc
from tests.test_desk_companion import prefs  # noqa: F401
from tests.test_desk_overlay_wiring import FakeRunner, over  # noqa: F401, F811

JS = (Path(__file__).resolve().parents[1] / "frontend" / "js" / "desk-companion.js").read_text(encoding="utf-8")


def test_the_panel_says_whether_a_window_is_there_to_sit_on(over) -> None:  # noqa: F811
    over.set_main_hidden(True)
    runner = FakeRunner.started[0]
    assert "perch" not in over.panel_motion()  # an engine that cannot say adds nothing, so the row stays live
    runner.engine = type("E", (), {"state": "stand", "can_sit_on_window": lambda self: False})()
    assert over.panel_motion()["perch"] is False
    runner.engine = type("E", (), {"state": "stand", "can_sit_on_window": lambda self: True})()
    assert over.panel_motion()["perch"] is True


def test_the_panel_counts_the_snooze_down_in_seconds(over) -> None:  # noqa: F811
    clock = {"t": 1000.0}
    over._now = lambda: clock["t"]  # noqa: SLF001
    over.set_main_hidden(True)
    assert "snooze_left" not in over.panel_motion()
    over.snooze()
    over._snooze_timer.cancel()  # noqa: SLF001
    assert over.panel_motion()["snooze_left"] == dc.SNOOZE_MINUTES * 60
    clock["t"] += 540
    assert over.panel_motion()["snooze_left"] == 60
    clock["t"] += 61
    assert "snooze_left" not in over.panel_motion()


def test_a_refused_request_keeps_the_menu_open_and_says_so() -> None:
    body = JS.split("async function doFigure(name)")[1].split("\n  }\n")[0]
    assert "done === false" in body and 'refusal = "That did not work' in body
    menu = JS.split("async function openMenu(kind)")[1].split("\n  }\n")[0]
    assert "if (refusal) rows.unshift(note(refusal));" in menu and 'refusal = "";' in menu


def test_the_perch_row_is_greyed_with_a_reason_and_the_snooze_line_is_drawn() -> None:
    assert "motion.perch === false" in JS and "No window to sit on right now" in JS
    assert "motion?.snooze_left > 0" in JS and "more min." in JS
