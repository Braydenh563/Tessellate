"""L-chat-716 and 717 (INBOX 1908 g, h): "most common topics" and "most common categories" are counted from the
filing and answered as a lead sentence and a card per name (a `bars` block), with the top name's notes in the
records column, the same with no model. Asked through the chat route, fixed clock."""

from __future__ import annotations

import pytest

from tests import _clock
from tests._seed_1030 import asker
from tests._seed_stats_bars import NOW, seed


@pytest.fixture
def go(client, session, monkeypatch):
    seed(session)
    _clock.pin_clock(monkeypatch, NOW)
    return asker(client, monkeypatch)


def _panel(events):
    return next((e["layout"] for e in events if e.get("type") == "panel" and e.get("panel") == "layout"), None)


def _final(text, events):
    """What the bubble ends up saying: an `answer_final` replaces the streamed words."""
    return next((e["text"] for e in reversed(events) if e.get("type") == "answer_final"), text)


def _meta(events):
    return next(e for e in events if e.get("type") == "meta")


PHRASINGS = {
    "most common categories": "category",
    "biggest categories": "category",
    "top tags": "tag",
    "most used tags": "tag",
    "most common topics": "topics",
    "what are my top topics": "topics",
    "most common themes": "topics",
}


@pytest.mark.parametrize("question", PHRASINGS)
def test_a_notebook_shape_question_is_counted_and_drawn_as_bars(go, question):
    text, events = go(question)
    block = _panel(events)
    assert block and block["kind"] == "bars", (question, text)
    assert "did not catch" not in text and "Not sure what you mean" not in text
    meta = _meta(events)
    assert meta["search_mode"] == "stats" and meta["raw_results"], "the records column is never empty"


def test_the_category_block_is_a_lead_and_a_card_per_category(go):
    text, events = go("most common categories")
    block = _panel(events)
    assert block["title"] == "Categories by notes"
    got = [(i["label"], i["count"]) for i in block["items"]]
    assert got[:2] == [("Courses & Study", 4), ("Hobbies", 2)] and sorted(got[2:]) == [("Home", 1), ("Uncategorised", 1)]
    assert block["lead"] == "Courses & Study leads with 4 of 8 notes."
    assert _final(text, events) == block["lead"], "the words come down to the lead once the cards draw"
    #: Bars are the counts drawn: proportional, as shares of the 8 notes.
    assert [i["share"] for i in block["items"]] == [0.5, 0.25, 0.125, 0.125]
    assert block["items"][0]["meta"] == "Newest note 28 October 2026"
    assert all(i["category"] == i["label"] for i in block["items"])


def test_the_records_column_holds_the_top_categorys_notes_newest_first(go):
    _, events = go("most common categories")
    rows = _meta(events)["raw_results"]
    assert [r["content"].splitlines()[0] for r in rows] == ["# Optics", "# Waves", "# Forces", "# Calculus"]
    assert {r["category"] for r in rows} == {"Courses & Study"}


def test_tags_match_the_dashboards_top_tags_counts(go):
    _, events = go("top tags")
    block = _panel(events)
    got = {i["label"]: i["count"] for i in block["items"]}
    #: The Dashboard widget counts every note's tags and sorts by count: the same rows.
    assert got == {"physics": 3, "garden": 2, "maths": 2, "baking": 1}
    assert all(i["tag"] == i["label"] for i in block["items"])


def test_topics_list_categories_then_tags(go):
    text, events = go("most common topics")
    block = _panel(events)
    groups = [i["group"] for i in block["items"]]
    assert groups == ["Categories"] * 4 + ["Tags"] * 4
    assert block["lead"].startswith("Courses & Study leads with 4 of 8 notes.") and "The top tag is physics" in block["lead"]
    assert _final(text, events) == block["lead"]


def test_a_question_that_names_the_notes_keeps_its_tag_sentence(go):
    text, events = go("what are the most common topics in my notes")
    assert text.startswith("By your tags")


def test_a_bars_block_is_rebuilt_from_its_primitives():
    from tessellate.ai import answer_layout

    dirty = {"kind": "bars", "title": "t", "lead": "L", "evil": 1, "items": [
        {"label": "a", "count": 3, "share": 7, "meta": "m", "category": "a", "x": "y"},
        {"label": "b", "count": "3", "share": 0.5}, {"label": "c", "count": 1, "share": -2, "tag": "c"}]}
    got = answer_layout.clean(dirty)
    assert got == {"kind": "bars", "title": "t", "lead": "L", "items": [
        {"label": "a", "meta": "m", "category": "a", "count": 3, "share": 1.0}, {"label": "c", "tag": "c", "count": 1, "share": 0.0}]}
    assert answer_layout.plain(got).splitlines() == ["t", "a: 3 (m)", "c: 1"]


def test_the_card_is_one_button_that_opens_its_name_and_the_guide_says_so():
    from tests._app_js import frontend_text
    from tessellate.ai import help_chat

    js = frontend_text("reply-layout.js")
    assert 'el("button", "embed-card reply-note-card reply-bars-card")' in js
    assert "showCategoryNotes(item.category" in js and "filterNotesByTag(item.tag)" in js and "Kit.replyMeter(item.share" in js
    body = next(t["body"] for t in help_chat.HELP_TOPICS if t["id"] == "notebook-count-cards")
    assert "most common topics" in body and "share" in body and "Matching records" in body
