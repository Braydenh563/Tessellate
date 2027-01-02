"""Source text: the renderer's wiring is read from reply-layout.js (no browser here; the drawn layout is
measured by the sweep named in CHANGELOG). Answer layouts (L-chat-633, the owner 2026-12-13: "show me the last 12 notes I wrote ... show it to me
in a cool ui layout. the ai should be able to do the same and better in the same cool ui layouts").

The block's shape and its plain-text fallback (`ai/answer_layout.py`), which answers carry one
(`api/chat_layout.py`), that it is kept with the saved turn (`conversation_drawn.panels_field`), and the
renderer's wiring (`reply-layout.js`, in the reply kit's lazy bundle)."""

from __future__ import annotations

from datetime import datetime, timedelta

import pytest

from tessellate.ai import answer_layout
from tessellate.api import chat_layout
from tessellate.api.conversation_drawn import panels_field
from tessellate.entry import manager
from tests._app_js import app_js_text, frontend_text
from tests._clock import pin_clock
from tests.test_composer_route_688 import _ask

NOW = datetime(2026, 12, 13, 9, 0)


@pytest.fixture()
def clock(monkeypatch):
    pin_clock(monkeypatch, NOW)


@pytest.fixture()
def fourteen(session):
    for day in range(14):
        entry = manager.create_entry(session, f"# Topic {day}\n\nSome words about topic {day} " + "and more " * day)
        entry.created_at = entry.updated_at = NOW - timedelta(days=30 - day)
    session.commit()


def _layouts(out: dict) -> list[dict]:
    return [p["layout"] for p in out.get("panel", []) if p["panel"] == "layout"]


# --- the shape ---------------------------------------------------------------------------------------


def test_every_kind_cleans_to_its_primitives_and_reads_as_text():
    blocks = [
        answer_layout.tiles("Your notebook", [{"label": "notes", "value": 18, "line": "Most in Nov"}]),
        answer_layout.table("2 notes", [{"key": "note", "label": "Note"}, {"key": "figure", "label": "Words", "align": "end"}],
                            [{"note": "Garden", "figure": 120, "id": 3}, {"note": "Tea", "figure": 9, "id": 4}]),
        answer_layout.cards("2 notes", [{"id": 3, "title": "Garden", "meta": "Home"}, {"id": 4, "title": "Tea"}]),
        answer_layout.timeline("Week", [{"at": "2026-12-01", "label": "Garden", "id": 3}]),
        answer_layout.record("Garden", [{"label": "Words", "value": 120}], note_id=3),
    ]
    for block in blocks:
        assert answer_layout.clean(block) == block, block["kind"]
    assert [answer_layout.plain(b).splitlines()[1] for b in blocks] == [
        "notes: 18 (Most in Nov)", "Note | Words", "- Garden (Home)", "2026-12-01: Garden", "Words: 120"]
    assert answer_layout.plain(blocks[1]).splitlines()[2] == "Garden | 120"


def test_clean_drops_what_is_not_a_block_and_caps_what_is():
    assert answer_layout.clean({"kind": "script", "items": [{"title": "x"}]}) is None
    assert answer_layout.clean({"kind": "cards", "items": []}) is None
    assert answer_layout.clean("cards") is None
    many = answer_layout.clean(answer_layout.cards("t", [{"id": i, "title": "x" * 900, "html": "<b>"} for i in range(80)]))
    assert len(many["items"]) == answer_layout.MAX_ITEMS and len(many["items"][0]["title"]) == 300
    assert "html" not in many["items"][0]
    #: An id is a note only when it is an integer; a column needs its key; an `align` is "end" or nothing.
    table = answer_layout.clean(answer_layout.table("t", [{"key": "a", "align": "left"}, {"label": "no key"}], [{"a": 1, "id": "7"}]))
    assert table["columns"] == [{"key": "a"}] and table["rows"] == [{"a": 1}]


# --- which answers carry one -------------------------------------------------------------------------


def test_the_last_twelve_notes_are_cards_newest_first(client, clock, fourteen):
    out = _ask(client, "show me the last 12 notes I wrote", use_tools=False)
    [block] = _layouts(out)
    assert block["kind"] == "cards" and block["title"] == "12 notes"
    assert [c["title"] for c in block["items"]][:3] == ["Topic 13", "Topic 12", "Topic 11"]
    first = block["items"][0]
    assert isinstance(first["id"], int) and "26 November 2026" in first["meta"] and "words" in first["meta"]


