""""Since you wrote this": the notes newer than a document that bear on it (`ai/newer_notes.py` and its route).

A note is offered when it links to the page or names it or a heading of it, or its stored vector agrees with a line
of the page and they share a name. Here the vectors are made up (`_agreeing`); the last test measures the real model
where it is installed (`pytest -m evals`). Private notes are never read.
"""

from __future__ import annotations

import functools
import json
from datetime import datetime, timedelta, timezone

import numpy as np
import pytest

from tessellate.ai import newer_notes
from tessellate.api import routes_documents_newer
from tessellate.core import deps, embedmodels
from tessellate.core.database import EmbeddingRecord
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


#: Unrelated notes for the routes' notebook.
FILLER = [
    _note(100 + i, f"Watered the {w} this morning and sorted the shed shelves")
    for i, w in enumerate(["beans", "tomatoes", "basil", "mint", "squash", "kale"])
]


def _agreeing(notes, cosine=0.9):
    """Every note's stored vector at `cosine` from every line of the page."""
    vector = np.array([cosine, (1 - cosine**2) ** 0.5])
    return newer_notes.Meaning({n.id: vector for n in notes}, lambda line: np.array([1.0, 0.0]))


def _find(notes, content=DOC, title="Harbor launch brief", cosine=0.9, **kw):
    return newer_notes.find(title, content, notes, _agreeing(notes, cosine), **kw)


def test_without_vectors_shared_words_offer_nothing():
    """Third review: more word rules did not converge."""
    note = _note(1, "Harbor store review: the pricing comparison table in the paid tier")
    assert newer_notes.find("Harbor launch brief", DOC, [note]) == []


def test_without_vectors_a_link_or_a_name_is_offered():
    for i, text in enumerate(
        ["See [[Harbor launch brief]], it slipped", "The harbor launch brief is out of date", "Launch risks: one more"]
    ):
        assert [o.id for o in newer_notes.find("Harbor launch brief", DOC, [_note(i, text)])] == [i], text
    under = newer_notes.find("Harbor launch brief", DOC, [_note(9, "Another of the launch risks turned up")])
    assert under[0].section == "Launch risks"


def test_a_one_word_heading_or_a_part_of_a_word_is_not_a_name():
    page = "## Money\n\nAnnual rent.\n\n## Book club\n\nMonthly.\n"
    assert newer_notes.find("Allotment meetings", page, [_note(2, "Money is tight")]) == []
    assert newer_notes.find("Allotment meetings", page, [_note(3, "The book clubhouse burned")]) == []


def test_agreeing_vectors_and_a_name_from_the_page():
    note = _note(4, "The Harbor listing was turned down")
    assert [o.id for o in _find([note])] == [4]
    assert _find([note], cosine=newer_notes.AGREES - 0.01) == []
    assert _find([_note(5, "The listing was turned down")]) == [], "agreement alone"


def test_a_negated_sentence_is_offered_whole():
    text = "The Harbor store review did not reject the screenshots after all."
    assert [o.quote for o in _find([_note(6, text)])] == [text]


def test_a_hard_wrapped_sentence_or_an_abbreviation_is_not_cut():
    wrapped = "Harbor rejected the screenshots is\nnot what happened."
    assert _find([_note(7, wrapped)])[0].quote == "Harbor rejected the screenshots is not what happened."
    short = "The Harbor review took approx. Ten days, not two."
    assert _find([_note(8, short)])[0].quote == short
    quoted = "> Harbor rejected the screenshots is\n> not what happened."
    assert _find([_note(9, quoted)])[0].quote == "Harbor rejected the screenshots is not what happened."


def test_the_paragraph_the_read_cuts_through_is_not_quoted():
    """Third review: only the first `NOTE_CHARS` are read, and a sentence crossing the end was quoted short."""
    head = "Ate a sandwich.\n\n" + "x" * (newer_notes.NOTE_CHARS - 70) + "\n\n"
    text = head + "The Harbor review passed the screenshots, according to nobody who was there."
    assert len(head) < newer_notes.NOTE_CHARS < len(text)
    assert all("Harbor" not in o.quote for o in _find([_note(10, text)]))


def test_the_quote_is_the_paragraph_that_shares_the_words_not_the_first():
    text = "Ate a sandwich.\n\nThe Harbor store review came back rejected over the screenshots."
    found = _find([_note(11, text)])
    assert found and found[0].quote == "The Harbor store review came back rejected over the screenshots."


