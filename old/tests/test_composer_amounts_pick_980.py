"""L-chat-980: a yes or no between two labelled figures, and the cheapest of a note's lines."""

from tests import _ask_set
from tests._clock import pin_clock


def _ask(client, question):
    with client.stream("POST", "/chat/stream", json={"question": question, "history": []}) as response:
        import json
        return "".join(e.get("delta", "") for e in (json.loads(x) for x in response.iter_lines() if x.strip()) if e.get("type") == "answer")


def test_amounts_pick_answers(client, session, monkeypatch):
    from tessellate.entry import manager
    pin_clock(monkeypatch, _ask_set.NOW)
    manager.create_entry(session, "# Subscriptions\n\nNetflix is 17 a month. Spotify is 12 a month. iCloud is 4.50 a month.")
    manager.create_entry(session, "# Rent\n\nRent is 320 a week, paid to Ray White on Fridays. The lease ends on 30 June. Bond was 1,280.")
    manager.create_entry(session, "# Passport\n\nMy passport expires on 14 July 2027. The passport number is PA4471902.")
    session.commit()
    assert _ask(client, "is netflix more than spotify").startswith("Yes")
    assert _ask(client, "is spotify more than netflix").startswith("No")
    assert "iCloud" in _ask(client, "what is my cheapest subscription").split("\n")[0]
    assert "30 June" in _ask(client, "when does my lease end").split("\n")[0]
    assert "PA4471902" in _ask(client, "what is my passport number").split("\n")[0]
