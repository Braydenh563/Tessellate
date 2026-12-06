"""L-chat-335: one time formatter that follows the time_format setting; a pipe table is said as label: value pairs."""

from __future__ import annotations

from datetime import datetime

import pytest

from tessellate.ai import composer_clean, recognise

AT = datetime(2026, 12, 6, 19, 0)
HALF = datetime(2026, 12, 6, 9, 30)


@pytest.fixture(autouse=True)
def _reset():
    yield
    recognise.configure_time_format("auto")


def test_clock_time_follows_the_setting():
    recognise.configure_time_format("12")
    assert (recognise.clock_time(AT), recognise.clock_time(HALF)) == ("7pm", "9:30am")
    recognise.configure_time_format("24")
    assert (recognise.clock_time(AT), recognise.clock_time(HALF)) == ("19:00", "09:30")


def test_a_flattened_table_is_label_value_pairs():
    line = "Gym: | Lift | October | November | | --- | --- | --- | | Squat | 70 kg | 85 kg | | Bench | 55 | 67.5 |"
    said = composer_clean.line(line)
    assert "|" not in said and "---" not in said
    assert said == "Gym: Squat: October 70 kg, November 85 kg; Bench: October 55, November 67.5."


def test_a_line_without_a_table_is_untouched():
    assert composer_clean.table_pairs("Plain line | with one pipe") == "Plain line | with one pipe"
