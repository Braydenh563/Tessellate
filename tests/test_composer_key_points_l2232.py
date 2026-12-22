"""L-chat-2232: "key points of X" is about X, so no note is missing a "key"."""

from __future__ import annotations

from tessellate.entry import manager
from tests.test_composer_short_answers_l2236 import _ask


def test_key_points_of_a_subject_does_not_report_key_as_missing(client, session):
    manager.create_entry(session, "# Harbor\n\nHarbor is the sailing club project.")
    manager.create_entry(session, "# Harbor launch plan\n\nBeta on 3 November. Invite twenty testers.")
    session.commit()
    said = _ask(client, "key points of Harbor")
    assert "sailing club" in said and "“key”" not in said, said
