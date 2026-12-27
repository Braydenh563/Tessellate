"""Asks the no-model answer misread, and right answers it spoiled with a closing line (audit 1222).

One notebook, asked in the words the audit used. Each answer must come from the note that holds it, say the value
asked for, and end there. Fixed clock.
"""

from __future__ import annotations

import json
import re
from datetime import datetime, timedelta

import pytest

from tessellate.ai import ask_claim, ask_focus, composer_digest, composer_digest_lines, composer_digest_members, composer_jokes, composer_small, composer_suggest
from tessellate.entry import manager
from tests._clock import pin_clock

NOW = datetime(2026, 12, 22, 12, 0)

#: (content, days before NOW, category or "").
NOTES = [
    ("Recipe: tomato soup\n\nRoast the tomatoes first, add a little smoked paprika. Simmer 25 minutes, then blend. Serves 4.", 40, "Cooking"),
    ("Kitchen tiles shortlist: zellige in sage $92, metro in white $28, terracotta $61 a square metre", 30, "Home"),
    ("Payments provider\n\nWe chose Stripe because the fees are lower and the test tooling is better. Adyen was the other option.", 60, "Work"),
    ("Decision: Postgres over Mongo\n\nWe need joins and the team knows SQL.", 35, "Work"),
    ("Harbor launch plan #harbor\n\nLaunch is on 14 January. Three gates before then: security review, load test, copy sign-off.", 9, "Work"),
    ("Harbor budget check: spent $31,200 of $84,000 so far #harbor", 6, "Work"),
    ("Standup 21 Dec\n\nShipped the export fix. Sam is on the Harbor login page. Waiting on Priya for the new icons", 1, "Work"),
    ("The harbor wall walk takes an hour at low tide", 12, "Outdoors"),
    ("Packing list\n\nFor Lisbon: passport, sun cream, walking shoes, adapter, light jacket", 15, "Travel"),
    ("Japan trip\n\n3 to 17 April. Budget $6,000 for two. Stay near Gion for four nights, then Tokyo.", 22, "Travel"),
    ("Blood pressure 128/82", 50, "Health"),
    ("Blood pressure 122/79", 8, "Health"),
    ("Subscriptions\n\nNetflix 10.99, Spotify 11.99, Audible 7.99 a month", 28, "Money"),
    ("Useful phrases\n\nPortuguese: obrigado is thank you, por favor is please, bom dia is good morning.", 18, "Travel"),
    ("Running plan\n\nPeak week is 68 km. Taper starts three weeks out.", 20, "Health"),
    ("Knife care\n\nWhetstone at 15 degrees, ten strokes a side", 26, "Home"),
    ("Reading list\n\n- A Pattern Language\n- Ways of Seeing\n- Thinking in Systems", 21, "Books"),
    ("Pricing page: done, one free tier and one paid", 5, "Work"),
    ("Coffee\n\nNo caffeine after 2pm, it ruins your sleep", 16, "Health"),
    ("The oak board needs oiling every month or it cracks", 33, ""),
]


@pytest.fixture
def ask(client, session, monkeypatch):
    pin_clock(monkeypatch, NOW)

    def go(question: str, notes: list = NOTES) -> str:
        for content, days, category in notes:
            at = NOW - timedelta(days=days)
            entry = manager.create_entry(session, content, dates=False, commit=False, tags=re.findall(r"#(\w+)", content),
                                         **({"category_name": category} if category else {}))
            entry.created_at = at
            manager.record_dates(session, entry, now=at)
        session.commit()
        text = ""
        with client.stream("POST", "/chat/stream", json={"question": question}) as response:
            for line in response.iter_lines():
                if line.strip() and (event := json.loads(line))["type"] == "answer":
                    text += event["delta"]
        return text

    return go


#: question -> (what the answer says, what it must not say).
ANSWERS = [
    # a price inside one note
    ("which tiles are the most expensive", ["Zellige in sage, $92"], []),
    ("which tiles are the cheapest?", ["Metro in white, $28"], []),
    ("which subscription costs most?", ["Spotify, 11.99"], []),
    ("how much will the tiles cost if I pick zellige", ["$92"], ["$28 for"]),
    # a count held by a sentence, a stay held by its dates
    ("how many people does the soup feed?", ["Serves 4"], []),
    ("how many nights in Japan", ["14 nights"], ["four nights in"]),
    ("is my blood pressure going down?", ["Yes, from 128/82 to 122/79"], []),
    # decisions, notes with no category
    ("what decisions have I made?", ["Postgres over Mongo", "Stripe"], ["no decisions"]),
    ("which notes have no category?", ["oak board"], ["soup", "Harbor"]),
    # find, look up and say are not a board search or a thank you
    ("find the note about the oak board", ["oak board"], ["no board", "boards"]),
    ("find my note on blood pressure", ["Blood pressure 122/79"], []),
    ("how do you say thank you in Portuguese?", ["obrigado"], ["Glad to help"]),
    # right answers, with nothing after them that doubts them
    ("what is my peak week distance", ["68 km"], ["distance”", "No note", "not say"]),
    ("what happens if I drink coffee late?", ["it ruins your sleep. From"], ["do not say what would happen"]),
    ("how long does the soup simmer?", ["Simmer 25 minutes"], ["November"]),
    ("is the pricing page done?", ["Yes", "Pricing page"], []),
    # words, names and lists as the note writes them
    ("how many notes mention harbor", ["4 notes that mention harbor"], []),
    ("how many notes mention the oak board", ["1 note that mentions oak board"], []),
    ("What do I need to pack", ["for Lisbon", "sun cream"], ["lisbon", "gates"]),
    ("what's on my reading list?", ["- A Pattern Language\n- Ways of Seeing\n- Thinking in Systems"], ["Also"]),
    ("tell me about harbor", ["$31,200 of $84,000"], ["gap of $53"]),
]


