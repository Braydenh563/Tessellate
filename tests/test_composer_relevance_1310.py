"""INBOX 1310 (the owner, 2026-10-19): with no model, "What have I saved
about hobbies?" listed every note with no frame of reference: how related
each shown record is, why it was shown, how the shown notes link; and the
grammar and the date words were rough ("One weeks on, by 27 July, **Gym
Routine Overview**. Go to the gym ...")."""

from __future__ import annotations

import json

import pytest
import re
from datetime import date, datetime

from tessellate.ai import composer_digest, composer_frame
from tessellate.ai import composer_digest_sentences
from tessellate.entry import manager
from tests._app_js import with_pieces
from tests import _js_scope
from tests._framed_path import framed_path  # noqa: F401
from tests._app_js import frontend_text

pytestmark = pytest.mark.usefixtures("framed_path")

TODAY = date(2026, 10, 19)

HOBBIES = [
    ("Hobbies: thinking of buying the Logitech G Pro gaming mouse, it is $129 right now", "Hobbies", ["gaming", "shopping"], "2026-07-20T18:00:00"),
    ("Gym Routine Overview\nPull: rows, pull-ups\nPush: bench, dips\nLegs: squats, lunges\nRest Day\nPull: deadlifts\nPush: overhead press\nRest Day", "Hobbies", ["gym", "fitness"], "2026-07-27T09:00:00"),
    ("Go to the gym at 9pm on Tuesday, legs day", "Hobbies", ["gym", "fitness"], "2026-08-03T12:00:00"),
    ("League of Legends: my mains are Ahri and Jinx, playing ranked with Sam", "Hobbies", ["gaming"], "2026-08-09T20:00:00"),
    ("Movie review: Dune Part Two was stunning, the sound design was huge", "Hobbies", ["movies"], "2026-08-30T21:00:00"),
    ("Pokemon image: my favourite Charizard card scan", "Hobbies", ["pokemon", "gaming"], "2026-09-14T15:00:00"),
    ("Golf practice after work, hit a bucket of balls at the range", "Hobbies", ["golf"], "2026-10-12T17:00:00"),
    ("Study notes: biology cell structure, mitochondria and ribosomes", "Study", ["biology"], "2026-10-05T10:00:00"),
    ("A joke: why did the scarecrow win an award? He was outstanding in his field", "Fun", ["jokes"], "2026-09-20T10:00:00"),
    ("Pickup lines: are you a parking ticket? Because you have fine written all over you", "Fun", ["pickup lines"], "2026-09-21T10:00:00"),
]


def _ask(client, question: str) -> dict:
    events: dict[str, list] = {}
    with client.stream("POST", "/chat/stream", json={"question": question, "answer_from": "notes", "notes_only": True, "use_tools": False}) as response:
        assert response.status_code == 200
        for line in response.iter_lines():
            if line.strip():
                event = json.loads(line)
                events.setdefault(event["type"], []).append(event)
    events["text"] = "".join(e["delta"] for e in events.get("answer", []))
    return events


def _seed(session) -> list[int]:
    ids = []
    for content, category, tags, when in HOBBIES:
        entry = manager.create_entry(session, content, category, tags)
        entry.created_at = datetime.fromisoformat(when)
        ids.append(entry.id)
    session.commit()
    return ids


def _notes(links: dict[int, list[int]] | None = None, score: dict[int, float] | None = None) -> list[dict]:
    out = []
    for n, (content, category, tags, when) in enumerate(HOBBIES, start=1):
        info = {"type": "semantic", "score": (score or {}).get(n, 0.7)}
        out.append({"id": n, "content": content, "category": category, "tags": tags, "created_at": when,
                    "match_info": info, "linked_to": (links or {}).get(n, [])})
    return out


def _hobbies(notes: list[dict] | None = None) -> str:
    #: The owner's search: the seven hobbies notes matched (and cited).
    notes = (notes or _notes())[:7]
    return composer_digest.answer("What have I saved about hobbies?", notes, today=TODAY)["text"]


