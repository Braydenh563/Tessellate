"""The Tidy badge and the duplicates scan do less work and give the same answers (L-general-6366)."""

from __future__ import annotations

import random

from sqlalchemy import event

from tessellate.core import deps
from tessellate.core.database import Entry
from tessellate.entry import duplicates, manager, tidy

WORDS = "garden dentist budget recipe travel project meeting plan 8 0.7 0.8 130/80 ox Straße café a an of the".split()
MARKS = ["1. ", "2) ", "- ", "# ", ""]


def _text(rng: random.Random) -> str:
    lines = [rng.choice(MARKS) + " ".join(rng.choice(WORDS) for _ in range(rng.randint(0, 6))) for _ in range(rng.randint(1, 4))]
    return rng.choice(["\n", " \t ", "\n\n", "\x1c\n", ", "]).join(lines)


def _prepare_as_it_was(text: str):
    norm = duplicates._NON_WORD.sub(" ", duplicates._plain(text).lower())
    norm = " ".join(norm.split())
    words = {w for w in norm.split() if len(w) > 1 and not w.isdigit()}
    return norm, frozenset(words | duplicates._figures(text))


def test_a_note_is_prepared_as_before():
    rng = random.Random(1)
    for _ in range(400):
        text = _text(rng)
        assert duplicates._prepare(text) == _prepare_as_it_was(text), repr(text)


def test_the_ranked_order_finds_every_pair_all_pairs_would():
    rng = random.Random(2)
    for threshold in (0.4, 0.72, 1.0):
        prepared = [duplicates._prepare(_text(rng)) for _ in range(150)]
        first: dict = {}
        for i in sorted(range(len(prepared)), key=lambda n: (len(prepared[n][1]), n)):
            first.setdefault(prepared[i][0], i)
        wanted = {
            (i, j)
            for i in range(len(prepared))
            for j in range(i + 1, len(prepared))
            if duplicates._score(prepared[i], prepared[j]) >= threshold
            and (first[prepared[i][0]] == i or first[prepared[i][0]] == j if prepared[i][0] == prepared[j][0]
                 else True)
        }
        got = {(i, j) for i, j, _score in duplicates._similar_pairs(prepared, threshold)}
        assert got == wanted


def _notebook(session, notes: int) -> None:
    rng = random.Random(3)
    for i in range(notes):
        tags = rng.sample(["gym", "Gym", "exam", "one-off%d" % i], rng.choice([0, 1, 2]))
        manager.create_entry(session, _text(rng) + (" short" if i % 3 else ""), tags=tags)
    session.commit()


def test_the_badge_counts_are_the_ones_each_review_reads_alone(app_state):
    with deps.get_db().session() as session:
        _notebook(session, 40)
        config = deps.get_config()
        tidy._duplicates_seen.clear()
        alone = {key: len(tidy.rows(session, key)) for key in tidy.REVIEWS if key not in tidy._COUNTERS}
        alone["uncategorised"] = tidy._count_uncategorised(session)
        alone["duplicates"] = len(tidy._rows_duplicates(session, ""))
        together = {row["key"]: row["count"] for row in tidy.summary(session, config)["reviews"]}
        assert together == alone
        assert any(together.values())
        assert tidy._READING not in session.info


def test_the_badge_reads_the_notes_once(app_state):
    with deps.get_db().session() as session:
        _notebook(session, 30)
        config = deps.get_config()
        seen: list[str] = []
        engine = session.get_bind()
        record = lambda *args: seen.append(args[2])  # noqa: E731
        event.listen(engine, "before_cursor_execute", record)
        try:
            tidy._duplicates_seen.clear()
            tidy.summary(session, config)
        finally:
            event.remove(engine, "before_cursor_execute", record)
        whole = [sql for sql in seen if sql.lstrip().startswith("SELECT entries.id, entries.content, entries.category_id")
                 and "entries.is_board" in sql.split("WHERE", 1)[-1]]
        assert len(whole) == 1, len(whole)


def test_the_scan_reads_four_columns_and_leaves_private_notes_out(app_state):
    with deps.get_db().session() as session:
        for text in ["milk and eggs for breakfast", "eggs and milk for breakfast", "milk and eggs for breakfast"]:
            manager.create_entry(session, text, tags=["food"])
        session.get(Entry, 3).is_private = True
        session.commit()
        [group] = duplicates.find_duplicates(session)
        assert [e["id"] for e in group["entries"]] == [1, 2] and group["count"] == 2
        first = session.get(Entry, 1)
        assert group["entries"][0] == {"id": 1, "content": first.content, "created_at": first.created_at.isoformat(), "tags": first.tags}


def test_the_column_reading_stays_inside_the_space_and_out_of_a_shut_one(app_state):
    """The space filter is added to every ORM select; a select of columns must be narrowed as a select of notes is."""
    with deps.get_db().session() as session:
        for space in ("default", "default", "work", "work", "shut", "shut"):
            note = manager.create_entry(session, "milk and eggs for breakfast " + space, tags=[])
            note.workspace_id = space
        session.commit()
        for info, ids in [
            ({"workspace_id": "work"}, {3, 4}),
            ({"workspace_id": "all", "sealed_workspaces": ["shut"], "hidden_workspaces": ["work"]}, {1, 2}),
        ]:
            session.info.clear()
            session.info.update(info)
            found = {e["id"] for group in duplicates.find_duplicates(session) for e in group["entries"]}
            assert found == ids
