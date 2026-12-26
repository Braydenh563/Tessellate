"""L-chat-1543: a held clock directive shows the model the asked time worked out, not a fixed example.

Measured on Qwen2.5-1.5B (llama-server, real inference): told "write every clock time on the 24 hour clock,
as 19:30", the model answered "3:30 pm, which is 19:30" for a meeting at 3:30 pm in 2 of 12 turns, and the
grounding fallback rightly swapped those replies for the composed draft, which has no time. With the asked
time converted in the line ("3:30 pm is 15:30"), 16 of 16 turns said 15:30.
"""

from __future__ import annotations

from tessellate.ai import chat_directives as cd


def test_the_asked_time_is_worked_out_in_the_line():
    line = cd._line(("clock24",), (), "A meeting starts at 3:30 pm. When is it?")
    assert "3:30 pm is 15:30" in line
    assert "19:30" not in line


def test_the_other_clock_too():
    assert "19:00 is 7pm" in cd._line(("clock12",), (), "Dinner at 19:00?")


def test_no_time_asked_keeps_the_fixed_example():
    assert cd._line(("clock24",), (), "hello") == cd._line(("clock24",), ())


def test_the_turn_carries_what_was_asked():
    turn = cd.begin("A meeting starts at 3:30 pm. When is it?", [{"question": "x", "answer": "ok", "held": ["clock24"]}])
    assert turn.asked.startswith("A meeting")
