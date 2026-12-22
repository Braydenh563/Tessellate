""""Since you wrote this": the notes newer than a document that bear on it (`ai/newer_notes.py` and its route).

No model anywhere: a note is offered only when it shares words that are rare in this notebook, and each offer says
which words, which heading they belong under, and quotes the note's own sentence. Private notes are never read.
"""

from __future__ import annotations

import json
from datetime import datetime, timedelta, timezone

import pytest

from tessellate.ai import newer_notes
from tests import newer_notes_corpus
from tests._clock import pin_clock

DOC = """# Harbor launch brief

## Launch risks

The store review takes longer than a week.

## Pricing

One free tier and one paid. The comparison table sits above the fold.
"""


def _note(i: int, text: str, days: int = 1):
    return newer_notes.Note(id=i, text=text, made=datetime(2026, 3, 1, tzinfo=timezone.utc) + timedelta(days=days))


#: Enough unrelated notes that a shared word means something (rarity is measured against them).
FILLER = [
    _note(100 + i, f"Watered the {w} this morning and sorted the shed shelves")
    for i, w in enumerate(["beans", "tomatoes", "basil", "mint", "squash", "kale", "leeks", "chard", "figs", "pears", "plums", "dill"])
]


def _find(notes, content=DOC, title="Harbor launch brief", **kw):
    return newer_notes.find(title, content, notes, [n for n in notes] + FILLER, **kw)


def test_a_note_about_the_pricing_table_lands_under_pricing():
    found = _find([_note(1, "Pricing: the comparison table is confusing testers, move the paid tier left")])
    assert [f.id for f in found] == [1]
    assert found[0].section == "Pricing"
    assert "table" in found[0].shared and found[0].quote.startswith("Pricing: the comparison table")


def test_the_quote_is_the_sentence_that_shares_the_words_not_the_first():
    text = "Ate a sandwich. The Harbor store review came back rejected over the screenshots."
    found = _find([_note(2, text)])
    assert found and found[0].quote == "The Harbor store review came back rejected over the screenshots."
    assert found[0].section == "Launch risks"


def test_one_shared_everyday_word_is_not_enough():
    assert _find([_note(3, "Had a long week, slept badly")]) == []


def test_an_unrelated_note_is_not_offered():
    assert _find([_note(4, "Sourdough starter doubled after the second feed")]) == []


def test_two_shared_words_need_a_name_from_the_page():
    """Two ordinary words in common are as often another subject (someone else's store, another review)."""
    assert _find([_note(8, "The store review of my blender took a star off")]) == []
    named = _find([_note(9, "The Harbor store review is booked")])
    assert [f.id for f in named] == [9]
    many = _find([_note(10, "A comparison of each paid tier, as a table, is unreadable")])
    assert [f.id for f in many] == [10], "four of the page's words are enough without a name"


def test_a_name_inside_the_page_counts_but_a_month_does_not():
    page = "Trip in April\n\n## Days\n\nStay in Asakusa near the temple, blossom in April.\n"
    assert _find([_note(11, "Asakusa temple blossom is early")], content=page, title="Japan plan")
    assert _find([_note(12, "Holiday club in April, the temple fete too")], content=page, title="Japan in April") == []


def test_someone_elses_thing_is_not_the_pages():
    page = "Standpipe by the gate leaks water on the allotment.\n"
    title = "Allotment meetings"
    assert _find([_note(15, "Dad's allotment in Leeds has a standpipe")], content=page, title=title) == []
    assert _find([_note(16, "The allotment has a new standpipe by the gate")], content=page, title=title)
    #: An owner the page names, or a day, takes nothing away.
    assert _find([_note(17, "Sunday's standpipe rota for the allotment gate")], content=page, title=title)


def test_one_name_needs_two_more_words_and_two_names_need_none():
    """Re-review: a name and one ordinary word was how the same person's other business got offered."""
    page = "## Days\n\nStay in Asakusa. Ask Kenji about the ferry tickets.\n"
    assert _find([_note(40, "Kenji sold a guitar and some tickets")], content=page, title="x") == []
    assert _find([_note(41, "Kenji booked the ferry tickets")], content=page, title="x")
    assert _find([_note(42, "Kenji loves Asakusa")], content=page, title="x")


