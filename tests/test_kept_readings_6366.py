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


def test_only_a_note_somebody_else_tagged_has_its_history_read(session, monkeypatch):
    """The auto-tags review reads who put each tag on; a note only its person ever wrote has nothing to say there."""
    from tessellate.core.database import AuditLog
    from tessellate.entry import tidy

    def wrote(entry_id: int, actor: str | None, tags: list[str]) -> None:
        session.add(AuditLog(entity_type="entry", entity_id=entry_id, action="edited", actor=actor, payload={"after": {"tags": tags}, "before": {"tags": []}}))

    wrote(1, "user", ["mine"])
    wrote(2, "system:filing", ["Vet"])
    wrote(3, "system:filing", ["bank"])
    wrote(3, "user", ["bank"])
    wrote(4, None, ["old"])
    wrote(5, tidy.ACTOR, ["tidied"])
    session.commit()
    read: list[object] = []
    states = tidy._tag_states
    monkeypatch.setattr(tidy, "_tag_states", lambda payload: read.append(1) or states(payload))
    assert tidy._auto_added(session) == {2: {"vet": "system:filing"}}
    assert len(read) == 3


def test_a_turn_reads_the_notes_once_and_again_after_a_save(session):
    from tessellate.core.database import Entry
    from tessellate.repo import visible_notes

    session.add(Entry(content="# Fence\n\nThe posts are in."))
    session.commit()
    first = visible_notes.texts(session)
    first.clear()  # a caller's own list
    assert [r.content for r in visible_notes.texts(session)] == ["# Fence\n\nThe posts are in."]
    session.add(Entry(content="# Shed\n\nPainted."))
    assert len(visible_notes.texts(session)) == 2, "a note not yet written out counts"
    session.commit()
    assert len(visible_notes.texts(session)) == 2
    for note in session.query(Entry).filter(Entry.content.like("# Fence%")):
        note.is_deleted = True
    session.commit()
    assert [r.content for r in visible_notes.texts(session)] == ["# Shed\n\nPainted."]


def test_a_name_added_counts_at_once(session):
    from tessellate.core.database import Entity
    from tessellate.entry import people_names

    person = Entity(name="Genevieve Hall", kind="person", aliases=["Gen"])
    session.add(person)
    session.commit()
    assert people_names.book(session).who("gen")
    person.aliases = ["Vee"]
    session.commit()
    assert people_names.book(session).who("gen") is None and people_names.book(session).who("vee")


def test_a_reminder_and_a_note_line_are_one_thing_on_one_day_only():
    from datetime import date
    from types import SimpleNamespace as Line

    from tessellate.ai.composer_due_lines import _same_thing

    reminder = Line(text="Submit the CAB432 report", day=date(2026, 12, 14), title="")
    assert _same_thing(reminder, Line(text="CAB432 due", day=date(2026, 12, 14), title="Uni"))
    assert not _same_thing(reminder, Line(text="CAB432 due", day=date(2026, 12, 15), title="Uni"))


def test_the_words_of_every_sentence_of_a_big_notebook_are_kept():
    from tessellate.ai import composer_ask

    composer_ask._words_of.cache_clear()
    said = [f"The fence post number {i} went in" for i in range(33_000)]
    for _ in range(2):
        for sentence in said:
            composer_ask._words(sentence)
    assert composer_ask._words_of.cache_info().misses == len(said)


def test_the_abbreviations_are_the_same_note_by_note_and_only_a_changed_note_is_read_again():
    from tessellate.ai import glossary

    texts = ["Cloud Computing (CC) is on Monday. HCI too.", "CC = Carbon Copy, and Human Computer Interaction.", "Nothing here.", "ACC2100 and acc 2100"]
    glossary.of_text.cache_clear()
    assert glossary.learn(texts) == {"CC": "Cloud Computing", "HCI": "Human Computer Interaction"}
    assert glossary.learn([texts[1], texts[0]])["CC"] == "Carbon Copy", "the first note to say it wins"
    before = glossary.of_text.cache_info().misses
    glossary.learn([*texts, "One more."])
    assert glossary.of_text.cache_info().misses == before + 1
