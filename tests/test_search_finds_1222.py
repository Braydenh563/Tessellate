"""What the search box finds and says (audit 2026-12-22): one-digit numbers, a word it called corrected, the bin, and
scripts written without spaces."""

from __future__ import annotations

import pytest


def _add(client, *texts: str) -> list[int]:
    made = []
    for text in texts:
        saved = client.post("/entries", json={"content": text, "defer_filing": True})
        assert saved.status_code == 201, saved.text
        made.append(saved.json()["id"])
    return made


def _ask(client, q: str, **more) -> dict:
    return client.get("/search", params={"q": q, "hybrid": False, **more}).json()


# --- one-digit numbers -----------------------------------------------------------------
@pytest.mark.parametrize("q", ["week 2", "Week 2 feedback", "beta week 2"])
def test_a_one_digit_number_names_the_week(client, q):
    _add(client, "Week 4\n\nThe week the week plan slipped.", "Beta feedback, week 2\n\nGood.", "Week 3 review")
    assert [hit["title"] for hit in _ask(client, q)["hits"]] == ["Beta feedback, week 2"]


def test_a_number_written_with_marks_is_found(client):
    _add(client, "1:5:5 at night, then rest.", "Lunch at 1.", "Room 5")
    assert [hit["title"] for hit in _ask(client, "1:5:5")["hits"]] == ["1:5:5 at night, then rest."]
    assert _ask(client, "2:5:7")["hits"] == [], "not every note with a 5 in it"


def test_a_number_no_note_holds_still_finds_by_the_words(client):
    _add(client, "Garden week plan", "Plan the kitchen", "A week off")
    found = [hit["title"] for hit in _ask(client, "garden week 7")["hits"]]
    assert found == ["Garden week plan"], "the words together, not any one of them"


@pytest.mark.parametrize("q", ["top 3 books", "3 books", "the last 5 books"])
def test_how_many_is_not_looked_for(client, q):
    from tessellate.search.query import search_terms

    said = search_terms(q, numbers=True)
    assert said[-1] == "books" and not any(t.isdigit() for t in said)


def test_only_the_search_reads_the_number():
    """The composer scores sentences by the same words: with the digit in them "split that between 2" lost its sum and
    "table 4" its quoted line."""
    from tessellate.search.query import search_terms

    assert search_terms("week 2", numbers=True) == ["week", "2"]
    assert search_terms("week 2") == ["week"]
    assert search_terms("note 7") == ["note", "7"], "a note by its own number, for every reader"


def test_chats_note_search_reads_the_number_too(client, session):
    from tessellate.search import search_manager

    ids = _add(client, "Week 4 notes, week by week", "Feedback from week 2", "Holiday week")
    assert [e.id for e in search_manager.keyword_search(session, "week 2")] == [ids[1]]
    assert {e.id for e in search_manager.keyword_search(session, "week 9")} == set(ids)


# --- "Showing results for" --------------------------------------------------------------
@pytest.mark.parametrize("q", ["last-writer-wins", "Last-Writer-Wins", "co-op's rota", "couldn't settle"])
def test_words_a_note_holds_are_not_corrected(client, q):
    _add(client, "Merge rule: last-writer-wins on every field.", "The lasting list", "The co-op's rota", "Could we settle? I couldn't settle.")
    body = _ask(client, q)
    assert body["hits"] and body["corrected"] == ""


def test_a_slip_inside_a_hyphenated_word_is_corrected_there(client):
    _add(client, "Sourdough-starter schedule")
    body = _ask(client, "sourdogh-starter")
    assert body["hits"] and body["corrected"] == "sourdough-starter"


# --- the bin ---------------------------------------------------------------------------
def test_maybe_you_mean_never_names_a_note_in_the_bin(client):
    (gone,) = _add(client, "Quokkazine subscription renewal is 40 dollars.")
    assert _ask(client, "quokkazyne renewals")["hits"] or _ask(client, "quokkazine")["hits"]
    client.delete(f"/entries/{gone}")
    body = _ask(client, "quokkazine")
    assert body["hits"] == [] and body["nearest"] is None


def test_maybe_you_mean_stays_in_the_space_being_read(client):
    client.post("/entries", json={"content": "Quokkazine subscription"}, headers={"X-Workspace-ID": "work"})
    read = {"params": {"q": "quokkazin renewals dollars zebra", "hybrid": False}}
    assert client.get("/search", headers={"X-Workspace-ID": "personal"}, **read).json()["nearest"] is None


def test_a_word_only_a_binned_note_says_is_no_correction(client):
    (gone, _kept) = _add(client, "Quokkazine subscription", "Renewal of the lease")
    assert _ask(client, "quokkazne")["corrected"] == "quokkazine"
    client.delete(f"/entries/{gone}")
    body = _ask(client, "quokkazne renewal")
    assert body["hits"] and body["corrected"] == ""


# --- scripts without spaces ------------------------------------------------------------
@pytest.mark.parametrize(
    ("q", "said"),
    [("日本語", "matched the first line"), ("漢字", "matched the text"), ("漢字 日本語", "matched the first line"), ("kind:note", "matched your filters")],
)
def test_a_substring_match_says_where_it_matched(client, q, said):
    #: No heading, so no "title" to have matched: its first line (a tester, Ctrl+P).
    _add(client, "日本語の勉強ノート\n\n今日は漢字を十個覚えた。")
    assert _ask(client, q)["hits"][0]["explain"] == [said]


def test_the_start_of_a_held_word_is_not_corrected(client):
    _add(client, "Categories of lists", "Shed key")
    body = _ask(client, "categor")
    assert body["hits"][0]["title"] == "Categories of lists" and body["corrected"] == ""
    assert _ask(client, "categor lisst")["corrected"] == "categor lists"


def test_a_slip_beside_a_right_word_is_put_right_before_any_word_will_do(client):
    _add(client, "Garden tools", "Tools for the kitchen", "Kitchen tools again")
    body = _ask(client, "gardn tools")
    assert body["corrected"] == "garden tools"
    assert [hit["title"] for hit in body["hits"]] == ["Garden tools"]


def test_the_literal_search_and_the_words_agree_on_who_reads_a_number(client):
    """One of them looks, never both: a code file came back twice, and the count was one more than the rows."""
    from tessellate.search import code_literal

    client.post("/documents", json={"title": "conf.py", "content": "x = 1\nweek 2 = 1:5:5\n", "file_type": "py"})
    assert code_literal.wanted("x = 1") == "x = 1" and code_literal.wanted("1:5:5") == ""
    for q in ("x = 1", "1:5:5", "week 2"):
        got = _ask(client, q)
        assert len({(hit["kind"], hit["id"]) for hit in got["hits"]}) == len(got["hits"]) == got["found"]["code"] == 1, (q, got)
