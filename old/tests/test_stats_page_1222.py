"""The Statistics page over one stretch of days (owner, 2026-12-22): every figure and every bar opens exactly the things
it counts, a quiet section is one line, and nothing private is counted, listed or named."""

from __future__ import annotations

from datetime import date

import pytest

from tessellate.ai import stats_ask, stats_book, stats_page, stats_period
from tessellate.core.database import Entry
from tests import _stats_notebook as nb
from tests._clock import pin_clock

PERIODS = {
    "this week": ("week", None, None), "this month": ("month", None, None), "this year": ("year", None, None), "all of it": ("all", None, None),
    "june": ("range", date(2026, 6, 1), date(2026, 6, 30)), "a stretch": ("range", date(2026, 3, 5), date(2026, 9, 10)), "a quiet day": ("range", date(2026, 7, 4), date(2026, 7, 4)),
}


@pytest.fixture()
def notebook(session, monkeypatch):
    pin_clock(monkeypatch, nb.NOW)
    nb.add(session)
    return session


def _page(session, name: str) -> dict:
    key, first, last = PERIODS[name]
    return stats_page.page(session, nb.NOW, stats_period.named(key, nb.TODAY, 0, first, last), 0)


def _addresses(node, out):  # noqa: ANN001, ANN202
    """Every (number shown, what it opens) anywhere in the page."""
    if isinstance(node, dict):
        if "opens" in node and "value" in node:
            out.append((node["value"], node["opens"], node.get("title") or node.get("label")))
        if node.get("by") == "day":  # a day's bar is its chart's address on the day it is named for (statistics.js)
            out += [(row["value"], {**node["opens"], "from": row["label"], "to": row["label"]}, row["label"]) for row in node["rows"]]
        for one in node.values():
            _addresses(one, out)
    elif isinstance(node, list):
        for one in node:
            _addresses(one, out)
    return out


def _items(client, opens: dict) -> dict:
    got = client.get("/statistics/items", params=opens)
    assert got.status_code == 200, got.text
    done = got.json()
    if stats_book.THINGS[opens["thing"]].measure == "count":
        assert done["total"] == done["value"]
    return done


@pytest.mark.parametrize("name", PERIODS)
def test_every_number_opens_exactly_the_things_it_counts(client, notebook, name):
    shown = _addresses(_page(notebook, name), [])
    assert shown or name == "a quiet day"
    wrong = [(label, value, got["value"]) for value, opens, label in shown if (got := _items(client, opens))["value"] != value]
    assert not wrong


@pytest.mark.parametrize("asked", ["how many notes by month", "compare notes this year vs last year", "which tag has the most notes", "reminders due next week", "longest streak", "how many notes at night"])
def test_every_number_an_answer_gives_opens_the_things_it_counts(client, notebook, asked):
    done = stats_ask.ask(asked, notebook, nb.NOW, {})
    shown = [(row["value"], row["opens"]) for row in (done.chart or {}).get("rows", [])] + [(fact["count"], fact["opens"]) for fact in done.facts if fact.get("opens")]
    assert shown
    assert not [(value, opens) for value, opens in shown if _items(client, opens)["value"] != value]


def test_a_list_is_as_long_as_its_total_and_pages_on(client, notebook):
    for i in range(70):
        notebook.add(Entry(content=f"filler {i}", created_at=nb.NOW, updated_at=nb.NOW))
    notebook.commit()
    ids, more = [], True
    while more:
        part = _items(client, {"thing": "notes", "offset": len(ids)})
        ids, more = ids + [row["id"] for row in part["rows"]], part["more"]
    assert len(ids) == len(set(ids)) == part["total"] == len(nb.NOTES) + 70


def test_the_headline_is_the_period_against_the_same_days_before(notebook):
    page = _page(notebook, "this week")
    notes = page["headline"][0]
    assert notes["value"] == len(nb.notes(keep=lambda n: date(2026, 10, 12) <= n.at.date() <= nb.TODAY))
    assert notes["before"] == len(nb.notes(keep=lambda n: date(2026, 10, 5) <= n.at.date() <= date(2026, 10, 7)))
    assert page["period"]["against"] == "the same days last week"


