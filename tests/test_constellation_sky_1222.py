"""The constellation's stars are notes (owner, 2026-12-22: a look upgrade, "useful as well").

`GET /insights/sky` names the note behind each star: the newest in each of the biggest categories, never a
private one, by the title every other list gives it.
"""

from datetime import datetime, timedelta

from tessellate.api import routes_insights_sky
from tessellate.core.database import Category, Entry
from tessellate.repo import categories as categories_repo
from tessellate.repo import insights as insights_repo

START = datetime(2026, 12, 1, 9, 0)


def _write(session, category: str, count: int, **more) -> None:
    row = Category(name=category)
    session.add(row)
    session.flush()
    for i in range(count):
        session.add(Entry(content=f"# {category} {i}\nwords " + "x" * i, category_id=row.id, created_at=START + timedelta(hours=i), **more))
    session.flush()


def test_the_newest_notes_of_the_biggest_categories(session):
    _write(session, "Garden", 5)
    _write(session, "Work", 3)
    _write(session, "Odd", 1)
    rows = insights_repo.sky(session, categories=2, each=2)
    assert sorted((r.category, r.opening.splitlines()[0]) for r in rows) == [
        ("Garden", "# Garden 3"),
        ("Garden", "# Garden 4"),
        ("Work", "# Work 1"),
        ("Work", "# Work 2"),
    ]
    assert all(r.length > len(r.opening.splitlines()[0]) for r in rows)


def test_equal_categories_are_the_ones_the_counts_list_first(session):
    """The counts broke a tie by name and the stars by id, so the last cluster of a tie had no notes behind it."""
    for name in ("Pottery", "Maths", "Birds", "Attic"):
        _write(session, name, 2)
    listed = [name for name, _ in categories_repo.note_counts(session)][:2]
    assert listed == ["Attic", "Birds"]
    assert {r.category for r in insights_repo.sky(session, categories=2, each=5)} == set(listed)


def test_a_private_binned_or_draft_note_is_no_star(session):
    _write(session, "Home", 2)
    _write(session, "Secret", 4, is_private=True)
    _write(session, "Bin", 4, is_deleted=True)
    _write(session, "Drafts", 4, is_draft=True)
    assert {r.category for r in insights_repo.sky(session, categories=8, each=24)} == {"Home"}


def test_the_route_names_each_star_and_reads_no_whole_note(session):
    _write(session, "Home", 1)
    [star] = routes_insights_sky.sky(session)
    assert star["title"] == "Home 0" and star["category"] == "Home"
    assert set(star) == {"id", "title", "category", "length", "created_at"}
