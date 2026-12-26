"""L-chat-950: a card needs a term of one to four words and a description of five words or more."""

from tessellate.ai import study


def _qs(text):
    return [c.q for c in study.cards(text, facts=True)]


def test_a_label_and_a_short_value_are_not_a_definition():
    qs = _qs("# ACC2100\n\nLecturer is Dr Helen Marsh.\nFormula sheet is allowed, one page double sided.\nRevenue is income from sales of goods.\n")
    assert not any("Dr Helen Marsh" in q or "double sided" in q or "Lecturer" in q for q in qs), qs
    assert any("Revenue" in q for q in qs), qs
