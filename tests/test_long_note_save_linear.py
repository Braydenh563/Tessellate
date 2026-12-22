"""Saving a long note costs what its length does (audit 1222 a3: 20 KB took 11.9 s, a 1,300-word edit 18 s in the app).

Work is counted, not timed: Python calls made and characters read for topics, at one length and at twice it. Every
category's name asks the whole note a question, so the notebook here has many."""

from __future__ import annotations

import random
import sys
import time
from datetime import timezone

import pytest

from tessellate.ai import lexical_filing, name_reading, offers, recognise, taxonomy
from tessellate.api.schemas import EntryUpdate
from tessellate.entry import editing, link_offers, manager, timewords
from tests._clock import SUITE_NOW
from tests.fixtures import long_note

CATEGORIES = ("Running Money Work Garden Health Family Travel Recipes Books Films Music House Car Study Friends Ideas "
              "Shopping Fitness Pets Coding").split()
#: Twice the text may cost twice the work and a little over (a longer note has more distinct words to look up).
DOUBLED = 2.5


@pytest.fixture()
def notebook(session):
    for i in range(60):
        manager.create_entry(session, f"{CATEGORIES[i % 20]} log {i}: {long_note.prose(4000)[40 * i:40 * i + 90]}", category_name=CATEGORIES[i % 20])
    session.commit()
    lexical_filing.filing_call(session, "The corpus is read once before anything is counted.")
    return session


def _calls(work) -> int:  # noqa: ANN001
    made = 0

    def count(_frame, event, _arg):  # noqa: ANN001
        nonlocal made
        made += event in ("call", "c_call")

    sys.setprofile(count)
    try:
        work()
    finally:
        sys.setprofile(None)
    return made


SHAPES = {
    "prose": long_note.prose,
    "dates": lambda n: "\n".join(f"{i % 28 + 1} September" for i in range(n // 13)),
    "numbers": lambda n: " ".join(str(i) for i in range(n // 4)),
    "right sums": lambda n: "\n".join(f"{i} + 1 = {i + 1}" for i in range(n // 14)),
    "tasks": lambda n: "\n".join(f"- [ ] Ring supplier {i} about the order" for i in range(n // 40)),
}


@pytest.mark.parametrize("shape", SHAPES)
def test_an_edit_and_its_offers_grow_no_faster_than_the_note(notebook, shape):
    def cost(chars: int) -> tuple[int, int]:
        text = SHAPES[shape](chars)
        entry = manager.create_entry(notebook, "A short note to begin with", category_name="Work")
        entry.filing_state = manager.WORDS_FILED
        notebook.commit()
        offered = _calls(lambda: offers.offers(notebook, text, now=SUITE_NOW, entry_id=entry.id))
        edited = _calls(lambda: editing.update(notebook, entry, EntryUpdate(content=text + " One more line.")))
        return offered, edited

    cost(6000)  # what is built once (the pack's index, the word lists) is not the note's cost
    (offers_one, edit_one), (offers_two, edit_two) = cost(10_000), cost(20_000)
    assert offers_two <= DOUBLED * offers_one, (offers_one, offers_two)
    assert edit_two <= DOUBLED * edit_one, (edit_one, edit_two)


def test_the_note_is_read_for_topics_a_few_times_however_many_words_and_categories(notebook, monkeypatch):
    read = []
    real = taxonomy._hits
    monkeypatch.setattr(taxonomy, "_hits", lambda text, purposes: read.append(len(text)) or real(text, purposes))
    text = long_note.prose(10_000)
    lexical_filing.filing_call(notebook, text)
    #: 3,132 readings of a 5 KB note before.
    assert 0 < sum(read) <= 30 * len(text), (len(read), sum(read) / len(text))


def test_a_name_is_read_from_the_notes_words_as_before():
    said = name_reading.said
    assert said(("running",), ["jogging", "with", "mia"])
    assert not said(("travel",), ["holiday", "fund", "savings"]), "the other words are Money's"
    assert said(("running",), ["runing", "shoes"]) and said(("running",), ["urnning", "shoes"]), "a slip is read"
    assert not said(("warranty",), ["shopping"])


def test_a_long_run_of_figures_is_read_once():
    """60 KB of "1+1+1" held the editor's offers for 30 s: read again from each number, looking for its "="."""
    text = "1+" * 10_000 + "1"
    started = time.process_time()
    assert list(offers._sums(text, [])) == []
    assert list(offers._totals("Total:" + " " * 4000 + "x", [])) == []
    assert time.process_time() - started < 0.5


def test_only_the_offers_the_row_can_show_are_worked_out(session, monkeypatch):
    asked = []
    real = offers._reminder_words
    monkeypatch.setattr(offers, "_reminder_words", lambda text, span: asked.append(1) or real(text, span))
    text = "\n".join(f"Dentist {i} on {i % 28 + 1} September" for i in range(100))
    found = offers.offers(session, text, now=SUITE_NOW)
    assert [o["kind"] for o in found if o["kind"] == "reminder"] == ["reminder"] * 2 == ["reminder"] * len(asked)


def _overlap(a, b) -> bool:  # noqa: ANN001
    return a[0] < b[1] and b[0] < a[1]


def test_spans_are_looked_up_as_the_walks_found_them():
    """The lookups that replaced a walk over every earlier span, against that walk."""
    draw = random.Random(1222)
    for _ in range(300):
        marks = sorted(draw.sample(range(80), 12))
        ranges = list(zip(marks[::2], marks[1::2], strict=True))
        start = draw.randrange(80)
        end = start + draw.randrange(1, 9)
        assert offers._inside(start, end, ranges) == any(s <= start and end <= e for s, e in ranges)
        assert link_offers._inside(ranges, start, end) == any(_overlap((start, end), span) for span in ranges)
        spans = [(s, s + draw.randrange(1, 9), "number", s, "", draw.choice((0, 0, 1))) for s in draw.sample(range(80), 14)]
        taken, _alts = recognise._settle_overlaps(sorted(spans, key=lambda c: c[0] - c[1]))
        walked: list[tuple] = []
        for span in sorted(spans, key=lambda c: c[0] - c[1]):
            if span[5] == 0 and not any(_overlap(span, held) for held in walked):
                walked.append(span)
        assert taken == walked


def test_overlapping_day_words_still_go_to_the_first_and_longest():
    found = timewords.find("the day after tomorrow, then tomorrow at 5pm", SUITE_NOW.astimezone(timezone.utc))
    assert [m.phrase for m in found] == ["the day after tomorrow", "tomorrow at 5pm"]
