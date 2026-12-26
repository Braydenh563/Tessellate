"""The dashboard's figures are the Statistics page's (owner, 2026-12-26: "is this in it?" of the Writing pace card).

Every widget the app has is named in one of `stats_widgets`' two tables, every figure a widget reads is on the page for
the same days with the same count, and the counts are checked against the made-up notebook's own rows."""

from __future__ import annotations

import re
from datetime import date, timedelta

import pytest

from tessellate.ai import stats_book, stats_page, stats_widgets
from tessellate.ai.stats_phrase import Desk
from tessellate.ai.stats_sheet import Sheet
from tests import _stats_notebook as nb
from tests._app_js import JS_DIR

FORTNIGHT = (nb.TODAY - timedelta(days=13)).isoformat(), nb.TODAY.isoformat()


@pytest.fixture()
def book(session):
    nb.add(session)
    return session


def _dashboard() -> str:
    return "\n".join(path.read_text(encoding="utf-8") for path in sorted(JS_DIR.glob("dash*.js")))


def _of(text: str, name: str) -> list[str]:
    """The keys of one of the app's widget lists, and any added to it by name."""
    start = text.index(f"const {name} = {{")
    body = text[start : re.compile(r"\n *\};").search(text, start).start()]
    return re.findall(r'^ {2,4}"?([a-z][a-z-]*)"?: \{', body, re.M)


def _app_widgets() -> list[str]:
    text = _dashboard()
    return [*_of(text, "DASH_WIDGETS"), *_of(text, "POPUP_WIDGETS")]


def _page_marks(session, name: str) -> dict:
    page = stats_page.page(session, nb.NOW, stats_widgets.span(name, nb.NOW))
    held = {one["key"]: one for one in page["headline"]}
    for part in page["sections"]:
        held |= {one["key"]: one for kind in ("figures", "charts", "lists") for one in part[kind]}
    return held


def test_every_widget_of_the_app_is_in_exactly_one_table():
    """A new widget is not on the dashboard until it is said here which of the page's figures it shows, or why none."""
    app = _app_widgets()
    assert len(app) > 30 and len(set(app)) == len(app)
    assert not set(stats_widgets.WIDGETS) & set(stats_widgets.ROWS)
    assert set(stats_widgets.WIDGETS) | set(stats_widgets.ROWS) == set(app)
    assert all(why for why, _ in stats_widgets.ROWS.values())


def _renderer(widget: str) -> str:
    """The code that draws a widget: its `render`'s function, from its name to the next top-level line."""
    text = _dashboard()
    named = re.search(rf'^  "?{widget}"?: \{{[^\n]*?render: (?:\([^)]*\) => )?(\w+)', text, re.M)
    starts = [m.start() for m in re.finditer(rf'^DASH_WIDGETS(?:\.{widget}|\["{widget}"\])\.render = ', text, re.M)]
    if named:
        starts += [m.start() for m in re.finditer(rf"^ *(?:async )?function {named[1]}\(", text, re.M)]
    ends = [text.index(re.compile(r"\n *\}(?=[;\n])").search(text, start)[0], start) for start in starts]
    return "".join(text[start:end] for start, end in zip(starts, ends, strict=True))


@pytest.mark.parametrize("widget", sorted(stats_widgets.WIDGETS))
def test_a_widget_with_a_figure_reads_it_from_the_one_route(widget):
    """Beside the table: what it draws comes from `dashFigures`, never from a count of its own."""
    assert re.search(r"\bdashFigures\(", _renderer(widget)), widget


@pytest.mark.parametrize("widget", sorted(stats_widgets.WIDGETS))
def test_a_widgets_figures_are_the_pages(book, widget):
    sent = stats_widgets.widgets(book, nb.NOW)
    for span, key in stats_widgets.WIDGETS[widget]:
        mine, theirs = sent[span].get(key), _page_marks(book, span).get(key)
        if theirs is None:  # nothing to say on the page: a widget may still draw a lone mark
            assert not (mine or {}).get("value"), (span, key)
            continue
        assert mine, (span, key)
        for part in ("value", "opens", "counts", "from", "label", "side"):
            assert mine.get(part) == theirs.get(part), (span, key, part)
        if "rows" in theirs:
            assert mine["rows"][: len(theirs["rows"])] == theirs["rows"], (span, key)


