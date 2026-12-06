"""L-chat-341 (composer audit 2026-12-06, #25): one consent sentence, one result sentence, no ids."""

from __future__ import annotations

from tessellate.ai import composer_replies
from tessellate.ai.tools import tool_write
from tessellate.entry import manager


def test_one_consent_sentence_in_both_voices():
    for voice in ("natural", "professional"):
        said = composer_replies.act_line(composer_replies.CONFIRM, voice, (), label="Remind you on Friday at 9am: call Priya.")
        assert said == "I will remind you on Friday at 9am: call Priya. Confirm or cancel."


def test_a_retag_result_names_the_tags_and_never_ids(session):
    ids = [manager.create_entry(session, f"# Gym {n}\n\nLeg day {n}.").id for n in range(3)]
    session.commit()
    result = tool_write._tag_note(session, {"note_ids": ids, "add": ["fitness"]})
    assert result["label"] == "ph:tag Tagged 3 notes #fitness.", result["label"]
    assert "note(s)" not in result["label"] and "#" + str(ids[0]) not in result["label"]