def test_a_dream_a_programme_a_neighbour_or_last_year_is_not_the_page():
    text = "The Harbor store review rejected the screenshots"
    for i, aside in enumerate(["Dreamt ", "TV episode: ", "Our neighbour says ", "Last year "]):
        assert _find([_note(50 + i, aside + text)]) == [], aside
    #: Unless the page speaks of it too.
    assert _find([_note(55, "Last year " + text)], content=DOC + "\nLast year it took a week.\n")


def test_a_sentence_too_long_to_quote_whole_is_not_offered():
    """A quote cut short can say the opposite: the "not" may be past the cut."""
    long = "The Harbor store review rejected the screenshots " + "and then some more words " * 12 + "but that was not true."
    assert _find([_note(60, long)]) == []


def test_any_change_to_a_note_changes_its_stamp():
    """Re-review: a correction added below left the quoted sentence, and so the offer, looking the same."""
    first = "The Harbor store review approved the screenshots."
    before = _find([_note(61, first)])[0]
    after = _find([_note(61, first + "\n\nCorrection: that was wrong, it was rejected.")])[0]
    assert before.quote == after.quote and before.stamp != after.stamp


def test_offers_on_a_made_up_notebook_are_rarely_wrong():
    """The measure the rules are held to: six pages, everyday notes, and near misses that share their words."""
    notes = [_note(i, text) for i, (_, text) in enumerate(newer_notes_corpus.NOTES)]
    near = [_note(1000 + i, text) for i, text in enumerate(newer_notes_corpus.NEAR_MISSES)]
    right = wrong = misled = 0
    for key, (title, content) in newer_notes_corpus.PAGES.items():
        for o in newer_notes.find(title, content, notes, notes, limit=999):
            good = key in newer_notes_corpus.NOTES[o.id][0]
            right, wrong = right + good, wrong + (not good)
        misled += len(newer_notes.find(title, content, near, notes + near, limit=999))
    other = [_note(2000 + i, text) for i, text in enumerate(newer_notes_corpus.ADVERSARIAL)]
    held = [_note(3000 + i, text) for i, (_, text) in enumerate(newer_notes_corpus.HELD_OUT)]
    fooled = found = 0
    for key, (title, content) in newer_notes_corpus.PAGES.items():
        fooled += len(newer_notes.find(title, content, other, notes + other, limit=999))
        for o in newer_notes.find(title, content, held, notes + held, limit=999):
            good = key in newer_notes_corpus.HELD_OUT[o.id - 3000][0]
            found, wrong = found + good, wrong + (not good)
    assert wrong == 0, "an everyday note was offered to a page it is not about"
    assert misled <= 2 and fooled <= 2, "near misses offered"
    assert right >= 13 and found >= 3, "true offers lost"


def test_a_note_the_page_already_quotes_or_links_is_left_out():
    quoted = DOC + "\n> The store review came back rejected over the screenshots.\n"
    assert _find([_note(5, "The store review came back rejected over the screenshots.")], content=quoted) == []
    linked = DOC + "\nSee [[Harbor store review]].\n"
    assert _find([_note(6, "# Harbor store review\n\nRejected over the screenshots, the store review says")], content=linked) == []


def test_a_note_with_its_own_title_can_be_linked_and_a_long_first_line_cannot():
    found = _find([_note(7, "# Harbor store review\n\nRejected over screenshots, the store wants new ones")])
    assert found[0].link == "Harbor store review"
    long = "The store review for the Harbor launch came back rejected because the screenshots showed the old pricing table and tier"
    assert _find([_note(8, long)])[0].link == ""