def test_someone_elses_thing_is_not_the_pages():
    page = "Standpipe by the gate leaks water on the allotment.\n"
    title = "Allotment meetings"
    assert _find([_note(15, "Dad's allotment in Leeds has a standpipe")], content=page, title=title) == []
    assert _find([_note(16, "The allotment has a new standpipe by the gate")], content=page, title=title)
    #: An owner the page names, or a day, takes nothing away.
    assert _find([_note(17, "Sunday's standpipe rota for the allotment gate")], content=page, title=title)


def test_a_dream_a_programme_a_neighbour_or_last_year_is_not_the_page():
    text = "The Harbor store review rejected the screenshots"
    for i, aside in enumerate(["Dreamt ", "TV episode: ", "Our neighbour says ", "Last year "]):
        assert _find([_note(50 + i, aside + text)]) == [], aside
    #: Unless the page speaks of it too.
    assert _find([_note(55, "Last year " + text)], content=DOC + "\nLast year it took a week.\n")


def test_a_paragraph_too_long_to_quote_whole_is_not_offered():
    """A quote cut short can say the opposite: the "not" may be past the cut."""
    long = "The Harbor store review rejected the screenshots " + "and then some more words " * 12 + "but that was not true."
    assert _find([_note(60, long)]) == []


def test_any_change_to_a_note_changes_its_stamp():
    """Re-review: a correction added below left the quoted sentence, and so the offer, looking the same."""
    first = "The Harbor store review approved the screenshots."
    before = _find([_note(61, first)])[0]
    after = _find([_note(61, first + "\n\nCorrection: that was wrong, it was rejected.")])[0]
    assert before.quote == after.quote and before.stamp != after.stamp


def test_without_vectors_no_near_miss_is_offered():
    misses = newer_notes_corpus.NEAR_MISSES + newer_notes_corpus.ADVERSARIAL + newer_notes_corpus.THIRD_NEAR
    notes = [_note(i, text) for i, text in enumerate(misses)]
    offered = [
        (key, o.quote) for key, (title, content) in newer_notes_corpus.PAGES.items() for o in newer_notes.find(title, content, notes)
    ]
    #: The one that names a heading ("book club") of the page it is not about.
    assert offered == [("books", "My sister's website has a reading list and a book club page.")]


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
    found = _find(notes, limit=4)
    assert [f.id for f in found] == [6, 5, 4, 3], "equally sure: the newest first"
    named = _note(20, "The harbor launch brief moved", days=0)
    assert _find([*notes, named])[0].id == 20, "naming the page is surer than a vector"


def test_a_words_endings_do_not_hide_a_shared_name():
    found = _find([_note(11, "Kenjis starters after the review")], content="Ask Kenji about the starter.", title="x")
    assert found and "starters" in found[0].shared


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
    before = _make(client, "Harbor launch brief: the review takes a week")
    _seed_filler(client)
    day(2)
    doc = _doc(client)
    day(3)
    after = _make(client, "Harbor launch brief: the screenshots were rejected")
    assert _ids(client, doc) == [after] and before != after


def test_route_dismiss_and_caught_up_keep_the_page_quiet_without_touching_it(client, day):
    _seed_filler(client)
    doc = _doc(client)
    stamp = client.get(f"/documents/{doc}").json()["updated_at"]
    day(2)
    a = _make(client, "Harbor launch brief: the screenshots were rejected")
    b = _make(client, "Harbor launch brief: the pricing table confuses testers")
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
    nid = _make(client, "Harbor launch brief: the screenshots were rejected")
    token = client.post("/auth/setup", json={"password": "correct horse battery"}).json()["token"]
    client.headers["X-Auth-Token"] = token
    r = client.post(f"/entries/{nid}/privacy", json={"private": True})
    assert r.status_code == 200, r.text
    assert _ids(client, doc) == []


def test_route_code_documents_have_nothing_to_offer(client, day):
    _seed_filler(client)
    doc = _doc(client, file_type="py")
    day(2)
    _make(client, "Harbor launch brief: the screenshots were rejected")
    assert _ids(client, doc) == []


def test_route_404_for_no_such_document(client):
    answer = client.get("/documents/999999/newer")
    assert answer.status_code == 404



def test_each_mark_can_be_taken_back(client, day):
    """Undo: a skipped note is offered again, and "Caught up" goes back to the mark before it."""
    _seed_filler(client)
    doc = _doc(client)
    day(2)
    a = _make(client, "Harbor launch brief: the screenshots were rejected")
    client.post(f"/documents/{doc}/newer", json={"skip": [a]})
    client.post(f"/documents/{doc}/newer", json={"unskip": [a]})
    assert _ids(client, doc) == [a]
    was = client.post(f"/documents/{doc}/newer", json={"seen": True}).json()["was"]
    client.post(f"/documents/{doc}/newer", json={"at": was})
    assert _ids(client, doc) == [a]


