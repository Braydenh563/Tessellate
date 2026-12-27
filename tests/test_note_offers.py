"""The note editor's offers (CHAT_PLAN section 2, the note editor row):
dates become reminder offers, sums are checked, `[[links]]` are suggested
from the names other notes open with, and the filing suggestion comes with
its reason; never on quoted words; at most five. `ai/offers.py`,
`POST /read/offers`, `frontend/js/quickadd.js`."""

from __future__ import annotations

import json
import subprocess
from datetime import datetime, timezone
from pathlib import Path

from tessellate.ai import offers
from tessellate.core.database import Category, Entry, Reminder

ROOT = Path(__file__).resolve().parents[1]
NOW = datetime(2026, 10, 10, 14, 0, tzinfo=timezone.utc)


def _kinds(found):
    return [o["kind"] for o in found]


def test_a_day_in_the_text_is_a_reminder_offer(session):
    found = offers.offers(session, "Call the plumber on Friday at 3pm about the boiler.", now=NOW)
    assert _kinds(found) == ["reminder"]
    offer = found[0]
    assert offer["value"]["due_at"] == "2026-10-16T15:00+00:00"
    assert offer["value"]["text"] == "Call the plumber about the boiler"
    assert offer["label"].startswith("Remind me Friday 16 October 2026")


def test_a_day_with_no_time_says_so_and_a_past_day_is_no_offer(session):
    found = offers.offers(session, "Dentist next tuesday. Met Ana yesterday.", now=NOW)
    assert _kinds(found) == ["reminder"]
    assert found[0]["value"]["due_at"] == "2026-10-13T09:00+00:00"
    assert "no time was said" in found[0]["reason"]


def test_quoted_words_are_never_offered_on(session):
    text = 'He said "see you on friday at 9", and `12 + 1 = 14` is code.\n> remind me monday\n'
    assert offers.offers(session, text, now=NOW) == []


def test_a_wrong_sum_is_caught_and_a_right_one_left(session):
    found = offers.offers(session, "Shopping: 12 + 7 = 21 and 3 * 4 = 12 and 10 / 4 =", now=NOW)
    sums = [o for o in found if o["kind"] == "sum"]
    assert [o["reason"] for o in sums] == ["12 + 7 is 19, not 21", "10 / 4 is 2.5"]
    assert sums[0]["said"] == "21" and sums[0]["value"]["replace"] == "19"


def test_a_total_under_a_column_of_amounts_is_checked(session):
    """OPEN 1100: a "Total:" line under amounts, not only a sum written with =."""
    text = "Shopping\n\nMilk £3.50\nBread £1.20\nEggs £2\n**Total:** £7.20\n"
    sums = [o for o in offers.offers(session, text, now=NOW) if o["kind"] == "sum"]
    assert [o["reason"] for o in sums] == ["the 3 amounts above add up to 6.70, not 7.20"]
    assert text[sums[0]["start"] : sums[0]["end"]] == "7.20" and sums[0]["value"]["replace"] == "6.70"
    right = "Rent 1200\nFood 300\nTotal: 1500\n"
    assert not [o for o in offers.offers(session, right, now=NOW) if o["kind"] == "sum"]
    one = "Rent 1200\nTotal: 1400\n"
    assert not [o for o in offers.offers(session, one, now=NOW) if o["kind"] == "sum"]
    fenced = "```\na 1\nb 2\nTotal: 9\n```\n"
    assert not [o for o in offers.offers(session, fenced, now=NOW) if o["kind"] == "sum"]


def test_a_name_another_note_opens_with_is_a_link_offer(session):
    session.add(Entry(content="Harbor House\nThe boat shed by the water."))
    session.commit()
    found = offers.offers(session, "Lunch at Harbor House with the crew", now=NOW)
    links = [o for o in found if o["kind"] == "link"]
    assert links and links[0]["value"]["replace"] == "[[Harbor House]]"
    already = offers.offers(session, "Lunch at [[Harbor House]] with the crew", now=NOW)
    assert not [o for o in already if o["kind"] == "link"]


def test_the_filing_offer_carries_its_reason(session):
    cat = Category(name="Fitness")
    session.add(cat)
    session.flush()
    for text in ("Squat 5x5 at 100kg then deadlift", "Deadlift and squat day, felt strong", "Squat form notes and deadlift cues"):
        session.add(Entry(content=text, category_id=cat.id))
    session.commit()
    found = offers.offers(session, "Squat and deadlift session this morning, new best", now=NOW)
    filing = [o for o in found if o["kind"] == "filing"]
    assert filing and filing[0]["value"]["category"] == "Fitness" and filing[0]["reason"]
    assert not [o for o in offers.offers(session, "Squat and deadlift session this morning, new best", now=NOW,
                                         category="Fitness") if o["kind"] == "filing"]


