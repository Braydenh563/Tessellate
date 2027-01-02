"""The constellation's stars are notes (owner, 2026-12-22: a look upgrade, "useful as well").

`GET /insights/sky` names the note behind each star: the newest in each of the biggest categories, never a
private one, by the title every other list gives it.
"""

from collections import Counter
from datetime import UTC, datetime, timedelta

from sqlalchemy import select

from tessellate.api import routes_insights_sky
from tessellate.core.database import Category, Entry, EntryLink
from tessellate.repo import categories as categories_repo
from tessellate.repo import insights as insights_repo
from tests._app_js import frontend_text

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
    assert set(star) == {"id", "title", "category", "length", "created_at", "links"}


def test_a_star_carries_its_links_to_the_other_stars_and_no_others(session):
    """The owner, 2026-12-22, "can the notebook constellation be improved any further??": its lines were decoration.
    A link to a private or binned note is not said, or the line would give the note away."""
    _write(session, "Home", 3)
    _write(session, "Work", 1)
    _write(session, "Secret", 1, is_private=True)
    a, b, c, work, secret = session.scalars(select(Entry).order_by(Entry.id))
    for source, target in ((a, b), (b, a), (a, work), (a, secret), (c, c)):
        session.add(EntryLink(source_entry_id=source.id, target_entry_id=target.id))
    session.flush()
    links = {star["id"]: star["links"] for star in routes_insights_sky.sky(session)}
    assert links == {a.id: [b.id, work.id], b.id: [a.id], c.id: [], work.id: [a.id]}


def test_what_two_categories_share_is_every_link_between_them_that_may_be_said(session):
    """L-ui-modernisation-6400: place meant nothing. Each two once, whichever way a link was written, and no private,
    binned, draft or in-category link."""
    _write(session, "Work", 2)
    _write(session, "Home", 2)
    _write(session, "Garden", 1)
    _write(session, "Secret", 1, is_private=True)
    _write(session, "Binned", 1, is_deleted=True)
    w0, w1, h0, h1, garden, secret, binned = session.scalars(select(Entry).order_by(Entry.id))
    for source, target in ((w0, h0), (h1, w1), (w0, w1), (garden, h0), (w0, secret), (binned, h0)):
        session.add(EntryLink(source_entry_id=source.id, target_entry_id=target.id))
    session.flush()
    assert routes_insights_sky.sky_between(session) == [("Garden", "Home", 1), ("Home", "Work", 2)]


def test_the_larger_view_asks_for_more_of_each_and_never_for_the_whole_notebook(client):
    for i in range(30):
        client.post("/entries", json={"content": f"# Note {i}", "category": "Home"})
    stars = client.get("/insights/sky").json()
    more = client.get("/insights/sky?each=96").json()
    assert max(Counter(s["category"] for s in stars).values()) == 24 and len(more) == 30
    assert client.get("/insights/sky?each=5000").status_code == 422


def test_the_larger_view_asks_for_more_categories_than_the_card_draws(client):
    """L-ui-modernisation-2700: a notebook with eleven categories listed eight in the view, and only named the rest."""
    for i in range(11):
        client.post("/entries", json={"content": f"# Note {i}", "category": f"Shelf {i:02d}"})
    assert len({star["category"] for star in client.get("/insights/sky").json()}) == 8
    assert len({star["category"] for star in client.get("/insights/sky?categories=11").json()}) == 11
    assert client.get("/insights/sky?categories=25").status_code == 422
    view = frontend_text("dash-art-view.js")
    assert "categories=${groups.length}" in view and "...kit.rest" in view


def test_when_each_categorys_notes_were_written_is_counted_by_the_quarter_hour(session):
    """The larger view's past days counted the drawn stars alone: 1,005 of 2,000 notes (L-ui-modernisation-6600)."""
    _write(session, "Garden", 3)
    _write(session, "Garden bin", 2, is_deleted=True)
    garden = session.scalars(select(Category).where(Category.name == "Garden")).one()
    session.add(Entry(content="same quarter", category_id=garden.id, created_at=START + timedelta(minutes=14)))
    session.flush()
    first = int(START.replace(tzinfo=UTC).timestamp()) // insights_repo.SKY_MADE_SECONDS
    assert routes_insights_sky.sky_made(session) == {"Garden": [[first, 2], [first + 4, 1], [first + 8, 1]]}