def test_a_counted_list_of_notes_is_a_table_with_its_figure_at_the_end(client, clock, fourteen):
    out = _ask(client, "what are my longest notes", use_tools=False)
    [block] = _layouts(out)
    assert block["kind"] == "table"
    assert "title" in {c["key"] for c in block["columns"]} and block["columns"][-1] == {"key": "words", "label": "Words", "align": "end"}
    figures = [r["words"] for r in block["rows"]]
    assert figures == sorted(figures, reverse=True) and all(isinstance(r["id"], int) for r in block["rows"])


def test_the_notebook_statistics_keep_their_live_tiles_and_no_second_block(client, clock, fourteen):
    out = _ask(client, "what are my notebook statistics", use_tools=False)
    assert [p["panel"] for p in out.get("panel", [])] == ["statistics"]


def test_a_single_note_or_a_question_about_a_subject_carries_none(session):
    assert chat_layout.layout_for(session, {"stats": {"kind": "longest-notes", "facts": [{"label": "A", "count": 3, "id": 1}]}}, "x") is None
    assert chat_layout.layout_for(session, {"search_mode": "meaning"}, "See [A](#/notes/1) and [B](#/notes/2).") is None
    assert chat_layout.layout_for(session, {"search_mode": "recent"}, "") is None


def test_the_block_is_the_same_with_a_model_on(client, clock, fourteen, fake_ollama):
    """Decision 75: the layout is read from what the turn computed, not from the words, so a model that
    writes the answer's words gets the same block."""
    off = _layouts(_ask(client, "what are my longest notes", use_tools=False))
    on = _layouts(_ask(client, "what are my longest notes", use_tools=False, notes_only=False))
    assert on == off


def test_a_saved_turn_keeps_its_layout_and_nothing_else():
    block = answer_layout.cards("2 notes", [{"id": 3, "title": "Garden"}, {"id": 4, "title": "Tea"}])
    kept = panels_field([{**answer_layout.event(block), "onclick": "x"}, {"panel": "layout", "layout": {"kind": "bad"}}])
    assert kept == {"panels": [answer_layout.event(block)]}


# --- the renderer -----------------------------------------------------------------------------------


def test_the_renderer_is_in_the_reply_kit_bundle_and_draws_from_the_recipes():
    js = frontend_text("reply-layout.js")
    assert '"/js/reply-layout.js"]' in app_js_text()
    #: The reply panel's shell, the markdown table's scroller and bar, the note embed card, the stat tile.
    for recipe in ("Kit.replyPanelShell(", "openNavHistoryMenu.tableScroller()", "buildTableBlock(", '"embed-card reply-note-card"', '"reply-stat"'):
        assert recipe in js, recipe
    assert 'th.scope = "col"' in js and "innerHTML" not in js
    kit = frontend_text("reply-kit.js")
    assert "REPLY_PANELS[event?.panel] || Kit.panels?.[event?.panel]" in kit
    #: The stream keeps a layout with the turn, as it does a timeline strip.
    assert 'event.panel === "layout"' in frontend_text("chat-turn-stream.js")


# --- lane Q's records result (composer_query.published) ----------------------------------------------


def _result(**over) -> dict:
    base = {"table": "decisions", "noun": ["decision", "decisions"], "groups": [],
            "columns": [{"key": "date", "header": "Date", "type": "date"}, {"key": "choice", "header": "Choice", "type": "text"},
                        {"key": "times", "header": "Times", "type": "number"}],
            "rows": [{"date": "2026-12-01", "choice": "Postgres", "times": 2, "_note": 4}, {"date": "2026-11-20", "choice": "MongoDB", "times": 1, "_note": 3}]}
    return {**base, **over}


def test_a_records_list_of_other_rows_is_a_table_of_its_columns():
    from tessellate.api import chat_layout

    block = chat_layout._records(None, _result(), "Your 2 decisions, newest first:\n\n- Postgres")
    assert block["kind"] == "table" and block["title"] == "2 decisions"
    assert [c["label"] for c in block["columns"]] == ["Date", "Choice", "Times"]
    assert block["columns"][2]["align"] == "end" and "align" not in block["columns"][0]
    assert [r["id"] for r in block["rows"]] == [4, 3]


def test_a_records_answer_said_as_a_table_or_by_groups_carries_none():
    from tessellate.api import chat_layout

    said = "Your decisions:\n\n| Date | Choice |\n| --- | --- |\n| 1 Dec | Postgres |"
    assert chat_layout._records(None, _result(), said) is None
    assert chat_layout._records(None, _result(groups=[{"key": "December 2026", "count": 2, "value": None}]), "x") is None
    assert chat_layout._records(None, _result(rows=_result()["rows"][:1]), "x") is None
