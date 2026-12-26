"""L-general-469: a count keeps the word that qualifies it, and a title match ranks first.

"How many private notes" and "how many notes in the bin" answered "You have 199 notes" (the total), and the
plain total is the one definition `manager.count_notes` holds, so it cannot drift from the status bar."""

from datetime import datetime

from tests import _seed_1031c as seed_c


def _fill(session):
    from tessellate.entry import manager

    made = []
    for i in range(14):
        entry = manager.create_entry(session, f"# Note {i}\n\nMarker text number {i}.\n")
        entry.created_at = seed_c.NOW
        made.append(entry)
    for entry in made[:3]:
        entry.is_private = True
    for entry in made[3:5]:
        entry.deleted_at = datetime(2026, 10, 30, 9, 0)
        entry.is_deleted = True
    made[5].archived_at = datetime(2026, 10, 30, 9, 0)
    session.commit()


def test_private_notes_are_counted_on_their_own(client, session, monkeypatch):
    _fill(session)
    said, _ = seed_c.asker(client, monkeypatch)("how many private notes do I have")
    assert said.startswith("You have 3 private notes.")


def test_binned_notes_are_counted_on_their_own(client, session, monkeypatch):
    _fill(session)
    for question in ("how many notes are in the bin", "how many deleted notes do I have"):
        said, _ = seed_c.asker(client, monkeypatch)(question)
        assert said.startswith("You have 2 notes in the bin."), (question, said)


def test_a_note_asked_about_by_its_title_leads_the_answer(client, session, monkeypatch):
    from tessellate.entry import manager

    for i in (77, 70, 7, 17):
        entry = manager.create_entry(session, f"# Note {i}\n\nMarker text number {i}.\n")
        entry.created_at = seed_c.NOW
    for i in range(30):
        entry = manager.create_entry(session, f"# Other {i}\n\nNote seven fan page {i}.\n")
        entry.created_at = seed_c.NOW
    session.commit()
    said, _ = seed_c.asker(client, monkeypatch)("tell me about Note 7")
    assert "number 7." in said, said
    assert said.index("number 7.") < min((said.find(f"number {n}.") for n in (77, 70, 17) if f"number {n}." in said), default=10**6)
