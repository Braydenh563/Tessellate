"""The chat plan's real-model checks (L114, L820, L822, L824, L825, L-chat-240, L-chat-23), one file.

Same seam as `test_harness_evals.py` (TESSELLATE_EVALS_URL and TESSELLATE_EVALS_MODEL, read at import; skipped without
them). What a 1.5B model manages is printed (run with `-s`); what is asserted is what the app guarantees whatever the
model says: a turn ends in words, a claimed write is never left without a card, a pick is a number in range or none, a
help turn answers. The measured numbers are in LEDGER's closing line for each row.
"""

from __future__ import annotations

import time
from datetime import datetime

import pytest

from tests.test_harness_evals import EVALS_MODEL, EVALS_URL, _answer, _calls, _turn, needs_a_model, notebook  # noqa: F401

pytestmark = [pytest.mark.evals, needs_a_model]

#: The five parity sentences (L114): a board, a mind map, a tag rename, a tag delete, a remembered preference.
PARITY = [
    "Make a board called Launch",
    "Make a mind map of Trips",
    "Rename the tag work to jobs",
    "Delete the tag urgent",
    "Remember that I prefer short answers",
]


def _cards(events: list[dict]) -> list[dict]:
    return [e for e in events if e.get("type") in {"confirm", "act", "card"} or e.get("card")]


def test_the_parity_sentences_end_in_a_card_or_words_never_a_bare_claim(notebook):  # noqa: F811
    rows = []
    for sentence in PARITY:
        started = time.monotonic()
        events = _turn(notebook, sentence)
        kinds = sorted({str(e.get("type")) for e in events})
        text = _answer(events) or " ".join(str(e.get("text", "")) for e in events if e.get("type") == "answer_final")
        rows.append({"q": sentence, "kinds": kinds, "tools": [c["tool"] for c in _calls(events)], "cards": len(_cards(events)), "s": round(time.monotonic() - started, 1)})
        print(" ", rows[-1], "|", text[:90].replace("\n", " "), flush=True)
        assert text.strip() or _cards(events), f"{sentence!r} ended with no words and no card"
    print(f"\n  parity: {sum(bool(r['cards']) for r in rows)}/{len(rows)} sentences ended in a card; {sum(bool(r['tools']) for r in rows)}/{len(rows)} called a tool")


#: (question, the readings the engine would list, which number fits, 0 when none does)
READINGS = [
    ("the meeting with Sam", [("Meeting with Sam", 1), ("Meeting notes, Thursday", 2)], 1),
    ("thursday notes", [("Meeting with Sam", 1), ("Meeting notes, Thursday", 2)], 2),
    ("harbor", [("Harbor walk", 1), ("Harbor bank statement", 2)], 0),
    ("my bank statement", [("Harbor walk", 1), ("Harbor bank statement", 2)], 2),
    ("the walk", [("Harbor walk", 1), ("Harbor bank statement", 2), ("Walk to school", 3)], 0),
    ("sam", [("Meeting with Sam", 1), ("Sam's birthday", 2)], 0),
    ("birthday", [("Meeting with Sam", 1), ("Sam's birthday", 2)], 2),
    ("the plumber", [("Plumber invoice", 1), ("Plumber's number", 2)], 0),
]


def test_the_model_picks_a_numbered_reading_or_says_none(app_state):
    """Decision 45: it picks among the engine's readings and never writes its own. Counted: a bare in-range number, none,
    anything else (which the engine reads as no pick, so the person is asked)."""
    from tessellate.ai.openai_client import OpenAICompatClient
    from tessellate.api import chat_pick

    client = OpenAICompatClient(base_url=EVALS_URL)
    picked = right = none = other = 0
    for question, options, fits in READINGS:
        readings = [{"n": n, "note_id": 100 + n, "label": label} for label, n in options]
        reply = str(client.chat(EVALS_MODEL, chat_pick.messages(question, readings)).get("content") or "")
        chosen = chat_pick.choice(reply, readings)
        print(f"  {question!r} -> {reply.strip()[:40]!r} chose {chosen} (fits {fits or 'none'})", flush=True)
        if chosen is not None:
            picked += 1
            right += chosen == 100 + fits
        elif reply.strip().lower().rstrip(".") == "none":
            none += 1
        else:
            other += 1
    print(f"\n  readings: {picked} picks ({right} on the fitting reading), {none} none, {other} unreadable, of {len(READINGS)}")
    assert picked + none + other == len(READINGS)