def test_the_answer_groups_its_notes_by_theme_and_says_why_each_group_answers():
    text = _hobbies()
    paragraphs = text.split("\n\n")
    #: Found by its tag, not its frame: the frames vary group to group (INBOX 1512).
    gym = next(i for i, p in enumerate(paragraphs) if "gym notes" in p.lower() and "#gym" in p)
    gaming = next(i for i, p in enumerate(paragraphs) if "gaming notes" in p.lower() and "#gaming" in p)
    #: The category's own loose notes are headed by a line and told below, never named twice (INBOX 1665 f);
    #: the line is a sentence since L-chat-490 ("Two more notes touch on hobbies:", not "More from hobbies.").
    loose = next(i for i, p in enumerate(paragraphs) if p.startswith("More from") or "loosely" in p.lower() or " more note" in p.lower())
    #: Equal scores: the bigger theme first; the loose notes last.
    assert gaming < gym < loose, text
    #: Each group's line says why it answers: what joins it, and its notes.
    assert "#gym" in paragraphs[gym] and "Gym Routine Overview" in paragraphs[gym], paragraphs[gym]
    assert "movie review" in " ".join(paragraphs[loose:]).lower() and "golf" in " ".join(paragraphs[loose:]).lower(), text
    #: The gym notes are told together, under their line, not by date order.
    legs = next(i for i, p in enumerate(paragraphs) if "9pm on Tuesday, legs" in p)
    assert gym < legs < loose, text


def test_a_link_between_two_shown_notes_is_said_in_one_line():
    text = _hobbies(_notes(links={4: [6], 6: [4]}))
    assert re.search(r"you linked (?:your|the) League of Legends .* to (?:your|the) Pokemon image", text, re.I) or "linked" in text.lower(), text
    groups = composer_frame.themes(_notes(links={5: [7]})[:7])
    joined = next(g for g in groups if 5 in g.ids)
    assert 7 in joined.ids and "linked" in joined.joined_by, joined


def test_the_closest_group_leads_when_scores_differ():
    text = _hobbies(_notes(score={1: 0.5, 2: 0.82, 3: 0.8, 4: 0.5, 5: 0.3, 6: 0.5, 7: 0.31}))
    first = next(p for p in text.split("\n\n")[1:])
    assert "closest" in first.lower() and "gym" in first.lower(), text


def test_each_record_carries_a_reason_in_words():
    notes = _notes(links={2: [3], 3: [2]})
    why = composer_frame.reasons("What have I saved about hobbies?", notes)
    assert set(why) == {str(n["id"]) for n in notes}
    assert all(w and w[0].isupper() and not w.endswith(".") for w in why.values()), why
    assert "by meaning" in why["1"] and "hobbies" in why["1"], why["1"]
    assert "Gym Routine Overview" in why["3"] and "linked" in why["3"].lower(), why["3"]
    assert "#gaming" in why["6"], why["6"]
    keyword = composer_frame.reasons("hobbies", [{"id": 9, "content": "Golf", "category": "Hobbies", "tags": [], "match_info": {"type": "keyword", "terms": ["hobbies"]}}])
    assert "Hobbies" in keyword["9"] or "hobbies" in keyword["9"], keyword
    linked = composer_frame.reasons("x", [{"id": 1, "content": "Gym Routine Overview", "tags": []}, {"id": 2, "content": "Legs", "tags": [], "match_info": {"type": "connected", "reason": "same plan"}, "linked_to": [1]}])
    assert "Gym Routine Overview" in linked["2"], linked


def test_the_owners_grammar_and_dates(monkeypatch):
    text = _hobbies()
    plain = re.sub(r"\*\*", "", text)
    assert "One weeks" not in plain and "one weeks" not in plain, plain
    assert "gym Routine" not in plain and "league of Legends" not in plain, plain
    #: A title is said as what was saved, never dropped in as a fragment.
    assert not re.search(r", Gym Routine Overview\.", plain), plain
    #: A sentence of its own since its day is not said (INBOX 1441).
    assert re.search(r"\b[Yy]ou saved your Gym Routine Overview", plain), plain
    #: A repeated schedule is said as its shape, each day once.
    assert "a Pull, Push, Legs split with rest days" in plain, plain
    assert "Pull, Push, Legs, Rest Day, Pull" not in plain and "Your pull note" not in plain.lower(), plain
    #: A label that only repeats the category is not a note's name.
    assert "hobbies note" not in plain.lower() and "note your" not in plain.lower(), plain
    assert re.search(r"\b[Yy]ou were thinking of buying", plain), plain
    #: Time openers vary. This is the question INBOX 1441 was raised on (the
    #: owner, 2026-10-29: "I dont like how it refers to dates"): not about
    #: time, so no day is said, the recent one included.
    openers = re.findall(r"(?:^|\n\n)((?:A|An|About|After|Two|Three|One)[^,]*?(?:later|on|after \w+ \w+)),", plain)
    assert len(openers) == len(set(o.split()[-1] for o in openers)), openers
    assert "12 October" not in plain and "A week ago" not in plain, plain
    assert "stunning, and the sound design was huge" in plain, plain