def test_a_repeated_heading_is_told_apart():
    """"Food" under day one and under day two are two places: the offer says which."""
    content = "## Day one\n### Food\nPasteis near the river.\n## Day two\n### Food\nSardines at Belem.\n"
    note = _note(20, "Sardines at Belem need booking")
    meaning = newer_notes.Meaning(
        {20: np.array([1.0, 0.0])}, lambda line: np.array([1.0, 0.0] if "Sardines" in line else [0.0, 1.0])
    )
    found = newer_notes.find("x", content, [note], meaning)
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


def test_route_never_offers_a_draft(client, day):
    _seed_filler(client)
    doc = _doc(client)
    day(2)
    draft = client.post("/entries", json={"content": "Harbor launch brief: the screenshots were rejected", "is_draft": True})
    assert draft.status_code == 201, draft.text
    assert _ids(client, doc) == []


def test_route_all_spaces_still_offers_only_the_pages_own_space(client, day):
    _seed_filler(client)
    doc = _doc(client)
    day(2)
    side = client.post("/spaces", json={"name": "Side", "icon": "ph-circles-four"}).json()["id"]
    made = client.post("/entries", json={"content": "Harbor launch brief: the screenshots were rejected"}, headers={"X-Workspace-ID": side})
    assert made.status_code == 201, made.text
    assert client.get(f"/documents/{doc}/newer", headers={"X-Workspace-ID": "all"}).json()["notes"] == []


def test_route_compares_stored_vectors_when_the_built_in_model_is_loaded(client, day, monkeypatch):
    class Service:
        lines: list[str] = []

        def is_ready(self):
            return True

        def backend_id(self):
            return f"fastembed:{newer_notes.MODEL}"

        def embed_text(self, text):
            self.lines.append(text)
            return np.array([1.0, 0.0], dtype="float32")

    service = Service()
    monkeypatch.setattr(routes_documents_newer, "get_embeddings", lambda: service)
    doc = _doc(client)
    day(2)
    nid = _make(client, "The Harbor listing was turned down")
    with deps.get_db().session() as session:
        session.query(EmbeddingRecord).delete()
        session.add(EmbeddingRecord(entry_id=nid, model_version=service.backend_id(), embedding=np.array([1.0, 0.0], dtype="float32").tobytes(), dim=2))
        session.commit()
    assert _ids(client, doc) == [nid]
    asked = len(service.lines)
    assert _ids(client, doc) == [nid] and len(service.lines) == asked, "the page's lines are embedded once"


@pytest.mark.evals
def test_the_real_model_offers_nothing_wrong_on_either_half():
    """`AGREES` was chosen on the even-numbered notes; the odd ones are the half it never saw."""
    fastembed = pytest.importorskip("fastembed")
    folder = embedmodels.bundled_copy(newer_notes.MODEL)
    if folder is None:
        pytest.skip("the built-in model is not on this computer")
    model = fastembed.TextEmbedding(newer_notes.MODEL, specific_model_path=str(folder), local_files_only=True)

    def embed(text):
        vector = next(iter(model.embed([text])))
        return vector / np.linalg.norm(vector)

    corpus = newer_notes_corpus
    items = [(set(k), t) for k, t in corpus.NOTES + corpus.HELD_OUT + corpus.THIRD_TRUE]
    items += [(set(), t) for t in corpus.NEAR_MISSES + corpus.ADVERSARIAL + corpus.THIRD_NEAR]
    notes = [_note(i, text) for i, (_, text) in enumerate(items)]
    meaning = newer_notes.Meaning({n.id: embed(n.text) for n in notes}, functools.lru_cache(maxsize=None)(embed))
    right, wrong = [0, 0], [0, 0]
    for key, (title, content) in corpus.PAGES.items():
        for o in newer_notes.find(title, content, notes, meaning, limit=999):
            (right if key in items[o.id][0] else wrong)[o.id % 2] += 1
            if key not in items[o.id][0]:
                print("wrong:", key, o.score, items[o.id][1])
    print(f"tuning half {right[0]} right, {wrong[0]} wrong; held out {right[1]} right, {wrong[1]} wrong")
    assert wrong[0] == 0 and wrong[1] <= 1 and right[0] >= 9 and right[1] >= 3
