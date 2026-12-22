"""L-chat-2420: a list entry past the second is an answer too ("Gym 30" is not a date heading)."""

from __future__ import annotations

import pytest

from tessellate.ai.composer_digest_lines import _DAY_HEADING
from tessellate.entry import manager
from tests.test_composer_short_answers_l2236 import _ask


@pytest.mark.parametrize("question", ["how much is the gym", "gym"])
def test_a_later_entry_of_a_bills_list_is_answered(client, session, question):
    manager.create_entry(session, "# Bills\n\nNetflix 12.99\nSpotify 10.99\nGym 30\nPhone 25")
    session.commit()
    said = _ask(client, question)
    #: A bare word is an overview, so the rest may follow under Also; the named entry must lead.
    assert said.startswith("Gym 30"), said


@pytest.mark.parametrize("line", ["Gym 30", "Phone 25", "Room 12", "Page 3 2026", "25 miles"])
def test_a_word_and_a_number_is_not_a_date_heading(line):
    assert not _DAY_HEADING.match(line)


@pytest.mark.parametrize("line", ["Saturday 24 October.", "Diary: Saturday, 24 October 2026", "Oct 24", "3 Sept", "May 5"])
def test_a_date_heading_is_still_one(line):
    assert _DAY_HEADING.match(line)
