"""L-general-468: a no-model answer over a cut pool says the true count, never the pool's size.

The route reads a window at 40 notes, an open checklist list at 40 and a category at 24; "You wrote 40
notes today" over 210, "40 unticked" over 140 and "24 notes in Uncategorised" over 168 stated the cap as
the number. Each answer now carries the COUNT and, where it lists fewer, says how many are shown."""

from tests import _seed_1031c as seed_c

NOTES = 210


def _fill(session):
    from tessellate.entry import manager

    for i in range(NOTES):
        body = f"# Note {i}\n\nWords about thing {i} and stuff.\n" + (f"- [ ] chore {i}\n" if i % 3 else "")
        entry = manager.create_entry(session, body, category_name="Personal" if i % 4 == 1 else None)
        entry.created_at = seed_c.NOW
    session.commit()


def test_a_window_says_how_many_notes_it_holds(client, session, monkeypatch):
    _fill(session)
    said, _ = seed_c.asker(client, monkeypatch)("what did I write today")
    assert f"You wrote {NOTES} notes today" in said
    assert "You wrote 40 notes" not in said
    assert f"And {NOTES - 8} more." in said


def test_what_is_left_counts_every_unticked_item_and_says_how_many_are_listed(client, session, monkeypatch):
    _fill(session)
    open_items = sum(1 for i in range(NOTES) if i % 3)
    said, _ = seed_c.asker(client, monkeypatch)("what do I still have to do")
    assert said.startswith(f"{open_items} unticked checklist items are still open.")
    assert f"40 of {open_items} shown." in said
    assert said.count("\n- chore") == 40


def test_a_category_says_how_many_notes_it_holds_and_how_many_are_read(client, session, monkeypatch):
    _fill(session)
    personal = sum(1 for i in range(NOTES) if i % 4 == 1)
    said, _ = seed_c.asker(client, monkeypatch)("what is in uncategorised")
    assert f"You have {NOTES - personal} notes in Uncategorised." in said
    assert f"24 of {NOTES - personal} shown." in said
    assert " 24 notes in " not in said