def test_all_of_it_has_nothing_to_be_set_against(notebook):
    page = _page(notebook, "all of it")
    assert page["period"]["against"] == ""
    assert {one["before"] for one in page["headline"]} == {None}
    assert page["headline"][0]["value"] == len(nb.NOTES)


def test_no_change_is_claimed_from_before_the_notebook_began(notebook):
    page = stats_page.page(notebook, nb.NOW, stats_period.named("range", nb.TODAY, 0, date(2025, 6, 1), date(2025, 6, 30)), 0)
    assert page["period"]["against"] == "" and page["headline"][0]["before"] is None


@pytest.mark.parametrize("name", PERIODS)
def test_a_chart_is_drawn_only_where_there_is_a_shape(notebook, name):
    for section in _page(notebook, name)["sections"]:
        for chart in section["charts"]:
            if "counts" in chart:
                assert sum(1 for n in chart["counts"] if n) >= 2, chart["title"]
                continue
            assert sum(1 for row in chart["rows"] if row["value"]) >= 2, chart["title"]
            assert len(chart["rows"]) >= 3 or chart["kind"] == "bars", chart["title"]


def test_an_empty_section_is_one_line_and_one_with_nothing_ever_is_not_there(notebook, session):
    quiet = {section["key"]: section for section in _page(notebook, "a quiet day")["sections"]}
    assert quiet["writing"]["note"] and not quiet["writing"]["figures"] and not quiet["writing"]["charts"]


def test_a_new_notebook_has_no_sections_and_no_questions(session, monkeypatch):
    pin_clock(monkeypatch, nb.NOW)
    page = stats_page.page(session, nb.NOW, stats_period.named("month", nb.TODAY), 0)
    assert page["sections"] == [] and page["headline"] == [] and page["ask"] == []


@pytest.mark.parametrize("name", PERIODS)
def test_nothing_private_is_on_the_page_or_in_a_list(client, notebook, name):
    page = _page(notebook, name)
    said = repr(page) + "".join(repr(_items(client, opens)) for _, opens, _ in _addresses(page, []))
    assert not [word for word in nb.SECRETS if word in said]


def test_what_is_written_about_more_and_less_moved_by_two_or_more(notebook):
    page = _page(notebook, "a stretch")
    moved = [(one["title"], row) for section in page["sections"] for one in section["lists"] if one.get("moved") for row in one["rows"]]
    assert moved
    for title, row in moved:
        gap = row["value"] - row["before"]
        assert (gap >= 2) if title == "Written about more" else (gap <= -2)


@pytest.mark.parametrize("name", PERIODS)
def test_the_first_questions_have_an_answer(notebook, name):
    asked = _page(notebook, name)["ask"]
    assert 2 <= len(asked) <= 4
    for question in asked:
        done = stats_ask.ask(question, notebook, nb.NOW, {})
        assert done.kind != "none" and done.asked == question, (question, done.text)


def test_the_route_reads_the_period_and_refuses_one_it_does_not_know(client, notebook):
    june = client.get("/statistics?period=range&from=2026-06-01&to=2026-06-30").json()
    assert june["period"]["days"].endswith("30 June")
    unread = client.get("/statistics?period=fortnight")
    assert unread.status_code == 422
    none = client.get("/statistics/items?thing=secrets").json()
    assert none["total"] == 0


def test_how_long_since_is_asked_in_the_past():
    """ "How long since I last write notes": a next question on the page (2026-12-22)."""
    from tessellate.ai import stats_phrase
    from tessellate.ai.stats_read import Ask

    said = {key: stats_phrase._did(Ask(things=(key,), since=True)) for key in stats_phrase._ASKED if "did I" in stats_phrase._ASKED[key][1]}
    assert said["notes"] == "wrote notes" and said["reminders_done"] == "finished reminders", said
    assert not [one for one in said.values() if one.split()[0] in ("write", "make", "finish", "use", "add", "edit", "mention")], said


def test_a_page_of_all_time_says_when_it_began(client):
    """ "Choose dates" after "All time" starts from it; an empty first date was refused, kept, and refused again on every opening."""
    whole = client.get("/statistics?period=all").json()["period"]
    assert whole["from"] == "" and whole["since"] <= whole["to"]
    again = client.get(f"/statistics?period=range&from={whole['since']}&to={whole['to']}")
    assert again.status_code == 200
