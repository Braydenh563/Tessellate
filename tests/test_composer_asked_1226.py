"""The composer over the measured set (`_composer_asked.py`), in the Chat and the Statistics page's ask box, with no
model: each class keeps at least the share it has reached, on the questions fixed against and on the quarter held back."""

from __future__ import annotations

import os

import pytest

from tests import _composer_asked as asked
from tests import _composer_book as nb
from tests._clock import pin_clock

GROUPS = list(dict.fromkeys(a.group for a in asked.ASKED))
RUNS = {"chat": asked.in_chat, "ask": asked.in_the_ask_box, "statistics": asked.in_statistics}
PLACES = [(where, g) for where in RUNS for g in GROUPS if where == "chat" or g not in asked.CHAT_ONLY]

#: The answers right in each class: (of the questions fixed against, of those held back). They only go up: a miss of
#: the first kind is listed by `python -m tests._composer_asked <COMPOSER_SCORES folder> <class>`.
FLOORS = {
    "chat": {
        "count": (27, 4), "list": (28, 3), "sum": (12, 1), "average": (11, 1), "extreme": (30, 3), "compare": (11, 2), "group": (18, 4),
        "filter": (28, 7), "missing": (29, 9), "dates": (20, 5), "spec": (22, 6), "know": (28, 6), "summary": (13, 0), "howto": (7, 5),
        "smalltalk": (8, 2), "act": (10, 2), "scope": (5, 3), "unanswerable": (7, 1), "talk-data": (32, 7), "talk-prose": (15, 4),
    },
    "ask": {
        "count": (27, 4), "list": (27, 3), "sum": (12, 1), "average": (11, 1), "extreme": (30, 3), "compare": (11, 2), "group": (18, 4),
        "filter": (28, 7), "missing": (29, 9), "dates": (20, 5), "spec": (22, 6), "unanswerable": (7, 1), "talk-data": (32, 7),
    },
    "statistics": {
        "count": (27, 4), "list": (28, 3), "sum": (12, 2), "average": (11, 1), "extreme": (30, 4), "compare": (11, 3), "group": (18, 4),
        "filter": (28, 7), "missing": (29, 10), "dates": (20, 6), "spec": (22, 6), "unanswerable": (7, 1), "talk-data": (32, 7),
    },
}
#: Classes answered in prose, where most answers opening alike would be a machine's voice.
PROSE = ("know", "summary", "talk-prose", "smalltalk", "howto")


@pytest.fixture()
def notebook(session, monkeypatch):
    pin_clock(monkeypatch, nb.NOW)
    nb.add(session)


@pytest.mark.parametrize(("where", "group"), PLACES, ids=[f"{w}-{g}" for w, g in PLACES])
def test_a_class_of_questions(client, notebook, where, group):  # noqa: ARG001
    got = [RUNS[where](client, a) for a in asked.ASKED if a.group == group]
    if os.environ.get("COMPOSER_SCORES"):
        asked.kept(got, os.environ["COMPOSER_SCORES"])
        return
    assert not [q for g in got for q, _, why in g.turns if why == "LEAK"]
    seen, held = FLOORS[where][group]
    missed = [(q, said[:200], why) for g in got if not g.asked.held for q, said, why in g.turns if why]
    assert asked.right(got, held=False) >= seen, "\n".join(map(str, missed))
    #: Which one is not said: a question held back is not to be fixed by itself.
    assert asked.right(got, held=True) >= held, f"{where} {group}: {asked.right(got, held=True)} of the held-back questions are right, and {held} were"
    if group in PROSE:
        first, times = asked.openings(got).most_common(1)[0]
        assert times <= max(2, sum(len(g.turns) for g in got) // 5), f"{times} answers open \u201c{first}\u201d"


def test_the_set_is_large_and_a_quarter_of_it_is_held_back():
    questions = [q for a in asked.ASKED for q, _ in a.turns]
    assert len(questions) >= 300
    assert 0.15 <= sum(a.held for a in asked.ASKED) / len(asked.ASKED) <= 0.35