def test_every_key_a_widget_reads_is_filled_in_a_full_notebook(book):
    """Else the parity above is of nothing with nothing."""
    _cards_and_checks(book)
    sent = stats_widgets.widgets(book, nb.NOW)
    asked = {one for keys in stats_widgets.WIDGETS.values() for one in keys}
    assert not [one for one in sorted(asked) if one[1] not in sent[one[0]]]


def _cards_and_checks(session) -> None:
    from tessellate.core.database import Entry, ReviewCard

    first, second, secret = (session.query(Entry).filter(Entry.content.contains(said)).first() for said in ("# Page 1\n", "# Page 2\n", "Zanzibar"))
    now = nb.NOW
    session.add_all([
        ReviewCard(entry_id=first.id, key="a", due=now - timedelta(hours=1), created_at=now),
        ReviewCard(entry_id=second.id, key="b", due=now + timedelta(days=3), created_at=now),
        ReviewCard(entry_id=secret.id, key="c", due=now - timedelta(hours=1), created_at=now),
    ])
    for entry in (first, secret):
        entry.category_id = None
    session.commit()


def test_the_figures_are_the_notebooks_rows(book):
    """By plain counting over the rows that were written, in Sydney's days, with nothing hidden in any of them."""
    _cards_and_checks(book)
    sent = stats_widgets.widgets(book, nb.NOW)
    whole, two = sent["all"], sent["fortnight"]
    mine = nb.notes(*FORTNIGHT)
    assert whole["notes"]["value"] == len(nb.NOTES)
    assert two["words"]["value"] == nb.words(mine)
    assert two["words_day"]["value"] == round(nb.words(mine) / 14)
    days = [nb.notes((nb.TODAY - timedelta(days=13 - i)).isoformat()) for i in range(14)]
    assert [row["value"] for row in two["words-day"]["rows"]] == [nb.words(rows) for rows in days]
    assert [row["value"] for row in two["notes-day"]["rows"]] == [len(rows) for rows in days]
    assert two["best_day"]["value"] == max(nb.words(rows) for rows in days)
    assert (whole["cards_due"]["value"], whole["cards"]["value"], whole["to_check"]["value"]) == (1, 2, 1)
    tags = {tag: len(nb.notes(tag=tag)) for n in nb.NOTES for tag in n.tags}
    assert {row["label"]: row["value"] for row in whole["tags"]["rows"]} == tags
    joined = {i for a, b, _ in nb.LINKS for i in (a, b)}
    assert whole["loose"]["value"] == sum(1 for i, n in enumerate(nb.NOTES) if i not in joined and not n.tags)
    year = sent["year"]["notes-days"]
    since = date.fromisoformat(year["from"])
    assert sum(year["counts"]) == len(nb.notes(since.isoformat(), nb.TODAY.isoformat())) and since + timedelta(days=370) == nb.TODAY


def test_nothing_hidden_is_sent(book):
    _cards_and_checks(book)
    said = repr(stats_widgets.widgets(book, nb.NOW))
    assert not [word for word in nb.SECRETS if word in said]


@pytest.mark.parametrize(("ago", "now", "longest"), [((0, 1, 2), 3, 3), ((1, 2), 2, 2), ((2, 3, 4), None, 3), ((0,), 1, 1), ((), None, None)])
def test_the_run_going_now_is_not_broken_by_a_day_that_is_not_over(session, ago, now, longest):
    from tessellate.core.database import Entry

    session.add_all(Entry(content=f"note {n}", tags="[]", created_at=nb._utc(nb.NOW - timedelta(days=n))) for n in ago)
    session.commit()
    sent = stats_widgets.widgets(session, nb.NOW)["all"]
    assert (sent.get("run_now", {}).get("value"), sent.get("run", {}).get("value")) == (now, longest)


