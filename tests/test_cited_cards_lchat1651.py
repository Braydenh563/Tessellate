"""Source text: the card is page JS that needs a browser, so the code is read; the measured run is in CHANGELOG. L-chat-1651: a cited note's card is structured like the Matching records card."""

from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent


def _js():
    return (ROOT / "frontend" / "js" / "answer-kit.js").read_text(encoding="utf-8")


def test_the_cited_sentence_leads_the_card_preview():
    js = _js()
    assert "g.note_id === entry.id && !Kit.isItemRow(g) && g.sentence" in js


def test_the_card_has_a_category_and_date_line_under_the_title():
    js = _js()
    assert 'className: "chat-source-meta muted"' in js
    assert "entry?.category" in js and "relativeTime(entry.created_at)" in js


def test_the_title_wraps_to_two_lines_not_one_truncated_line():
    css = (ROOT / "frontend" / "css" / "02-chat-graph.css").read_text(encoding="utf-8")
    block = css.split(".chat-source-title {", 1)[1].split("}", 1)[0]
    assert "-webkit-line-clamp: 2" in block and "nowrap" not in block
