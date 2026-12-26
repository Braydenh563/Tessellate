"""Chips follow the conversation (L-chat-951, Fable audit composer 2026-12-20, F-16).

'bye' and 'whats up' after an answer offered that answer's next asks ("Remind me about
Mum the day before"), and every miss offered the generic trio. A sign-off offers none; a
miss offers questions about the notebook's own subjects. Fake transport, no model.
"""

from __future__ import annotations

import json

from tessellate.entry import manager

GENERIC = {"What did I write this week?", "Notebook statistics", "What can you do?"}


def _events(client, question, history=None):
    body = {"question": question, "use_tools": False, "history": history or []}
    with client.stream("POST", "/chat/stream", json=body) as response:
        assert response.status_code == 200
        return [json.loads(line) for line in response.iter_lines() if line]


def _asks(events):
    return [a for e in events if e.get("type") == "offer" for a in (e.get("offer") or {}).get("asks") or []]


def _seed(client, session):
    for title, body in [("Mid sem", "Mid sem is on 5 Dec in room 4."), ("Rent", "Rent is due on the 1st."), ("Mum", "Mum's birthday is 3 Jan.")]:
        manager.create_entry(session, f"# {title}\n\n{body}", category_name="Work")
    session.commit()
    first = _events(client, "when is mum's birthday")
    answer = "".join(e.get("delta", "") for e in first if e.get("type") == "answer")
    frame = next(e["frame"] for e in first if "frame" in e)
    return [{"question": "when is mum's birthday", "answer": answer, "frame": frame}]


def test_a_sign_off_after_an_answer_offers_no_chips(client, session):
    history = _seed(client, session)
    for said in ("bye", "whats up"):
        assert _asks(_events(client, said, history)) == [], said


def test_a_thanks_still_picks_up_the_last_answer(client, session):
    history = _seed(client, session)
    assert _asks(_events(client, "thanks", history))


def test_a_miss_offers_the_notebooks_own_subjects_not_the_generic_trio(client, session):
    history = _seed(client, session)
    asks = _asks(_events(client, "what is the wifi password for mars", history))
    assert asks and not GENERIC & set(asks)