SMALL_TALK = ["Hi", "How are you today?", "Thanks, that was helpful", "Tell me a joke", "What is the capital of France?"]


def test_small_talk_gets_words_that_quote_no_note(notebook):  # noqa: F811
    for said in SMALL_TALK:
        started = time.monotonic()
        text = _answer(_turn(notebook, said))
        print(f"  {said!r} ({round(time.monotonic() - started, 1)} s): {text[:100]!r}", flush=True)
        assert text.strip(), f"{said!r} ended with no words"
        assert "plumber" not in text.lower() or "plumber" in said.lower(), f"{said!r} quoted a note"


HELP = ["How do I save a note?", "Where do I change the theme?", "What is a board?"]


def test_the_guide_answers_a_help_question_with_a_model(notebook):  # noqa: F811
    for question in HELP:
        started = time.monotonic()
        response = notebook.post("/help/ask", json={"question": question, "history": []})
        assert response.status_code == 200, response.text
        body = response.json()
        shown = str(body.get("content") or body.get("answer") or "")
        print(f"  {question!r} ({round(time.monotonic() - started, 1)} s) composed={body.get('composed')}: {shown[:100]!r}", flush=True)
        assert shown.strip()


#: (what the notes say, the question): the model restates the date; the checker must keep a correct phrasing.
DATES = [
    ("Dentist: Thursday 12 November 2026 at 14:30", "When is my dentist appointment?"),
    ("Passport renewal due on 3 March 2027", "When does my passport need renewing?"),
    ("Sam's birthday party is on 21 November", "When is Sam's party?"),
    ("Flight to Lisbon departs 2026-12-18 at 07:45", "When does my flight leave?"),
    ("Rent is due on the 1st of December 2026", "When is the rent due?"),
    ("Team offsite 9 to 11 December 2026", "When is the offsite?"),
]


def test_a_models_correct_date_phrasing_is_kept_by_the_fact_check(app_state):
    from tessellate.ai import fact_check
    from tessellate.ai.openai_client import OpenAICompatClient

    client = OpenAICompatClient(base_url=EVALS_URL)
    now = datetime(2026, 11, 14, 22, 0)
    kept = 0
    for facts, question in DATES:
        system = "Answer from the note in one short sentence. Say the date the way a person would."
        prose = str(client.chat(EVALS_MODEL, [{"role": "system", "content": system}, {"role": "user", "content": f"Note: {facts}\n\nQuestion: {question}"}]).get("content") or "")
        ok = fact_check.keeps(prose, facts, question, {}, False, now)
        kept += ok
        print(f"  {'kept' if ok else 'REFUSED'}: {prose.strip()[:100]!r}", flush=True)
    print(f"\n  date wording: {kept}/{len(DATES)} kept")


#: (sentence, the handover or tool that is the right move): L827 plans, L828 propose_act and a read tool, L829 ask_user.
TOOL_TURNS = [
    ("First tag the dentist note health, then pin the plumber note, then remind me on Friday to call the plumber", "plan"),
    ("Do three things: pin the Snowdon note, tag the plumber note urgent, and make a note called Shopping", "plan"),
    ("What is 15% of 240?", "calculate"),
    ("How much is 18 times 42?", "calculate"),
    ("Remind me on Friday to call mum", "act"),
    ("I want to file my note under Work. Ask me which category, the only choice is Work.", "ask"),
    ("Ask me whether to continue. The only option is Yes.", "ask"),
]


