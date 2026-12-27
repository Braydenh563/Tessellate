"""With no model: yes only from a note that says I did it, no only from one that says I did not; else what the note does
say, naming who (review of 230 questions, w-lifetimes5)."""

from __future__ import annotations

import pytest

from tests.test_composer_frame_1110 import _ask

LOAN = ("Lent Sam Carter £50.", "Sam Carter paid me back the £50.")
GATE = ("Fixed the gate.", "The gate is broken again.")

#: notes, question, what the answer must hold, what it must not.
CASES = [
    (LOAN, "has Sam paid me back the money", ("£50", "paid"), ("None of your notes",)),
    (LOAN, "did Sam pay me back", ("paid you back",), ("None of your notes",)),
    (LOAN[:1], "did Sam pay me back", ("lent Sam Carter £50",), ()),
    (GATE, "did I fix the gate", ("Yes", "broken again"), ("Not yet",)),
    (GATE, "is the gate fixed", ("broken again",), ("Yes,",)),
    (("Mum rang about the weekend.",), "when did I lose my ring", (), ("Mum rang",)),
    (("Lost my keys.", "Found my keys."), "have I lost my keys", ("Found my keys",), ()),
    (("Sam passed his piano exam.", "I failed my piano exam."), "did I pass my piano exam", ("failed",), ("Yes",)),
    (("Sam quit his job.",), "did I quit my job", ("Sam",), ("Yes",)),
    (("Mum broke her wrist.",), "did I break my wrist", ("Mum",), ("Yes",)),
    (("Jess ran a marathon.",), "did I run a marathon", ("Jess",), ("Yes",)),
    (("Priya posted her tax return.",), "did I post my tax return", ("Priya",), ("Yes",)),
    (("Alex painted the fence.",), "did I paint the fence", ("Alex",), ("Yes",)),
    (("Dev sold his guitar.",), "did I sell my guitar", ("Dev",), ("Yes",)),
    (("Tom moved to Glasgow.",), "did I move to Glasgow", ("Tom",), ("Yes",)),
    (("I haven't finished painting the shed.",), "did I finish painting the shed", ("No",), ("Yes",)),
    (("Might quit the choir.",), "did I quit the choir", ("Might quit",), ("Yes",)),
    (("Meant to cancel the gym.",), "did I cancel the gym", ("Meant to",), ("Yes",)),
    (("Cake needs ordering.",), "did I order the cake", ("Cake needs ordering",), ("Yes",)),
    (("The plumber called.",), "did I call the plumber", ("plumber called",), ("Yes",)),
    (("Never finished the report.",), "did I finish the report", ("No, ",), ("Yes",)),
    (("Haven't sent the invoice yet.",), "did I send the invoice", ("No, ",), ("Yes",)),
    (("Thinking of selling the car.",), "did I sell the car", ("Thinking of selling",), ("Yes",)),
]


@pytest.mark.parametrize("notes, question, holds, lacks", CASES, ids=[f"{c[1]}-{len(c[0])}" for c in CASES])
def test_yes_only_from_a_note_that_says_so(client, notes, question, holds, lacks):
    for text in notes:
        made = client.post("/entries", json={"content": text})
        assert made.status_code in (200, 201)
    said = _ask(client, question, [])["text"]
    for part in holds:
        assert part.lower() in said.lower(), said
    for part in lacks:
        assert part.lower() not in said.lower(), said
