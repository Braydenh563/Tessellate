""""When is the Orion deadline?" was answered with the Owner line of the Orion note (audit 1222): the note's own
"Deadline:" line says."""

from __future__ import annotations

import pytest

from tessellate.entry import manager
from tests.test_chat_quiz_route_l283 import _chat


@pytest.mark.parametrize("question", ["when is the Orion deadline?", "when is the deadline for Orion?", "what's the deadline for Project Orion?"])
def test_the_deadline_line_answers(client, session, question):
    manager.create_entry(session, "# Project Orion\nOwner: Sam Lee\nOrion is the billing rewrite.\nDeadline: 30 June 2027")
    session.commit()
    answer = _chat(client, question)["text"]
    #: The day, said once: "30 June 2027: “Deadline: 30 June 2027”" said the day twice.
    #: Moved from the base: the date now names its note before anything else; it is still first and said once.
    assert answer.startswith("30 June 2027, from your ") and answer.count("30 June") == 1, answer
