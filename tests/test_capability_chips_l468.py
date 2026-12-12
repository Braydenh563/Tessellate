"""L-chat-468 (owner, 2026-12-12): the capability answer ends Try "what did I
do last week?" and showed no chips in Chat with no model, so the question it
suggests could not be clicked. A question an answer suggests is a chip, beside
the answer's own follow-ons. Seed: `tests/_seed_1031c.py`."""

from __future__ import annotations

import pytest

import tests._seed_1031c as seed_c
from tessellate.ai import ask_chips


def _chips(events: list[dict]) -> list[str]:
    offers = [e.get("offer") or {} for e in events if e.get("type") == "offer"]
    return [a for o in offers for a in [*(o.get("asks") or []), *(x for also in o.get("also") or [] for x in also.get("asks") or [])]]


@pytest.mark.parametrize("chat", [True, False])
def test_the_question_the_capability_answer_suggests_is_a_chip(client, session, monkeypatch, chat):
    seed_c.seed(session)
    go = seed_c.asker(client, monkeypatch, chat=chat)
    history: list[dict] = []
    #: Each rundown picks a different "Try" line (`capability._TRY`), so five turns see them all.
    for question in ("what can you do", "what else can you do", "what can you do for me", "so what can you do", "what can you help with"):
        text, events = go(question, history=history or None)
        suggested = ask_chips.lift(text)
        assert suggested, (question, text)
        chips = _chips(events)
        assert all(ask in chips for ask in suggested), (question, suggested, chips)
        assert len(chips) > len(suggested), ("the answer's own follow-ons stay", question, chips)
        history.append({"question": question, "answer": text})
