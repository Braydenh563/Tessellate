"""A title-less note's cut first words are never spliced into the sentence about it (hub review of w-chat25back)."""

import pytest

from tests import _ask_set

from tessellate.entry import manager


@pytest.mark.parametrize(("subject", "note", "said"), [
    ("accounting", "ACC2100 mid sem is on 14 April. It covers weeks 1 to 6.", "weeks 1 to 6"),
    ("statistics", "STAT1070 mid sem is on 20 April and covers weeks 1 to 5.", "weeks 1 to 5"),
])
def test_the_sentence_is_said_without_a_cut_title(client, session, subject, note, said):
    manager.create_entry(session, note)
    session.commit()
    text = _ask_set._ask(client, f"what do I need to study for {subject}", [])["text"]
    assert said in text and "…" not in text and "“" not in text and "the acc2100" not in text, text
