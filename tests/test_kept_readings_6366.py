"""Readings kept while what they were read from stands (L-general-6366): each is asked again after every kind of write."""

from __future__ import annotations

import random
import re

from tessellate.ai import timetravel
from tessellate.core.database import Contact, Entity, Entry
from tessellate.entry import people


def _write(client, content: str) -> int:
    answer = client.post("/entries", json={"content": content})
    assert answer.status_code == 201, answer.text
    return answer.json()["id"]


def _by_pattern(content: str, sentence: str, start: int) -> tuple[int, int] | None:
    match = re.compile(r"\s+".join(map(re.escape, sentence.split()))).search(content, start)
    return match.span() if match else None


def test_a_claim_is_found_where_the_pattern_found_it():
    pick = random.Random(6)
    for _ in range(2000):
        content = "".join(pick.choice(["a", "ab", "b", " ", "  ", "\n", "\u00a0", "a.", "(b"]) for _ in range(24))
        sentence = " ".join(pick.choice(["a", "ab", "b", "a.", "(b"]) for _ in range(pick.randint(1, 4)))
        start = pick.choice([0, 0, 5, 40])
        assert timetravel.claim_span(content, sentence, start) == _by_pattern(content, sentence, start), (content, sentence, start)


def test_a_contacts_page_reads_who_there_is_once(client, monkeypatch):
    contact = client.post("/contacts", json={"name": "Priya Shah"}).json()["id"]
    _write(client, "Lunch with Priya Shah and Omar Diaz on Friday")
    asked: list[int] = []
    read = people._known
    monkeypatch.setattr(people, "_known", lambda session: asked.append(1) or read(session))
    assert client.get(f"/contacts/{contact}").status_code == 200
    assert len(asked) == 1


def test_who_there_is_follows_what_the_session_itself_writes(session):
    assert not people.known(session).people
    session.add(Contact(name="Priya Shah"))
    assert [p.name for p in people.known(session).people] == ["Priya Shah"]
    session.commit()
    assert [p.name for p in people.known(session).people] == ["Priya Shah"]
    session.query(Contact).update({"name": "Priya Rao"})
    assert [p.name for p in people.known(session).people] == ["Priya Rao"]
    entity = Entity(name="Omar Diaz", kind="person")
    session.add_all([entity, Entry(content="Omar Diaz rang", category_id=None)])
    session.commit()
    assert "Omar Diaz" in [p.name for p in people.known(session).people]


def test_own_words_follow_the_notes(client):
    def words() -> list[str]:
        return client.get("/spelling/own-words").json()["words"]

    _write(client, "The zorblatt arrived")
    assert "zorblatt" not in words()
    second = _write(client, "Sent the zorblatt back")
    assert "zorblatt" in words() and "zorblatt" in words()
    client.delete(f"/entries/{second}")
    _write(client, "Quiet day")
    client.put(f"/entries/{second - 1}", json={"content": "The parcel arrived"})
    assert "zorblatt" not in words()