def test_an_empty_notebook_has_no_figures(session):
    assert stats_widgets.widgets(session, nb.NOW) == {"fortnight": {}, "year": {}, "all": {}}
    page = stats_page.page(session, nb.NOW, stats_widgets.span("all", nb.NOW))
    assert not page["say"] and not page["sections"]


def test_one_note_is_said_in_words_and_drawn_by_its_widgets(session):
    from tessellate.core.database import Entry

    session.add(Entry(content="four words are here", tags='["one"]', created_at=nb._utc(nb.NOW)))
    session.commit()
    sent = stats_widgets.widgets(session, nb.NOW)
    assert [row["value"] for row in sent["fortnight"]["words-day"]["rows"]] == [0] * 13 + [4]
    assert [row["label"] for row in sent["all"]["tags"]["rows"]] == ["one"]
    page = stats_page.page(session, nb.NOW, stats_widgets.span("all", nb.NOW))
    assert _text(page["say"]).startswith("You have written 1 note and 4 words")
    assert not [part["charts"] for part in page["sections"] if part["charts"]]


def _text(parts: list) -> str:
    return "".join(part if isinstance(part, str) else part["text"] for part in parts)


@pytest.mark.parametrize("name", ["fortnight", "year", "all"])
def test_a_counted_word_in_a_sentence_opens_what_it_counted(book, name):
    page = stats_page.page(book, nb.NOW, stats_widgets.span(name, nb.NOW))
    said = [part for one in (page["say"], *(one["say"] for one in page["sections"])) for part in one if isinstance(part, dict)]
    assert len(said) > 5
    for part in said:
        opened = stats_page.listed(book, nb.NOW, part["opens"]["thing"], *_opened(part["opens"]))
        assert opened["value"] == part["value"], part


def _opened(opens: dict) -> tuple:
    from tessellate.ai import stats_period

    first, last = (date.fromisoformat(opens[key]) if opens.get(key) else None for key in ("from", "to"))
    numbers = {key: tuple(int(n) for n in str(opens.get(key, "")).split(",") if n) for key in ("weekdays", "hours")}
    words = {key: opens.get(key, "") for key in ("category", "tag", "name", "word", "filed")}
    return stats_period.opened(first, last, nb.TODAY), stats_book.Narrow(**words, **numbers)


def test_the_notes_opened_most_are_the_widgets(client, session, monkeypatch):
    """Both by the person's own day: 11:00 in Sydney is still yesterday in UTC."""
    from tests._clock import pin_clock

    pin_clock(monkeypatch, nb.NOW.replace(hour=8))
    made = [client.post("/entries", json={"content": f"Note about number {n}"}).json()["id"] for n in range(3)]
    for ident, times in zip(made, (1, 3, 2), strict=True):
        for _ in range(times):
            client.get(f"/entries/{ident}?open=1")
    desk = Desk(stats_book.book(session, nb.NOW), session, nb.NOW, 0)
    sheet = Sheet(desk, stats_widgets.span("fortnight", nb.NOW))
    lists = {one["key"]: one for part in stats_page.sections(sheet) for one in part["lists"]}
    for key, route in (("opened", "/most-opened"), ("used", "/entries/most-accessed")):
        assert [row["id"] for row in lists[key]["rows"]] == [row["id"] for row in client.get(route).json()], key
        assert [row["side"] for row in lists[key]["rows"]] == ["3 times", "2 times", "1 time"], key
    assert lists["opened"]["rows"][0]["id"] == made[1]
    from tessellate.core.database import EntryOpen
    assert {row.day for row in session.query(EntryOpen)} == {nb.TODAY.isoformat()}


def test_the_route_sends_them_and_reads_the_pinned_day(client, session, monkeypatch):
    from tests._clock import pin_clock

    pin_clock(monkeypatch, nb.NOW)
    nb.add(session)
    body = client.get("/statistics/widgets").json()
    assert set(body) == {"as_of", "fortnight", "year", "all"}
    assert body["fortnight"]["words"]["value"] == nb.words(nb.notes(*FORTNIGHT))