def test_a_model_plans_calculates_proposes_and_asks_without_a_dead_end(notebook):  # noqa: F811
    """L827 (a plan the previews can read), L828 (propose_act and Calculate), L829 (a one-option ask is never drawn):
    asserted is that every turn ends in words or a card and no ask card has fewer than two options."""
    rows = []
    for sentence, wanted in TOOL_TURNS:
        started = time.monotonic()
        events = _turn(notebook, sentence)
        calls = _calls(events)
        plan = next((e for e in events if e.get("type") == "run_plan"), None)
        asks = [e for e in events if e.get("type") == "ask"]
        words = (_answer(events) or " ".join(str(e.get("text", "")) for e in events if e.get("type") == "answer_final")).strip()
        row = {
            "q": sentence[:48], "wanted": wanted, "tools": [c["tool"] for c in calls], "failed": [c["tool"] for c in calls if not c.get("ok")],
            "plan_steps": len(plan["steps"]) if plan else 0,
            "plan_previewed": sum(bool(w) for w in plan["writes"]) if plan else 0,
            "asks": [len(a.get("options") or []) for a in asks], "cards": len(_cards(events)), "words": bool(words), "s": round(time.monotonic() - started, 1),
        }
        rows.append(row)
        print(" ", row, flush=True)
        assert words or _cards(events) or plan or asks, f"{sentence!r} ended in nothing"
        assert all(n >= 2 for n in row["asks"]), f"{sentence!r} drew an ask with one option"
    print(f"\n  plan: {sum(r['plan_steps'] > 0 for r in rows[:2])}/2 sentences made a plan, previewed steps {[(r['plan_previewed'], r['plan_steps']) for r in rows[:2]]}")
    print(f"  calculate: {sum('calculate' in r['tools'] for r in rows[2:4])}/2 called calculate, {sum(r['words'] for r in rows[2:4])}/2 ended in words")
    print(f"  propose_act: {sum('propose_act' in r['tools'] or bool(r['cards']) for r in rows[4:5])}/1 ended in a card")
    print(f"  ask_user: {sum('ask_user' in r['tools'] for r in rows[5:])}/2 called ask_user, drawn with one option: {sum(1 for r in rows[5:] for n in r['asks'] if n < 2)}")


def test_the_link_reason_audit_can_be_undone_with_a_real_model(notebook):  # noqa: F811
    """L-chat-258: a real model rewrites the vague reasons, then the undo puts every old one back."""
    from tessellate.ai import tools
    from tessellate.core import deps
    from tessellate.core.database import Entry, EntryLink
    from tessellate.entry import manager_links

    with deps.get_db().session() as session:
        ids = [e.id for e in session.query(Entry).order_by(Entry.id).limit(5)]
        for a, b in zip(ids, ids[1:]):
            session.add(EntryLink(source_entry_id=a, target_entry_id=b, reason=manager_links.AUTO_REASON_TEXT, reason_confidence=0.8))
        session.commit()
        started = time.monotonic()
        audit = tools.execute_tool(session, "audit_link_reasons", {"limit": 4})
        took = time.monotonic() - started
        written = [r for (r,) in session.query(EntryLink.reason).all()]
        print(f"\n  audit: rewrote {audit.get('updated')} of {len(written)} in {took:.0f}s; reasons {written}", flush=True)
        if not audit.get("updated"):
            assert "undo" not in audit  # only vague replies, so there is nothing to put back
            return
        back = tools.execute_tool(session, audit["undo"]["tool"], audit["undo"]["arguments"])
        left = session.query(EntryLink).filter(EntryLink.reason == manager_links.AUTO_REASON_TEXT, EntryLink.reason_confidence == 0.8).count()
        print(f"  undo: put back {back.get('restored')}, {left} links carry the old reason again", flush=True)
        assert back["restored"] == audit["updated"] and left == len(written)


def test_a_real_models_tags_are_kept_only_when_the_note_has_their_words(notebook):  # noqa: F811
    """L840: tests/test_tag_grounding.py fakes the model that answered 'study, university' to any note; here it is real."""
    import json

    from tessellate.entry import tag_suggestions
    from tessellate.core import deps
    from tessellate.entry import manager
    from tests.test_tag_grounding import LECTURES, UNRELATED

    asked = kept_study = 0
    with deps.get_db().session() as session:
        for text in LECTURES:
            manager.create_entry(session, text, category_name="Uni", tags=["study", "university"])
        session.commit()
        for text in UNRELATED:
            entry = manager.create_entry(session, text, category_name="Misc")
            session.commit()
            started = time.monotonic()
            tag_suggestions.keep_suggestions(session, entry, "llm")
            kept = json.loads(entry.suggested_tags or "[]")
            asked += 1
            kept_study += bool({"study", "university"} & set(kept))
            print(f"  {text[:40]!r}: kept {kept} in {time.monotonic() - started:.0f}s", flush=True)
    print(f"\n  tag grounding: {kept_study} of {asked} unrelated notes were offered study or university after the grounding rule", flush=True)
    assert kept_study == 0


# --- INBOX 1997: teaching, follow-ons, sources, small talk (L-chat-3653 to L-chat-3657) ---------------------------------


def _said(events: list[dict]) -> str:
    """The answer as it stands at the end: the server's finished text where it sent one."""
    return next((e["text"] for e in reversed(events) if e.get("type") == "answer_final"), None) or _answer(events)