def test_gap_words_agree():
    assert composer_digest_sentences._gap(10) == "a week"
    assert all("one weeks" not in composer_digest_sentences._gap(d) for d in range(1, 400))


def test_the_route_sends_a_reason_on_every_matching_record(ai_client, session):
    _seed(session)
    events = _ask(ai_client, "What have I saved about hobbies?")
    meta = events["meta"][0]
    shown = [r["id"] for r in meta["raw_results"]]
    assert shown, meta
    for i in shown:
        assert (meta["match_info"].get(str(i)) or {}).get("why"), (i, meta["match_info"])


def test_a_group_names_a_repeated_note_once():
    notes = _notes()[:7] + [dict(_notes()[3], id=11)]
    line = composer_frame.group_line(next(g for g in composer_frame.groups(notes) if 11 in g.ids), notes, "hobbies")
    assert line.count("League of Legends") == 1, line


def test_the_records_card_draws_the_reason_on_the_why_this_result_line():
    """The card's reason is the Notes search's "why this result" line (the
    `.entry-why` recipe), drawn by the lazy reply kit when the answer is
    final; boot JS sits at its cap. Measured with Playwright at 1440 and 390,
    light and dark (scratchpad why1310.js): every card's line inside it,
    none clipped."""
    kit = _js_scope.unwrapped(frontend_text("reply-kit.js"))
    assert "if (opts.match_info) replyRecordCards($(\"raw-results\"), null, opts.match_info);" in kit
    body = kit.split("function replyRecordCards(", 1)[1].split("\n}\n", 1)[0]
    #: INBOX 1735 moved the intent: the reason is one plain secondary line
    #: (`.record-why`), not a chip on the `.entry-why` recipe.
    assert '"record-why"' in body and ".why" in body and "chip(" not in body
    assert "finishReply(answerBox, { composed: answerMeta?.composed, match_info: answerMeta?.match_info });" in with_pieces("capture-ask.js")


def test_two_notes_linked_both_ways_list_each_other_once(session):
    """Reviewer finding on PR 193: A to B and B to A gave linked_to [B, B]."""
    from tessellate.api.chat_pool import _frame_matches
    from tessellate.core.database import EntryLink

    a = manager.create_entry(session, "Gym Routine Overview", tags=["gym"])
    b = manager.create_entry(session, "Legs on Tuesday", tags=["gym"])
    session.add_all([EntryLink(source_entry_id=a.id, target_entry_id=b.id), EntryLink(source_entry_id=b.id, target_entry_id=a.id)])
    session.commit()
    notes = [{"id": a.id, "content": a.content, "tags": ["gym"]}, {"id": b.id, "content": b.content, "tags": ["gym"]}]
    _frame_matches(session, "gym", notes, {}, "notes")
    assert notes[0]["linked_to"] == [b.id] and notes[1]["linked_to"] == [a.id]


@pytest.mark.parametrize(
    ("question", "topic"),
    [
        ("else say university", "university"),
        ("what else do I say about university", "university"),
        ("can you also find anything more about my hobbies", "hobbies"),
        ("how much have I saved for the gym", "gym"),
    ],
)
def test_1735_filler_words_do_not_leak_into_the_reason_subject(question, topic):
    from tessellate.ai.composer_frame import topic_words

    assert topic_words(question) == topic


def test_1735_a_filler_word_is_not_the_word_a_note_has():
    info = {"type": "keyword", "terms": ["say", "university"]}
    note = {"id": 1, "content": "# Open day", "category": "Courses", "match_info": info}
    assert composer_frame.reasons("else say university", [note])["1"] == "Has the word “university”"
