"""The sentence that answers the verb asked leads: a complaint, not the count of testers above it."""

from __future__ import annotations

import pytest

from tessellate.ai import cite_marks
from tests.test_note_named_8504 import answer_text


@pytest.mark.parametrize("note", [
    "Beta testers: 41 testers active. Several complained the sync is slow.",
    "# Beta testers\n41 testers active.\nThey complained that the export button is hidden.",
])
def test_the_complaint_leads(client, note):
    client.post("/entries", json={"content": note})
    said = cite_marks.plain(answer_text(client.post("/chat/stream", json={"question": "what did beta testers complain about"})))
    assert said.index("complained") < said.index("41 testers"), said