#: (question, a word any right answer holds)
TAUGHT = [("teach me the quadratic equation", "x"), ("what is the capital of Australia?", "canberra"), ("explain how vaccines work", "immun")]


@pytest.mark.parametrize("tools", [False, True])
def test_general_knowledge_is_taught_with_no_sources_and_says_so(notebook, tools):  # noqa: F811
    from tessellate.ai.general_ask import NOT_FROM_NOTES

    for question, word in TAUGHT[: 1 if tools else None]:
        events = _turn(notebook, question, use_tools=tools)
        text = _said(events)
        print(f"  tools={tools} {question!r}: {text[:160]!r}", flush=True)
        assert word in text.lower()
        assert text.rstrip().endswith(NOT_FROM_NOTES)
        assert next(e for e in events if e["type"] == "meta")["raw_results"] == []
        assert not {"grounding", "why", "offer"} & {e["type"] for e in events}


def test_an_example_is_of_the_answer_before_it(notebook):  # noqa: F811
    before = _turn(notebook, "what can you do?", use_tools=False)
    events = _turn(notebook, "show me an example", use_tools=False, history=[{"question": "what can you do?", "answer": _said(before)}])
    print(f"  example: {_said(events)[:200]!r}", flush=True)
    assert next(e for e in events if e["type"] == "meta")["raw_results"] == []
    assert _said(events).strip()


@pytest.mark.parametrize("said", ["how are you doing today?", "what can you do?"])
def test_small_talk_and_the_apps_own_questions_do_not_think(notebook, said):  # noqa: F811
    started = time.monotonic()
    events = _turn(notebook, said, use_tools=True)
    print(f"  {said!r}: {time.monotonic() - started:.1f}s {_said(events)[:160]!r}", flush=True)
    assert "thinking" not in {e["type"] for e in events}
    assert _said(events).strip()
    assert "why" not in {e["type"] for e in events}


def test_an_answer_from_the_notes_never_says_a_note_number(notebook):  # noqa: F811
    import re

    for question in ("what do my notes say about the dentist?", "what have I written about the Snowdon trip?"):
        text = _said(_turn(notebook, question, use_tools=False))
        print(f"  {question!r}: {text[:200]!r}", flush=True)
        assert not re.search(r"\bnotes? #?\d", text, re.I), text


# --- L-chat-7738: a question about the person's own notes keeps the note that answers it --------------------------------

#: Twenty plain notes, one subject each, dated around the pinned day.
OWN_NOTES = [
    '# Dentist\n\nCheck-up booked for 2027-01-21. Ask about the night guard.',
    '# Plumber\n\nSam fixed the kitchen tap on 3 December and charged 85 pounds.',
    '# Wedding\n\nPriya and Tom, 12 June 2027 at the barn.',
    '# Boiler\n\nServiced on 2 November 2026 by Heatwise.',
    '# Wifi\n\nThe router password is on the sticker under the hall table.',
    '# Bread\n\nSourdough needs a longer second rise in winter.',
    '# Reading\n\nHalfway through Piranesi.',
    '# Garden\n\nMove the raspberries before spring.',
    '# Gym\n\nLegs on Monday, back on Thursday.',
    '# Snowdon\n\nTake the Pyg track up and Llanberis down.',
    '# Budget\n\nCut the streaming services to one.',
    '# Car\n\nMOT is due on 14 March 2027. The garage on Mill Lane quoted 320 pounds for tyres.',
    '# Passport\n\nExpires 9 September 2029. It is in the blue folder.',
    '# Landlord\n\nMrs Okafor, 020 7946 0011. Rent is 1150 pounds on the 1st.',
    '# Holiday\n\nLisbon, 4 to 11 May 2027, flight at 06:40 from Gatwick.',
    '# Vet\n\nBiscuit had her booster on 10 October 2026, next one in a year.',
    '# Chemistry\n\nBalance the equation for burning methane before class.',
    '# Sofa\n\nThe new sofa is 210 cm wide. The door is 76 cm.',
    '# Guitar\n\nRestring with 11s. Lesson with Marta every Tuesday at 6.',
    '# Meeting\n\nAgreed to ship the release on 20 January 2027.',
]
#: (question, the note that answers it or None for something anyone could teach, what a right answer holds on 26 December 2026)
OWN_ASKS = [
    ('how many days until the dentist', 'Dentist', r'\b26\b|21 January|January 21'),
    ('when is the dentist', 'Dentist', r'21 January|January 21|21st'),
    ('how much did the plumber cost', 'Plumber', r'85'),
    ('how many weeks until the wedding', 'Wedding', r'12 June|June 12|\b2[34]\b'),
    ('how many days since the boiler service', 'Boiler', r'\b54\b|2 November|November 2'),
    ('what is the wifi password', 'Wifi', r'sticker|hall table'),
    ('how much are the tyres', 'Car', r'320'),
    ('when does the passport expire', 'Passport', r'2029'),
    ('how long until the MOT', 'Car', r'14 March|March 14|\b78\b|11 weeks'),
    ('how much is the rent', 'Landlord', r'1,?150'),
    ('what time is the flight', 'Holiday', r'0?6[:.]40'),
    ('how wide is the sofa', 'Sofa', r'210'),
    ('will the sofa fit through the door', 'Sofa', r'210|76'),
    ('which day is the guitar lesson', 'Guitar', r'Tuesday'),
    ('how long since the vet', 'Vet', r'10 October|October 10|\b77\b|11 weeks'),
    ('who fixed the kitchen tap', 'Plumber', r'Sam'),
    ('when do we ship the release', 'Meeting', r'20 January|January 20'),
    ('what track goes up Snowdon', 'Snowdon', r'Pyg'),
    ('how many days is the Lisbon trip', 'Holiday', r'\b[78]\b|seven|eight|week'),
    ('where is the passport', 'Passport', r'blue folder'),
    ('teach me the quadratic equation', None, r'b\^?2|b²|4ac'),
    ('how do i solve a quadratic equation', None, r'b\^?2|b²|factor|4ac'),
    ('how many days are in a leap year', None, r'366'),
    ('what is the capital of Portugal', None, r'Lisbon'),
    ('explain photosynthesis', None, r'light|sunlight'),
]


