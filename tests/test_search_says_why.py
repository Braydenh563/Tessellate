"""A search result shows why it is there: the word that matched is quoted, marked and, when only related, named."""

from __future__ import annotations

from pathlib import Path

import pytest

from tessellate.search import matched


def _search(client, q, **params):
    return client.get("/search", params={"q": q, **params}).json()["hits"]


def _write(client, *contents):
    for content in contents:
        made = client.post("/entries", json={"content": content})
        assert made.status_code == 201


@pytest.mark.parametrize(
    ("asked", "text", "marked"),
    [
        ("mum", "Christmas at Mum's house", ["Mum's"]),
        ("hydrangeas", "the blue hydrangea", ["hydrangea"]),
        ("18500", "Budget is $18,500 now", ["18,500"]),
        ("lark", "Larkspur Way", ["Larkspur"]),
        ("an", "answer an email", ["an"]),
        ("run", "Ran in the rain", ["Ran"]),
    ],
)
def test_the_words_marked_are_the_ones_the_index_matched(asked, text, marked):
    assert matched.Finder([asked]).words(text) == marked


def test_the_quote_is_never_the_title_again_and_has_no_layout_marks(client):
    _write(client, "# Invoices out\n\nMercer sent 14 December.\n\n- [ ] Chase the Okafor invoice\n- [x] Post it")
    hit = _search(client, "invoices")[0]
    assert hit["title"] == "Invoices out"
    assert not hit["snippet"].startswith(("#", "Invoices out"))
    assert "- [" not in hit["snippet"] and "Chase the Okafor invoice" in hit["snippet"]
    assert "invoice" in hit["matched"]


def test_a_long_note_is_quoted_where_another_form_of_the_word_is(client):
    filler = "The path runs along the fence and past the shed to the gate. " * 12
    _write(client, f"# Garden\n\n{filler}The hydrangea moves before spring.")
    hit = _search(client, "hydrangeas")[0]
    assert "hydrangea moves" in hit["snippet"]
    assert hit["matched"] == ["hydrangea"]


def test_a_related_word_is_named_quoted_and_marked(client):
    _write(client, "# Larkspur\n\nShe can now go to a bigger budget if the lighting is in.")
    hit = _search(client, "insurance")[0]
    assert hit["explain"] == ["matched the related word \u201cbudget\u201d"]
    assert hit["matched"] == ["budget"]


def test_related_words_only_top_up_what_the_typed_word_found(client):
    """One real hit was followed by every note that said client, supplier or budget."""
    _write(client, "Van insurance renews in January.", *(f"# Job {n}\n\nThe budget for job {n} is agreed." for n in range(8)),
           *(f"The heron came back to pond {n}." for n in range(20)))
    hits = _search(client, "insurance")
    assert "insurance" in hits[0]["snippet"]
    assert len(hits) == 3


def test_find_anything_reads_its_actions_again_once_a_guess_is_refused():
    """The first search for "insurance" kept "Your SearXNG instance": the word was read as a slip of "instance"
    until the server said it is a word, and only the command palette and Settings then looked again."""
    source = (Path(__file__).resolve().parents[1] / "frontend/js/app-palette.js").read_text(encoding="utf-8")
    start = source.index('document.addEventListener("meaning-ready"')
    handler = source[start : source.index("\n  });", start)]
    assert "finderOverlay()" in handler and "finderSearch()" in handler


def test_the_related_word_is_named_as_written_and_first(monkeypatch):
    """Each related word was looked for through the whole text: three seconds on a document of 60,000 words."""
    from tessellate.search import matched

    monkeypatch.setattr("tessellate.ai.related_terms.related", lambda term: ["policy", "cost cap", "budget"])
    assert matched.near("Our Budgets went up. BUDGETS again.", ["insurance"]) == "Budgets"
    assert matched.near("The budget and its Cost  cap", ["insurance"]) == "Cost  cap"
    assert matched.near("Nothing here", ["insurance"]) == ""
    asked = []
    real = matched.Finder.holds
    monkeypatch.setattr(matched.Finder, "holds", lambda self, word: asked.append(1) or real(self, word))
    matched.near("the same few words " * 500, ["insurance"])
    assert len(asked) < 20
