"""L-chat-557 (hub decision 2026-12-12, from L-chat-488): one fallback per answer.
"Nothing in these notes answers that" stays the L-chat-40 floor; a second
sentence in the same answer that says the same thing is the duplicate and goes.
Repro: "order me a pizza" said "That is not something this app can do" and then
"I can't find anything about order"; "what is happening on 24 November" wrapped
a correct date list in "Nothing in these notes answers that" because a month
read as a typed name the notes lacked."""

from __future__ import annotations

import re
from datetime import date

from tessellate.ai import composer
from tests import _composer_eval

_NO = _composer_eval._NO_ANSWER


def _ood(question: str) -> str:
    data = _composer_eval._fixture("ood_1010.json")
    return composer.compose(question, data["notes"], today=date.fromisoformat(data["today"]))["text"]


def test_an_act_the_app_lacks_says_no_once_and_keeps_the_closest_note():
    for question in ("order me a pizza", "send an email to Sam"):
        text = _ood(question)
        assert text.startswith("That is not something this app can do."), text
        assert "closest" in text.lower(), text
        assert len(_NO.findall(text)) == 1, text


def test_every_out_of_domain_answer_says_no_exactly_once():
    rows = _composer_eval.run_ood()
    twice = [r["question"] for r in rows if len(_NO.findall(r["text"])) > 1]
    assert twice == []


def test_a_date_question_is_about_the_notebook_not_the_world():
    notes = [{"id": 3, "title": "", "content": "Met Maya for coffee on the hill.", "created_at": "2026-11-24T09:00:00", "tags": []}]
    for question in ("what is happening on 24 November", "what happened on Tuesday"):
        result = composer.compose(question, notes, today=date(2026, 11, 26))
        assert not result.get("out_of_domain"), result["text"]
        assert not re.search(r"(?i)nothing in these notes answers that", result["text"])