def test_best_first_and_capped():
    notes = [_note(i, f"Harbor store review update, build {i}", days=i) for i in range(1, 7)]
    corpus = notes + FILLER * 6
    found = newer_notes.find("Harbor launch brief", DOC, notes, corpus, limit=4)
    assert [f.id for f in found] == [6, 5, 4, 3], "equal words: the newest first"


def test_the_pages_own_name_may_be_common_and_still_connect():
    """A project's name is on many notes; it still counts, where an ordinary word that common would not."""
    notes = [_note(i, f"Harbor standup {i}: nothing else to report", days=i) for i in range(1, 5)]
    notes.append(_note(9, "Harbor launch moves to Friday", days=9))
    found = newer_notes.find("Harbor launch brief", DOC, notes, notes + FILLER * 2)
    assert [f.id for f in found] == [9]


def test_a_words_endings_do_not_hide_it():
    content = "Feed the starter, then launch the reviews."
    found = _find([_note(11, "Feeding starters after the review launches")], content=content, title="x")
    assert found and {"feeding", "starters"} <= set(found[0].shared)


def test_a_document_with_no_headings_has_no_section():
    found = _find([_note(9, "Harbor store review rejected the build")], content="Harbor store review is the risk.")
    assert found and found[0].section == ""


def test_headings_inside_code_fences_are_not_sections():
    content = "## Real\n\nThe Apple store review and its screenshots.\n\n```\n## Fake\n```\n"
    found = _find([_note(10, "Apple store review wants new screenshots")], content=content, title="x")
    assert found and found[0].section == "Real"


# --- the route ------------------------------------------------------------


@pytest.fixture
def day(monkeypatch):
    """A clock the test moves: `day(n)` puts every later write on the n-th of March."""
    at = [datetime(2026, 3, 1, 9, 0, tzinfo=timezone.utc)]
    pin_clock(monkeypatch, lambda: at[0])

    def go(n):
        at[0] = datetime(2026, 3, n, 9, 0, tzinfo=timezone.utc)

    return go


def _make(client, content):
    r = client.post("/entries", json={"content": content})
    assert r.status_code == 201, r.text
    return r.json()["id"]


def _doc(client, **extra):
    r = client.post("/documents", json={"title": "Harbor launch brief", "content": DOC, **extra})
    assert r.status_code == 201, r.text
    return r.json()["id"]


def _ids(client, doc):
    return [n["id"] for n in client.get(f"/documents/{doc}/newer").json()["notes"]]


def _seed_filler(client):
    for n in FILLER:
        _make(client, n.text)


def test_route_offers_only_notes_written_after_the_page(client, day):
    before = _make(client, "Harbor store review takes a week")
    _seed_filler(client)
    day(2)
    doc = _doc(client)
    day(3)
    after = _make(client, "Harbor store review rejected the screenshots")
    assert _ids(client, doc) == [after] and before != after


def test_route_dismiss_and_caught_up_keep_the_page_quiet_without_touching_it(client, day):
    _seed_filler(client)
    doc = _doc(client)
    stamp = client.get(f"/documents/{doc}").json()["updated_at"]
    day(2)
    a = _make(client, "Harbor store review rejected the screenshots")
    b = _make(client, "Harbor pricing comparison table confuses testers")
    answer = client.post(f"/documents/{doc}/newer", json={"skip": [a]})
    assert answer.status_code == 200
    assert _ids(client, doc) == [b]
    day(3)
    answer = client.post(f"/documents/{doc}/newer", json={"seen": True})
    assert answer.status_code == 200
    assert _ids(client, doc) == []
    #: Marking is not editing: the page keeps its own date and its place in the list.
    assert client.get(f"/documents/{doc}").json()["updated_at"] == stamp


def test_route_never_reads_a_private_note(client, day):
    _seed_filler(client)
    doc = _doc(client)
    day(2)
    nid = _make(client, "Harbor store review rejected the screenshots")
    token = client.post("/auth/setup", json={"password": "correct horse battery"}).json()["token"]
    client.headers["X-Auth-Token"] = token
    r = client.post(f"/entries/{nid}/privacy", json={"private": True})
    assert r.status_code == 200, r.text
    assert _ids(client, doc) == []


