"""An act card of separate suggestions can be confirmed in part (audit 2026-12-22, b1: "let each pair be unticked").

The page sends the places ticked (`only`), never steps: what runs is still what the server parked (`ai/consent_store.py`).
"""

from tessellate.ai import consent
from tessellate.entry import manager
from tests._app_js import frontend_text


def _card(session) -> dict:  # noqa: ANN001
    from tessellate.ai import starter_acts

    for text in (
        "Harbor booking flow: seat picker drops the second passenger",
        "Harbor booking flow: seat picker redesign, passenger names first",
        "Sourdough starter: feed the levain with rye flour",
        "Sourdough levain needs rye flour and a warm shelf",
    ):
        manager.create_entry(session, text)
    session.commit()
    card = consent.attach(starter_acts._link_related(session)[1])
    assert len(card["steps"]) == len(card["items"]) == 2 and card["pick"] is True
    return card


def _press(client, card: dict, **more):  # noqa: ANN001, ANN202
    return client.post("/chat/command/run", json={"steps": card["steps"], "consent_id": card["consent_id"], **more})


def test_confirm_runs_only_the_places_ticked(client, session):
    done = _press(client, card := _card(session), only=[1]).json()
    assert done["ok"] and len(done["undo"]) == 1
    assert done["undo"][0]["arguments"]["note_id"] == card["steps"][1]["arguments"]["note_id"]


def test_the_card_is_spent_by_a_press_in_part(client, session):
    card = _card(session)
    assert _press(client, card, only=[0]).json()["ok"]
    assert _press(client, card, only=[1]).status_code == 409


def test_a_place_the_card_does_not_have_runs_nothing(client, session):
    card = _card(session)
    for only in ([], [7], [-1]):
        assert _press(client, card, only=only).status_code == 400
    assert _press(client, card).json()["ok"], "a refused press leaves the card open"


def test_a_typed_yes_runs_what_is_ticked(session, app_state):
    from tessellate.api import chat_agent

    card = _card(session)
    turn = {"question": "q", "answer": "a", "pending_act": card["label"], "pending_id": card["consent_id"], "pending_only": [0]}
    found = consent.read("yes", [turn])
    act = next(e for e in chat_agent.consent_events(session, found) if e["type"] == "act")
    assert len(act["steps"]) == 1 and len(act["undo"]) == 1


def test_a_typed_yes_with_nothing_ticked_changes_nothing(session, app_state):
    from tessellate.api import chat_agent

    card = _card(session)
    turn = {"question": "q", "answer": "a", "pending_act": card["label"], "pending_id": card["consent_id"], "pending_only": []}
    events = chat_agent.consent_events(session, consent.read("yes", [turn]))
    assert [e["type"] for e in events] == ["answer"] and "ticked" in events[0]["delta"]


def test_the_page_draws_a_tick_for_each_and_sends_the_places():
    """Source text: the card needs a browser to draw; `scratchpad` measured it at 1440, 1024 and 390."""
    source = frontend_text("ask-compose.js")
    assert "function actPickList(" in frontend_text("ask-digest.js") and "AnswerKit.actPickList(event.items" in source
    assert "event.pick" in source and "only:" in source
    assert "pending_only" in frontend_text("answer-kit.js")
