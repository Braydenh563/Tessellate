"""The "ask it anything" eval (owner, 2026-12-07): owner-style questions over
a notebook holding every kind of object, through the Chat composer with no
model and through the chat agent's tool list.

The questions, the notebook and the classifier live in `tests/_anything_eval.py`.
`PYTHONPATH=src:. python -m tests._anything_eval` prints the whole matrix
(Ask, Chat, the agent, the popup and the Guide). This file gates two columns:
Chat, the surface the owner names first, and the agent's reach. Each question
the app fails today is a strict xfail that names its LEDGER row, so a fix
turns it into an XPASS that has to drop its marker.
"""

from __future__ import annotations

from collections import Counter

import pytest

from tests import _anything_eval as ev
from tests._clock import pin_clock

#: What the Chat composer gets wrong today (measured 2026-12-07, eval6; L-chat-382 to 388 fixed on 2026-12-12).
CHAT_FAILS = set(
    "ac02 ac08 ac10 ac12 ac13 re03 st02 st05 st06 st07 st08 "
    "sg03 sg04 sg05 sg06 sg08 sg09 mn02 mn03 mn04 mn06 mn07 mn11 mn12 mn13".split()
)

#: What no agent tool can do today: no `until`, no cross-kind lister, no
#: `list_boards`, no `object_history`, no `set_setting`, no study tools, and
#: reads that match no word by meaning.
AGENT_FAILS = set(
    "dr01 dr02 dr03 dr04 dr05 dr06 dr07 dr08 dr09 dr10 dr11 eh01 eh02 eh03 eh04 eh05 eh06 eh07 eh08 "
    "in01 in02 in06 in08 in11 in12 se02 se05 se09 se11 ac02 ac10 ac13 st02 st05 st06 st07 st08 "
    "sg03 sg04 sg05 sg06 sg08 sg09 mn02 mn03 mn04 mn05 mn06 mn07 mn11 mn12 mn13 "
    #: The exact and compound requests added 2026-12-12: no tool dates a file, lists edits or finds two kinds at once.
    "dr12 dr13 dr14 eh09 eh10 eh11 in15 in16 se12 se14".split()
)


@pytest.fixture(scope="module")
def notebook(tmp_path_factory):
    """One notebook for every question: the questions only read (an act
    stops at its confirm card), so building it once is the difference between
    one build and 157. Its own `deps` setup, as tests/eval does."""
    from fastapi.testclient import TestClient

    from tessellate.core import deps
    from tests.fakes import FakeEmbeddingService, FakeOllama

    patch = pytest.MonkeyPatch()
    moment = {"now": ev.NOW}
    pin_clock(patch, lambda: moment["now"])
    folder = tmp_path_factory.mktemp("anything-eval")
    patch.setenv("TESSELLATE_PARSE_INLINE", "1")
    patch.setenv("TESSELLATE_RUN_DIR", str(folder / "run"))
    deps.reset_app_state()
    deps.init_app_state(data_dir=folder / "data")
    deps.override_ai(ollama=FakeOllama(running=False), embeddings=FakeEmbeddingService(available=False))
    from tessellate.api.app import create_app

    client = TestClient(create_app())
    session = deps.get_db().session()
    ev.build(client, session, moment)
    yield client, session
    session.close()
    deps.reset_app_state()
    patch.undo()


@pytest.fixture(autouse=True)
def _on_the_eval_day(monkeypatch):
    """conftest's `_fixed_day` moves the day to 1 August for every test; the
    questions ask about November 2026."""
    pin_clock(monkeypatch, ev.NOW)


def test_the_question_set_is_the_size_the_audit_claims():
    ids = [q.id for q in ev.QUESTIONS]
    assert len(ids) >= 120
    assert len(set(ids)) == len(ids), "duplicate question ids"
    sizes = Counter(q.family for q in ev.QUESTIONS)
    assert min(sizes.values()) >= 6, sizes
    assert {"date range", "calculation", "units", "edit history", "inventory", "search objects", "actions",
            "settings", "advise", "guide", "by meaning"} <= set(sizes)


def test_the_fail_lists_name_real_questions():
    ids = {q.id for q in ev.QUESTIONS}
    assert CHAT_FAILS <= ids and AGENT_FAILS <= ids


def _marked(ids: set[str]) -> list:
    return [
        pytest.param(q, id=q.id, marks=pytest.mark.xfail(strict=True, reason="fails today (anything eval 1207; the 133 questions alike are LEDGER L-chat-392)"))
        if q.id in ids else pytest.param(q, id=q.id)
        for q in ev.QUESTIONS
    ]


@pytest.mark.parametrize("q", _marked(CHAT_FAILS))
def test_chat_answers(notebook, q):
    client, _ = notebook
    words, cards = ev.ask_surface(client, q, "chat")
    assert ev.classify(q, words, cards) == "ok", (q.text, ev.missing(q, words, cards), words[:300])


@pytest.mark.parametrize("q", _marked(AGENT_FAILS))
def test_the_agent_can_reach_it(notebook, q):
    client, session = notebook
    chat = ev.classify(q, *ev.ask_surface(client, q, "chat")) if q.via_act else ""
    assert ev.agent_reach(q, chat, session) == "ok", (q.text, q.agent)