def test_a_note_the_person_filed_is_offered_no_other_category(session):
    """Audit 2026-12-22 (b1): editing "Support backlog triage" in Work offered Travel, for "close" and "open"."""
    from tessellate.entry import manager

    for text in ("Squat 5x5 at 100kg then deadlift", "Deadlift and squat day, felt strong", "Squat form notes and deadlift cues"):
        manager.create_entry(session, text, category_name="Fitness")
    text = "Squat and deadlift session this morning, new best"
    chosen = manager.create_entry(session, text, category_name="Diary")
    chosen.user_filed = True
    guessed = manager.create_entry(session, text, category_name="Diary")
    guessed.user_filed = False
    session.commit()

    def offered(entry):
        return [o["value"]["category"] for o in offers.offers(session, text, now=NOW, entry_id=entry.id, category="Diary") if o["kind"] == "filing"]

    assert offered(chosen) == []
    assert offered(guessed) == ["Fitness"], "a category the app guessed may still be put right"


def test_never_more_than_five(session):
    text = "Mon 9am a. Tue 9am b. Wed 9am c. 1+1=3. 2+2=5. 3+3=7."
    assert len(offers.offers(session, text, now=NOW)) <= offers.LIMIT


def test_the_route_serves_the_offers(client):
    token = client.post("/auth/setup", json={"password": "first-pass"}).json()["token"]
    headers = {"X-Auth-Token": token}
    got = client.post("/read/offers", json={"content": "2 + 2 = 5", "now": "2026-10-10T14:00:00+00:00"}, headers=headers)
    assert got.status_code == 200
    assert got.json()["offers"][0]["kind"] == "sum"
    locked = client.post("/read/offers", json={"content": "x"})
    assert locked.status_code == 401


def test_the_editor_asks_through_the_route_and_reads_nothing_itself():
    js = (ROOT / "frontend/js/quickadd.js").read_text(encoding="utf-8")
    assert '"/read/offers"' in js
    assert "entry-content" in js


def test_a_sum_alone_on_its_line_is_offered_its_answer_without_an_equals_sign(session):
    """L577: "12 + 30" written alone, no "=". A range, a date or a sum in prose is left."""
    for text, label, after in (("12 + 30\n", "12 + 30 = 42", "12 + 30 = 42\n"), ("- 4.5 * 3 ?\n", "4.5 * 3 = 13.5", "- 4.5 * 3 = 13.5 ?\n"), ("Shopping\n10 / 4", "10 / 4 = 2.5", "Shopping\n10 / 4 = 2.5")):
        sums = [o for o in offers.offers(session, text, now=NOW) if o["kind"] == "sum"]
        assert [o["label"] for o in sums] == [label], (text, sums)
        assert text[: sums[0]["start"]] + sums[0]["value"]["replace"] + text[sums[0]["end"] :] == after
    for text in ("It takes 3-4 days", "Booked for 2026-11-12", "I paid 12 + 30 pounds for it", "12 +30", "5 - 3 days"):
        assert not [o for o in offers.offers(session, text, now=NOW) if o["kind"] == "sum"], text


def test_a_total_line_with_no_amount_is_offered_the_column_sum(session):
    text = "Milk £3.50\nBread £1.20\nEggs £2\nTotal:"
    sums = [o for o in offers.offers(session, text, now=NOW) if o["kind"] == "sum"]
    assert [o["reason"] for o in sums] == ["the 3 amounts above add up to 6.70"], sums
    assert text[: sums[0]["start"]] + sums[0]["value"]["replace"] == text + " 6.70"
    one = "Rent 1200\nTotal:"
    assert not [o for o in offers.offers(session, one, now=NOW) if o["kind"] == "sum"]


