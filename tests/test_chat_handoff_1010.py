"""The model hands off to the composed answer on every failure (CHAT_PLAN Phase 10, `handoff_1010.json`, L-chat-22).

25 questions, each asked with its one note under the six failures of
`tests/test_chat_degrades.py` (150 turns, on the fake transport: CLAUDE.md
section 4). Each leaves the composed text, the line that says why (the model
stopped, or the notes back none of its answer), never an error-only bubble,
and `composition.fallback` true on the stats.
"""

from __future__ import annotations

import json
from datetime import datetime
from pathlib import Path

import pytest

from tessellate.ai import cite_marks, composer_subject
from tessellate.api.chat_said import MODEL_STOPPED_NOTE, MODEL_UNBACKED_NOTE
from tessellate.entry import manager
from tests._clock import pin_clock
from tests.test_chat_degrades import FAILURES, _Failing, _final
from tests.test_composer_route_688 import _ask

ROWS = json.loads((Path(__file__).parent / "fixtures/composer/handoff_1010.json").read_text(encoding="utf-8"))["rows"]


def test_the_set_is_twenty_five_questions_under_six_failures():
    assert len(ROWS) == 25 and len(FAILURES) == 6
    assert len({r["question"] for r in ROWS}) == 25


@pytest.mark.parametrize("row", ROWS, ids=[r["title"] for r in ROWS])
def test_every_failure_leaves_the_composed_answer(ai_client, fake_ollama, session, monkeypatch, row):
    from tessellate.core import deps

    #: The answers say how long ago a note was written and date its relative days.
    pin_clock(monkeypatch, datetime(2026, 10, 5, 9))
    manager.create_entry(session, f"# {row['title']}\n\n{row['note']}")
    session.commit()
    for failure, stream in FAILURES.items():
        monkeypatch.setattr(deps, "get_ollama", lambda stream=stream: _Failing(fake_ollama, stream))
        out = _ask(ai_client, row["question"], notes_only=True, use_tools=False, answer_from="ai")
        final = _final(out)
        #: L-chat-482 says a subjectless note line back with its "you" ("Ran 5 km" is "You ran 5 km"); either is the composed answer.
        #: Without the full stop: the answer kept is the no-model one (32d0d6cecb), which may go on ", written today.".
        #: "When are ..." is answered with the when alone, so that row holds "Wednesdays at 5pm": the hour is the half that may not be lost.
        said_as = (row["composed"], composer_subject.give_subject(row["composed"]))
        #: Read without its links: the note it is from is named by a link that opens it (L-chat-8504).
        #: Moved from the base: a named note is now a link to it (the CHANGELOG line "an answer names the note it speaks of").
        assert any(said.rstrip(".") in cite_marks.plain(final) for said in said_as), (failure, final)
        assert (MODEL_UNBACKED_NOTE if failure == "unsupported" else MODEL_STOPPED_NOTE) in final, (failure, final)
        assert "Lisbon" not in final and "2019" not in final, (failure, final)
        assert final.strip() not in (MODEL_STOPPED_NOTE, MODEL_UNBACKED_NOTE), (failure, final)
        stats = out.get("stats") or [{}]
        assert stats[-1].get("composition", {}).get("fallback") is True, (failure, stats)
