"""The tool offered under a note answer is named (the owner, 2026-12-13).

"The app has a tool for that too. Open its Help topic for the steps." named
neither the tool nor the topic. The offer says the tool's name, and a step
sentence too long to repeat points to that named topic.
"""

from __future__ import annotations

import pytest

from tessellate.ai import composer_help

ANSWER = {"shape": "overview", "parts": [("note", "Garden note about tomatoes")], "text": "Garden note about tomatoes"}


@pytest.mark.parametrize(("question", "named"), [("notes", "Capturing a note"), ("timer", "Clock"), ("phone", "On your phone")])
def test_the_offer_names_the_tool(question, named):
    said = composer_help.offered(dict(ANSWER), question)["text"]
    assert "Open its Help topic" not in said, said
    tail = said.split("tool for that too", 1)[1]
    assert named.lower() in tail.lower(), said


def test_a_long_step_points_to_the_named_topic():
    line = composer_help._short_line("word " * 40, "phone")  # noqa: SLF001
    assert "its Help topic" not in line and "On your phone" in line, line