@pytest.mark.parametrize(("question", "says", "never"), ANSWERS, ids=[a[0] for a in ANSWERS])
def test_the_answer_is_the_one_asked_for(ask, question, says, never):
    text = ask(question)
    assert all(s in text for s in says) and not any(s in text for s in never), text


def test_one_flashcard_is_counted_as_one(ask):
    text = ask("make flashcards from Useful phrases")
    assert "1 flashcards" not in text and re.search(r"\b[Oo]ne (?:flash)?card\b", text), text


def test_a_table_of_reminders_has_the_day_each_is_due(ask, client, session):
    manager.create_entry(session, "Garden\n\nCut back the lavender.")
    session.commit()
    for text, due in (("Pay the rent", "2027-01-01T09:00:00Z"), ("Water the houseplants", "2026-12-23T18:00:00Z")):
        made = client.post("/reminders", json={"text": text, "due_at": due})
        assert made.status_code < 300, made.text
    #: The name is a link that opens the reminder (L-chat-7400); the words are what is read here.
    said = re.sub(r"\[\*\*(.+?)\*\*\]\([^)]*\)", r"\1", ask("make a table of my reminders", []))
    assert "| Reminder | Due |" in said and "| Pay the rent | Friday 1 January 2027 at 9am |" in said, said


# --- the guards: near asks that must keep the reading they had ---------------------------

KEPT = [
    ("thank you so much", [], ["obrigado", "note about", "no board"]),
    ("how many notes are tagged harbor", ["2 notes tagged harbor"], []),
    # ^ in the figures of the Statistics page's ask box since 2026-12-22, which gives Chat its counts (owner)
    ("what if I move to Lisbon", ["Your notes do not say what would happen."], []),
]


@pytest.mark.parametrize(("question", "says", "never"), KEPT, ids=[a[0] for a in KEPT])
def test_a_near_ask_keeps_its_answer(ask, question, says, never):
    text = ask(question)
    assert all(s in text for s in says) and not any(s in text for s in never), text


def _words(text: str) -> list[str]:
    small = {"is", "the", "a", "are", "was"}
    return [w for w in re.findall(r"[a-z]+", text.lower()) if w not in small]


@pytest.mark.parametrize(("line", "verdict"), [
    ("Pricing page: done, one free tier and one paid", True),
    ("The pricing page is done", True),
    ("The pricing page is not done", False),
    ("When the pricing page is done, tell Sam", None),
    ("The pricing page is almost done", None),
    ("The pricing page needs to be done by Friday", None),
    ("The pricing page is nearly all done", None),
])
def test_a_state_is_confirmed_only_by_a_line_that_gives_it(line, verdict):
    claim = ask_claim.read("is the pricing page done?", NOW, _words)
    assert ask_claim._verdict(_words, claim, line, (), NOW) is verdict


@pytest.mark.parametrize(("body", "gap"), [
    ("Budget $84,000, spent $31,200", ", a gap of $52,800 between them"),
    ("Budget $60, spent $45", ", a gap of $15 between them"),
    ("Rent $1,200 a month and food $80 a week", ""),
])
def test_a_gap_reads_a_price_with_its_comma(body, gap):
    assert composer_digest_lines._price_gap(body) == gap


def test_no_closing_line_doubts_an_answer_read_from_several_notes(monkeypatch):
    token = composer_digest_members._VIEWS.set([object(), object()])
    monkeypatch.setattr(composer_digest_members, "_scored_members", lambda *_: [1])
    try:
        assert composer_digest_members.only_one_line("what do I know about golf") == ""
    finally:
        composer_digest_members._VIEWS.reset(token)


def test_a_vague_ask_is_not_echoed_back():
    said = {composer_suggest.reply("do smth cool", [], seed=str(n))["text"] for n in range(40)}
    assert len(said) > 1 and not any("Cool how" in s for s in said), said


@pytest.mark.parametrize(("text", "said"), [("iCloud is 4.50", "iCloud is 4.50"), ("eBay fees", "eBay fees"), ("spotify", "Spotify"), ("a tent", "A tent"), ("", "")])
def test_a_name_that_starts_small_on_purpose_keeps_it_at_the_head_of_an_answer(text, said):
    assert ask_focus.opening(text) == said


@pytest.mark.parametrize(("body", "label"), [
    ("Why did the scarecrow win an award? He was outstanding in his field.", "Joke"),
    ("What is the difference between a stock and a flow? A stock is what has built up.", ""),
])
def test_a_study_question_is_not_labelled_a_joke(body, label):
    [view] = composer_small._views([{"id": 1, "source_id": 1, "title": "Kept", "content": f"# Kept\n\n{body}", "tags": []}])
    assert composer_jokes.context_facts(view)[0].label == label


def test_the_only_review_of_its_kind_is_still_said_with_several_notes_read():
    texts = ["# Dune Part Two\n\nWatched Dune Part Two, 7/10. Loved: the sound. Didn't: the middle dragged.", "# Gym\n\nLeg day on Monday.", "# Groceries\n\nBuy milk."]
    notes = [{"id": i, "source_id": i, "title": t[2:].split("\n")[0], "content": t, "tags": ["film"] if i == 0 else [], "category": "Notes",
              "created_at": "2026-12-12T09:00:00", "updated_at": "2026-12-12T09:00:00"} for i, t in enumerate(texts)]
    said = composer_digest.answer("what did I think of Dune?", notes, today=NOW.date())["text"]
    assert "It's your only film review so far." in said and "Of the notes I read" not in said, said
