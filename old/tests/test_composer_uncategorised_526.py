"""L-general-526: "uncategorised notes" lists the notes with no category, and the unticked count
reads every note, not the newest NOTE_LIMIT (400) the chat pool holds. Archived notes stay in no
count (test_composer_classes_1026d). No model runs; the clock is `_seed_1031c.NOW`."""

import pytest

from tests import _seed_1031c as seed_c

WORDS = {8: "eight", 9: "nine", 10: "ten"}
OLD = 30  # notes older than the newest 400, all with an unticked box
NEW = 410


def _fill(session, n=NEW):
    from tessellate.entry import manager

    for i in range(n):
        entry = manager.create_entry(session, f"# Note {i}\n\nWords about thing {i}.\n", category_name="Personal" if i % 5 == 1 else None)
        entry.created_at = seed_c.NOW
    session.commit()


@pytest.mark.parametrize("q", ["uncategorised notes", "notes without a category", "notes with no category", "unfiled notes", "uncategorized notes"])
def test_uncategorised_phrasings_list_the_notes_with_no_category(client, session, monkeypatch, q):
    _fill(session, 10)
    free = sum(1 for i in range(10) if i % 5 != 1)
    said, _ = seed_c.asker(client, monkeypatch)(q)
    assert "notes about uncategorised" not in said.lower()
    assert f"You have {WORDS.get(free, free)} notes in Uncategorised." in said, said
    assert "Personal" not in said


def test_archived_uncategorised_notes_stay_out(client, session, monkeypatch):
    from tessellate.entry import manager
    from tests.test_composer_classes_1026d import D

    _fill(session, 10)
    old = manager.create_entry(session, "# Gone\n\nArchived thing.\n")
    old.created_at = seed_c.NOW
    old.archived_at = D(2026, 10, 2, 9)
    session.commit()
    free = sum(1 for i in range(10) if i % 5 != 1)
    said, _ = seed_c.asker(client, monkeypatch)("uncategorised notes")
    assert f"You have {WORDS.get(free, free)} notes in Uncategorised." in said, said
    assert "Gone" not in said


def test_unticked_count_reads_notes_past_the_newest_400(client, session, monkeypatch):
    from tessellate.entry import manager

    for i in range(NEW):
        box = "- [ ] chore\n" if i < OLD else ""
        entry = manager.create_entry(session, f"# Note {i}\n\nWords {i}.\n{box}")
        # The first OLD notes are the oldest: past the newest-400 window.
        entry.created_at = seed_c.NOW.replace(year=seed_c.NOW.year - 1) if i < OLD else seed_c.NOW
    session.commit()
    said, _ = seed_c.asker(client, monkeypatch)("what do I still have to do")
    assert said.startswith(f"{OLD} unticked checklist items are still open."), said
