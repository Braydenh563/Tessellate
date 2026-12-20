"""L-chat-980: the misses left on the 200-question set, taken a class at a time.

Each test seeds the set's forty notes, asks a few questions of one class (the set's own misses and
others of the same shape it does not hold) at the set's fixed clock, model off, and scores each answer
with the set's own rule (`tests/_ask_set.right`).
"""

from __future__ import annotations

from tests import _ask_set
from tests._clock import pin_clock


def _asked(client, session, monkeypatch, lines: list[str]) -> list[str]:
    """The questions in `lines` (the set's `kind: question | want` form) whose answers miss."""
    pin_clock(monkeypatch, _ask_set.NOW)
    from tessellate.entry import manager

    for note in _ask_set.NOTES:
        manager.create_entry(session, note)
    session.commit()
    saved = _ask_set.QUESTIONS
    monkeypatch.setattr(_ask_set, "QUESTIONS", lines)
    try:
        rows = _ask_set.questions()
    finally:
        monkeypatch.setattr(_ask_set, "QUESTIONS", saved)
    missed, history = [], []
    for row in rows:
        if not row["follows"]:
            history = []
        got = _ask_set._ask(client, row["ask"], history[-4:])  # noqa: SLF001
        history.append({"question": row["ask"], "answer": got["text"], **({"frame": got["frame"]} if got["frame"] else {})})
        if not _ask_set.right(row, got["text"]):
            missed.append(f"{row['ask']} -> {_ask_set.lead(got['text'])[:140]}")
    return missed


COMPARE = [
    "yesno: is netflix more than spotify | ^yes",
    "yesno: is spotify more than netflix | ^no",
    "yesno: is icloud cheaper than spotify | ^yes",
    "compare: what is my cheapest subscription | ^iCloud",
    "compare: which is my most expensive subscription | Netflix",
    #: A goal is not one of the runs: "Goal is 25 minutes" is never the fastest.
    "compare: which was my faster run | ^26 | Goal",
    "compare: what was my slowest run | ^27 | Goal",
]


def test_a_comparison_leads_with_the_figure_that_wins(client, session, monkeypatch):
    missed = _asked(client, session, monkeypatch, COMPARE)
    assert not missed, "\n".join(missed)


def test_a_comparison_is_judged_only_on_figures_of_one_kind(session):
    """A weekly price is not set against a monthly one, and a class with one figure has nothing to beat."""
    from tessellate.ai import ask_compare, composer
    from tessellate.entry import manager

    for note in ("# Rent\n\nRent is 320 a week.", "# Phone plan\n\nPhone plan is 45 a month.", "# Gym\n\nGym membership is 18 a week."):
        manager.create_entry(session, note)
    session.commit()
    words = composer._words  # noqa: SLF001
    assert ask_compare.said(session, "is my rent more than my phone plan", _ask_set.NOW, words) is None
    assert ask_compare.said(session, "is my rent more than the gym", _ask_set.NOW, words)[0].startswith("Yes, 320 against 18")
    assert ask_compare.said(session, "what is my cheapest phone plan", _ask_set.NOW, words) is None
    assert ask_compare.read("which is cheaper, the mazda or the corolla") is None


NONE = [
    "when: when is tom's birthday | !none",
    "where: where is my umbrella | !none",
    "amount: how much is my electricity bill | !none",
    "who: who is my dentist's receptionist | !none",
    "who: who is my landlord's plumber | !none",
    "what: what is the gym door code | !none",
    "what: when is the stat1070 final | !none",
    "when: when is wei's birthday | !none",
    "what: what is the wifi username | !none",
    #: The same shapes with a note behind them are still answered.
    "when: when is mum's birthday | 9 March",
    "what: what is the bike lock code | 4821",
    "where: where is the router | hallway cupboard",
    "what: what is on my groceries list | milk",
    #: A sum, a doing or a reminder is another reader's, never "your notes don't say".
    "amount: what is 17 * 23 | 391",
    "what: what is dad's flight number | QF128",
    "what: what is the laptop serial number | C02XK1",
]


def test_a_question_no_note_answers_says_so_and_quotes_nothing(client, session, monkeypatch):
    missed = _asked(client, session, monkeypatch, NONE)
    assert not missed, "\n".join(missed)

