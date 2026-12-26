"""L-chat-2236: short answers carry the whole list; fall-through copy misleads (audit-1221 C-16, C-17)."""

from __future__ import annotations

import json

from tessellate.entry import manager


def _ask(client, question: str) -> str:
    text = []
    with client.stream("POST", "/chat/stream", json={"question": question, "history": [], "notes_only": True, "answer_from": "notes"}) as response:
        assert response.status_code == 200
        for line in response.iter_lines():
            if line.strip():
                event = json.loads(line)
                if event["type"] == "answer":
                    text.append(event["delta"])
    return "".join(text)


def _subs(session):
    manager.create_entry(session, "# Subscriptions\n\n- Netflix: 12 a month\n- Spotify: 10 a month\n- iCloud: 3 a month")
    session.commit()


def test_how_much_is_netflix_answers_netflix_only(client, session):
    _subs(session)
    said = _ask(client, "how much is Netflix")
    print(said)
    assert "12" in said and "Spotify" not in said and "iCloud" not in said, said


def test_the_also_panel_does_not_repeat_the_list(client, session):
    manager.create_entry(session, "# Bills\n\nNetflix 12.99\nSpotify 10.99\nGym 30\nPhone 25")
    session.commit()
    said = _ask(client, "how much is Netflix")
    assert "12.99" in said and "Spotify" not in said and "Also" not in said, said


def test_a_refusal_does_not_offer_five_newest_notes_or_a_hint_every_time(client, session):
    _subs(session)
    said = _ask(client, "what is the capital of Wakanda")
    print(said)
    assert "five newest" not in said.lower(), said
