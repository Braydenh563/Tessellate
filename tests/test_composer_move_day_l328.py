"""L-chat-328 (composer audit 2026-12-06, #12): "move X to <day>" reschedules;
a move never makes a category named for a day."""

from __future__ import annotations

from datetime import datetime

from tessellate.ai import commands

NOW = datetime(2026, 12, 6, 10)


def test_move_to_a_day_reschedules():
    found = commands.read("move Doctor appointment to Saturday", NOW)
    assert found["intent"] == "reschedule", found
    assert found["about"] == "Doctor appointment"
    assert found["due_at"].date().isoformat() == "2026-12-12"


def test_move_to_a_day_with_a_time_reschedules():
    assert commands.read("move the dentist to friday at 3pm", NOW)["intent"] == "reschedule"


def test_a_pronoun_move_to_a_day_never_files_under_the_day():
    found = commands.read("move it to Saturday", NOW)
    assert found is None or found["intent"] != "move", found


def test_a_real_category_still_moves():
    assert commands.read("move the sourdough note to Cooking", NOW)["intent"] == "move"
    assert commands.read("move the sourdough note to the Saturday category", NOW)["intent"] == "move"
