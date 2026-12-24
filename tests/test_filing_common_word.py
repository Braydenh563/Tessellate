"""One shared everyday word must not file a note at the cap (L-general-596).

Deep audit N-02: on a growing, owner-shaped notebook the words filer put
"Standup: blocked on the API review, ask Sam" in Hobbies at 85% because the
two share "ask". Confidence now rests on how many distinctive words (or a
topic) the note shares with the category, so one common word abstains.
"""

from __future__ import annotations

from tessellate.ai import filing_evidence, lexical_filing
from tessellate.entry import manager

#: (note, the category the person would file it in), arriving one at a time;
#: a wrong or missing filing is put right by hand before the next note.
NOTEBOOK = (
    ("Sprint planning moved to Thursday, bring the roadmap", "Work"),
    ("Client call notes: scope creep on the invoice portal", "Work"),
    ("Quarterly review draft, send to Priya by Friday", "Work"),
    ("Deploy the API fix before the release freeze", "Work"),
    ("Mortgage statement arrived, overpay 200 this month", "Home & Money"),
    ("Council tax bill, pay by direct debit", "Home & Money"),
    ("Electricity meter reading submitted online", "Home & Money"),
    ("Insurance renewal quote for the flat, compare three", "Home & Money"),
    ("Physio exercises: shoulder rotations, 3 sets of 12", "Health & Fitness"),
    ("Ran 5k in 28 minutes, knee felt fine", "Health & Fitness"),
    ("Dentist check-up booked for March", "Health & Fitness"),
    ("Gym session: squats 5x5, deadlifts, rowing", "Health & Fitness"),
    ("Chess opening: Sicilian defence, study the Najdorf", "Hobbies"),
    ("Pottery class, centring the clay on the wheel", "Hobbies"),
    ("Guitar practice: barre chords and the scale pattern", "Hobbies"),
    ("Sketchbook drawing of the harbour, watercolour wash", "Hobbies"),
    ("Linear algebra lecture: eigenvectors and the determinant", "Courses & Study"),
    ("Statistics assignment due next Tuesday, regression exercise", "Courses & Study"),
    ("Read chapter four of the thesis methods textbook", "Courses & Study"),
    ("Exam revision timetable, past papers on calculus", "Courses & Study"),
    ("Ask at the club about the chess league night", "Hobbies"),
    ("Ask the pottery studio for a kiln slot", "Hobbies"),
    ("Reading set for the seminar, essay due Monday", "Courses & Study"),
    ("Lab report due Friday, set the experiment up early", "Courses & Study"),
    ("Pasta with garlic, chilli and lemon, serves two", "Cooking"),
    ("Lemon chicken traybake with potatoes and garlic", "Cooking"),
    ("Sourdough starter feeding schedule, bake the loaf Sunday", "Cooking"),
    ("Lentil soup: onions, carrots, cumin, simmer an hour", "Cooking"),
    ("Flights to Lisbon, hotel near the old town", "Travel"),
    ("Passport renewal for the Japan trip, photos needed", "Travel"),
    ("Packing list: hiking boots, adaptor, rain jacket", "Travel"),
    ("Train tickets to Edinburgh for the weekend", "Travel"),
    ("Mum's birthday dinner, book the table for six", "Family"),
    ("Nephew's school play on Wednesday evening", "Family"),
    ("Call grandad about the garden party", "Family"),
    ("Sister's wedding gift ideas, registry list", "Family"),
    ("Buy oat milk, batteries and light bulbs", "Shopping"),
    ("New running shoes sale, size 10 trainers", "Shopping"),
    ("Order printer ink and a desk lamp online", "Shopping"),
    ("Birthday card and wrapping paper from the shop", "Shopping"),
    ("App idea: a habit tracker with weekly streaks", "Ideas"),
    ("Podcast idea about local history and old maps", "Ideas"),
    ("Story concept: a lighthouse keeper who collects letters", "Ideas"),
    ("Newsletter idea: one small experiment every month", "Ideas"),
    # The audit's notes: each shares one everyday word with a wrong category.
    ("Standup: blocked on the API review, ask Sam", "Work"),
    ("Rent 1,250 due on the 1st", "Home & Money"),
    ("Boiler service booked", "Home & Money"),
    ("Sleep has been bad this week", "Health & Fitness"),
    ("Banana bread", "Cooking"),
    ("Ask the guitar teacher about the metronome", "Hobbies"),
)

CAP = 85


def run_notebook(session) -> list[dict]:
    """File `NOTEBOOK` one note at a time; each is then kept where the person
    puts it. One row per note: what was decided and what was right."""
    rows = []
    for content, truth in NOTEBOOK:
        decision = lexical_filing.decide(session, content)
        got = decision.filed.name if decision.filed else None
        rows.append({"note": content, "truth": truth, "got": got, "confidence": decision.confidence, "why": decision.filed.why if decision.filed else ""})
        manager.create_entry(session, content, category_name=truth)
        session.commit()
    return rows


def tally(rows: list[dict]) -> dict:
    filed = [r for r in rows if r["got"]]
    right = [r for r in filed if r["got"] == r["truth"]]
    wrong = [r for r in filed if r["got"] != r["truth"]]
    return {
        "notes": len(rows), "filed": len(filed), "right": len(right), "wrong": len(wrong),
        "wrong_at_cap": len([r for r in wrong if r["confidence"] >= CAP]),
        "abstained": len(rows) - len(filed),
    }


def _call(session, content):
    decision = lexical_filing.decide(session, content)
    return decision.filed.name if decision.filed else None, decision.confidence


def _seeded(session):
    for content, truth in NOTEBOOK[:-6]:
        manager.create_entry(session, content, category_name=truth)
    session.commit()


def test_one_shared_everyday_word_does_not_file_the_note(session):
    _seeded(session)
    #: Never the category that shares the one word; waiting or the right one.
    for content, right in (
        ("Standup: blocked on the API review, ask Sam", "Work"),
        ("Rent 1,250 due on the 1st", "Home & Money"),
        ("Boiler service booked", "Home & Money"),
    ):
        got, confidence = _call(session, content)
        assert got in (None, right), (content, got, confidence)
    for content in ("Rent 1,250 due on the 1st", "Boiler service booked"):
        call = lexical_filing.filing_call(session, content)
        assert call.category is None and call.why


def test_the_cap_needs_more_than_one_shared_word(session):
    _seeded(session)
    got, confidence = _call(session, "Pottery class and guitar practice, sketchbook drawing")
    assert got == "Hobbies" and confidence >= 75
    got, confidence = _call(session, "Lemon chicken with garlic and lentil soup")
    assert got == "Cooking" and confidence <= filing_evidence.CEILING[3]


def test_the_notebook_run_has_no_wrong_filing_at_the_cap_and_keeps_its_precision(session):
    rows = run_notebook(session)
    t = tally(rows)
    assert t["wrong_at_cap"] == 0, t
    assert t["right"] / t["filed"] >= 0.9, t
    #: Recall is not given away: the right filings it made before still stand.
    assert t["right"] >= 17, t
    assert all(r["confidence"] < CAP for r in rows if r["got"] and r["got"] != r["truth"])