def test_an_equals_with_no_answer_gets_it_on_the_same_line_not_after_the_blank_lines(session):
    """L574 (measured on the Edit form): "12 + 30 =" then a blank line took the
    answer on the line below, because the span ran on through the whitespace."""
    for text, after in (
        ("12 + 30 =\n\nNext.", "12 + 30 = 42\n\nNext."),
        ("12 + 30 =", "12 + 30 = 42"),
        ("12 + 30 = \nNext.", "12 + 30 = 42 \nNext."),
    ):
        sums = [o for o in offers.offers(session, text, now=NOW) if o["kind"] == "sum"]
        assert len(sums) == 1, (text, sums)
        assert text[: sums[0]["start"]] + sums[0]["value"]["replace"] + text[sums[0]["end"] :] == after, text


def test_a_long_note_sends_a_window_under_the_route_cap_never_the_whole_note():
    """L-general-466: the editor posted the whole note per pause and /read/offers refused over 100,000."""
    import shutil

    import pytest

    if not shutil.which("node"):
        pytest.skip("needs node")
    js = (ROOT / "frontend/js/quickadd.js").read_text(encoding="utf-8")
    start = js.index("const NOTE_OFFER_WINDOW")
    body = js[start : js.index("\n  }\n", start) + 4]
    script = body + """
const text = "a".repeat(100) + "NEEDLE" + "b".repeat(424000);
const at = (n) => noteOfferWindow({ selectionStart: n }, text);
console.log(JSON.stringify({ short: noteOfferWindow({ selectionStart: 3 }, "hi"), head: at(100).length, caret: at(100).includes("NEEDLE"), tail: at(text.length).length, mid: at(200000).length }));
"""
    out = json.loads(subprocess.run(["node", "-e", script], capture_output=True, text=True, timeout=30, check=True).stdout)
    assert out == {"short": "hi", "head": 20000, "caret": True, "tail": 20000, "mid": 20000}
    assert out["mid"] < 100_000  # OffersBody.content max_length
    assert "content: noteOfferWindow(state.field, text)" in js


def test_a_reminder_the_note_has_is_not_offered_again(session):
    """Opened to be edited, a note with its reminder set offered the same one once more, and a press made a twin."""
    note = Entry(content="Optician on 14 October at 2pm")
    session.add(note)
    session.flush()
    session.add(Reminder(text="Optician", due_at=datetime(2026, 10, 14, 14, 0, tzinfo=timezone.utc), entry_id=note.id))
    session.flush()
    assert offers.offers(session, note.content, now=NOW, entry_id=note.id) == []
    moved = offers.offers(session, "Optician on 15 October at 2pm", now=NOW, entry_id=note.id)
    assert [o["value"]["due_at"] for o in moved] == ["2026-10-15T14:00+00:00"]
    assert _kinds(offers.offers(session, note.content, now=NOW)) == ["reminder"]


def test_a_reminder_made_before_the_save_joins_the_note(client):
    """Blind test, 2026-12-27: made from the chip and then saved, it named no note, so moving the note's day left it behind."""
    source = (ROOT / "frontend/js/quickadd.js").read_text(encoding="utf-8")
    rings = source[source.index("  const noteRings = {"):]
    rings = rings[: rings.index("\n  };") + 5]
    script = f"""
      {rings}
      const made = (making, line) => noteRings.made.push({{ making, line }});
      made(Promise.resolve({{ id: 4 }}), "Dentist on 6 January");
      made(Promise.reject(new Error("no")), "Dentist on 6 January");
      //: Made, then the box emptied and another note typed, the same day word in it: not that note's.
      made(Promise.resolve({{ id: 5 }}), "Call mum on 6 January");
      noteRings.ids("Dentist on 6 January").then((ids) => console.log(JSON.stringify(ids)));
    """
    done = subprocess.run(["node", "-e", script], capture_output=True, text=True, timeout=20)
    assert json.loads(done.stdout) == [4], done.stderr
    save = (ROOT / "frontend/js/capture-save.js").read_text(encoding="utf-8")
    assert save.count("await captureCarries(payload, content)") == save.count('await apiJson("/entries", { method: "POST"') == 2

    def ring(**more):
        return client.post("/reminders", json={"text": "Dentist", "due_at": "2027-01-06T16:00:00", **more}).json()["id"]

    other = client.post("/entries", json={"content": "Another note"}).json()["id"]
    mine, theirs = ring(), ring(entry_id=other)
    note = client.post("/entries", json={"content": "Dentist on 6 January 2027 at 4pm", "reminder_ids": [mine, theirs, 9999]}).json()["id"]
    assert client.get(f"/reminders/{mine}").json()["entry_id"] == note
    #: One that already has its note keeps it, and one that is gone is passed over.
    assert client.get(f"/reminders/{theirs}").json()["entry_id"] == other