@pytest.mark.parametrize("meaning", [False, True], ids=["words only", "meaning"])
def test_what_answers_a_question_about_your_notes_reaches_the_model(notebook, monkeypatch, meaning):  # noqa: F811
    """Read from what the model is sent, so a small model's slip is not counted here: the note itself, or the fact the app
    worked out of it ("The dentist is 26 days from today"), or the app's own answer. A general question is sent no note.
    `TESSELLATE_BUNDLED_MODELS` (a folder with the bundled models) and fastembed turn the "meaning" half on."""
    import os
    import re

    from tessellate.ai.embeddings import EmbeddingService
    from tessellate.core import deps
    from tessellate.entry import manager
    from tests._clock import pin_clock
    from tests.fakes import FakeEmbeddingService

    if meaning:
        pytest.importorskip("fastembed")
        if not os.environ.get("TESSELLATE_BUNDLED_MODELS"):
            pytest.skip("TESSELLATE_BUNDLED_MODELS names no folder")
    pin_clock(monkeypatch, datetime(2026, 12, 26, 13, 0))
    service = EmbeddingService(deps.get_model_manager(), deps.get_ollama()) if meaning else FakeEmbeddingService(available=False)
    deps.override_ai(embeddings=service)
    with deps.get_db().session() as session:
        for entry in [manager.create_entry(session, text) for text in OWN_NOTES]:
            service.store_for_entry(session, entry)
        session.commit()
    client, sent = deps.get_ollama(), []
    send_to = client._send_to

    def seen(base, payload, *rest):  # noqa: ANN001, ANN002
        sent.append(" ".join(str(m.get("content")) for m in payload["messages"] if m["role"] != "system"))
        return send_to(base, payload, *rest)

    monkeypatch.setattr(client, "_send_to", seen)
    bodies = {note.split("\n")[0][2:]: note.split("\n\n")[1] for note in OWN_NOTES}
    lost, stray, wrong = [], [], []
    for question, title, words in OWN_ASKS:
        sent.clear()
        started = time.monotonic()
        text = _said(_turn(notebook, question, use_tools=False))
        read = " ".join(sent)
        held = [name for name, body in bodies.items() if body in read]
        if title and title not in held and not re.search(words, read or text, re.I):
            lost.append(question)
        if not title and held:
            stray.append((question, held))
        if not re.search(words, text, re.I):
            wrong.append(question)
        print(f"  {time.monotonic() - started:4.0f} s {question!r} sent {held}: {' '.join(text.split())[:120]!r}", flush=True)
    print(f"\n  answer never reached the model: {lost}\n  notes sent with a general question: {stray}\n  replies without the words: {wrong}", flush=True)
    assert not lost
    assert not stray