def test_route_code_documents_have_nothing_to_offer(client, day):
    _seed_filler(client)
    doc = _doc(client, file_type="py")
    day(2)
    _make(client, "Harbor store review rejected the screenshots")
    assert _ids(client, doc) == []


def test_route_404_for_no_such_document(client):
    answer = client.get("/documents/999999/newer")
    assert answer.status_code == 404



def test_each_mark_can_be_taken_back(client, day):
    """Undo: a skipped note is offered again, and "Caught up" goes back to the mark before it."""
    _seed_filler(client)
    doc = _doc(client)
    day(2)
    a = _make(client, "Harbor store review rejected the screenshots")
    client.post(f"/documents/{doc}/newer", json={"skip": [a]})
    client.post(f"/documents/{doc}/newer", json={"unskip": [a]})
    assert _ids(client, doc) == [a]
    was = client.post(f"/documents/{doc}/newer", json={"seen": True}).json()["was"]
    client.post(f"/documents/{doc}/newer", json={"at": was})
    assert _ids(client, doc) == [a]


def test_a_repeated_heading_is_told_apart():
    """"Food" under day one and under day two are two places: the offer says which."""
    content = "## Day one\n### Food\nPasteis near the river.\n## Day two\n### Food\nSardines at the Belem harbour grill.\n"
    found = _find([_note(20, "Book the grill for sardines by the harbour in Belem")], content=content, title="x")
    assert [(o.section, o.nth) for o in found] == [("Food", 1)]


def test_a_note_that_starts_with_code_is_quoted_and_linked_by_its_words():
    found = _find([_note(21, "```python\nprint('store review')\n```\nThe Harbor store review rejected the screenshots.")])
    assert [(o.quote, o.link) for o in found] == [("The Harbor store review rejected the screenshots.", "The Harbor store review rejected the screenshots.")]


def test_a_note_that_is_only_code_is_not_offered():
    assert _find([_note(22, "```\nstore review screenshots\n```")]) == []


def test_an_imported_page_skips_the_same_notes_under_their_new_ids():
    """The folder export keeps the mark; ids are new in the notebook it is read into."""
    moved = newer_notes.moved('{"at": "2026-03-01T00:00:00+00:00", "skip": [4, 9]}', {4: 40})
    assert json.loads(moved) == {"at": "2026-03-01T00:00:00+00:00", "skip": [40]}
    assert newer_notes.moved("not json", {}) == ""


def test_a_day_or_month_is_not_a_shared_word():
    """Review: "Flight simulator session with Dad on Friday" was offered to a page that books a flight for Friday."""
    page = "## Flights\n\nBook the flight for Friday.\n"
    assert _find([_note(30, "Flight simulator session with Dad on Friday")], content=page, title="Lisbon flights") == []


def test_someone_elses_finished_kitchen_is_not_this_refit():
    page = "## Cabinets\n\nThe fitter finishes the cabinets in May. Kitchen worktop still to choose.\n"
    note = _note(31, "Sam's kitchen is finally finished, their cabinets look great")
    assert _find([note], content=page, title="Kitchen refit") == []


def test_route_never_offers_a_draft(client, day):
    _seed_filler(client)
    doc = _doc(client)
    day(2)
    draft = client.post("/entries", json={"content": "Harbor store review rejected the screenshots", "is_draft": True})
    assert draft.status_code == 201, draft.text
    assert _ids(client, doc) == []


def test_route_all_spaces_still_offers_only_the_pages_own_space(client, day):
    _seed_filler(client)
    doc = _doc(client)
    day(2)
    side = client.post("/spaces", json={"name": "Side", "icon": "ph-circles-four"}).json()["id"]
    made = client.post("/entries", json={"content": "Harbor store review rejected the screenshots"}, headers={"X-Workspace-ID": side})
    assert made.status_code == 201, made.text
    assert client.get(f"/documents/{doc}/newer", headers={"X-Workspace-ID": "all"}).json()["notes"] == []
