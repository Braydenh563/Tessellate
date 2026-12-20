"""L-chat-940: the answer leads with the sentence that holds the asked subject and slot, and "Also" holds only lines
that share the subject, never the rest of the note."""

import datetime as dt

from tessellate.ai import composer_digest as digest

TODAY = dt.date(2026, 12, 20)
NOTES = [
    {"id": 1, "title": "Study group", "category": "Uni", "created_at": "2026-10-01T10:00:00",
     "content": "# Study group\n\nLiam does ratios. Liam's exam is on Friday 8 January at 9am in room B12. Priya does vectors. The mid sem is on 4 October at 10am in Hall 2. Bring a calculator."},
    {"id": 2, "title": "Budget", "category": "Money", "created_at": "2026-10-01T10:00:00",
     "content": "# Budget\n\nRent 210 a week. Groceries about $80 a week. Phone $35 a month."},
    {"id": 3, "title": "House", "category": "Home", "created_at": "2026-10-01T10:00:00",
     "content": "# House\n\nThe wifi password is blue-kettle-42. Bins go out on Tuesday night. The landlord's phone is 0412 345 678."},
    {"id": 4, "title": "Mum", "category": "Family", "created_at": "2026-10-01T10:00:00",
     "content": "# Mum\n\nMum's birthday is on 3 March. She wants a silk scarf for her birthday. Dad is bringing the cake. Book the restaurant by 1 March."},
]


def _text(question: str) -> str:
    return (digest.answer(question, NOTES, today=TODAY) or {}).get("text", "")


def test_the_asked_subject_leads_over_a_stronger_date_elsewhere_in_the_note():
    text = _text("when is the mid sem")
    assert text.startswith("The mid sem is on 4 October")
    assert "Liam" not in text and "Also" not in text


def test_an_amount_with_no_sign_answers_how_much():
    assert _text("how much is rent").startswith("Rent 210 a week")


def test_a_gift_ask_leads_with_the_wish_not_the_birthday():
    assert _text("what should I get mum").startswith("Mum wants a silk scarf")
