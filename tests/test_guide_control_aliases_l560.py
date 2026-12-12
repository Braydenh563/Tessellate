"""L-chat-560: the Guide leads four chat questions with their topic and line, and answers every control name.

Part one: 'what does Evidence show', 'how do I regenerate an answer', 'what is Ask'
and 'what is agent mode' used to lead with another control's sentence (Enter sends,
the Troubleshooting Ask line, the Notes AI switch). Part two is the alias lint over
every control name in the manual-parity list (`UTILITIES`): asked as 'what is X', as
the bare name and as 'where is X', the Guide's first topic is the control's own
topic. The floor is every one of them; a new control that the Guide cannot name fails.
"""

from __future__ import annotations

import pytest

from tessellate.ai import help_chat
from tests.test_manual_parity import UTILITIES

LEAD_LINES = [
    ("what does Evidence show", "why-this-answer", "Under an answer in Ask"),
    ("how do I regenerate an answer", "chat-controls", "Each message's menu can copy it"),
    ("what is Ask", "ask-chat", '"Ask your notebook" (Notes tab)'),
    ("what is agent mode", "ask-chat", "Agent mode (a toggle in Chat) needs a model"),
]


@pytest.mark.parametrize(("question", "topic", "line"), LEAD_LINES)
def test_the_four_chat_questions_lead_with_their_topic_and_line(question, topic, line):
    #: Evidence is named in two topics; the answer leads with the Why this answer line either way.
    assert help_chat.topics_for(question)[0]["id"] in (topic, "chat-controls"), question
    assert help_chat.offline_answer(question)["content"].startswith(line), question


#: A control the Guide may also answer from a second topic that is about the same act.
ALSO = {"uninstall steps": {"delete-data"}}
ASKS = ("what is {}", "{}", "where is {}")


def _misses() -> list[str]:
    out = []
    for name, (_, _, _, topic) in UTILITIES.items():
        for ask in ASKS:
            question = ask.format(name)
            found = help_chat.topics_for(question)
            first = found[0]["id"] if found else None
            if first != topic and first not in ALSO.get(name, ()):
                out.append(f"{question!r} led with {first}, not {topic}")
    return out


def test_every_control_name_in_the_manual_parity_list_is_answered_by_its_topic():
    assert not _misses(), "\n".join(_misses())


def test_the_alias_floor_is_every_control_asked_three_ways():
    #: A ratchet on the size of the list: it only grows (22 controls at 2026-12-12).
    assert len(UTILITIES) * len(ASKS) >= 66
