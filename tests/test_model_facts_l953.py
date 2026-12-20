"""L-chat-953: the model gets worked-out figures, drafting asks lose the notes-only rule, a capped reply ends whole.

Fake transport only: real inference is unverified (CLAUDE.md section 4); the wording a real model gives varies."""

from __future__ import annotations

import json
from datetime import date

from tessellate.ai import librarian, model_facts

TODAY = date(2026, 12, 20)
CARS = {"title": "Cars", "content": "# Cars\n\nThe Mazda 3 costs 14,500. The Corolla costs 16,900."}
BUDGET = {"title": "Budget", "content": "# Budget\n\nCar budget is $15,000 all in."}
JAPAN = {"title": "Japan trip", "content": "# Japan trip\n\nFlying to Tokyo on 3 February with Jess."}


def test_a_date_in_a_note_comes_with_the_days_to_it():
    block = model_facts.worked_out("how many days until the japan trip", [JAPAN], TODAY)
    assert "Wed 3 Feb 2027) is in 45 days" in block, block


def test_a_past_date_says_how_long_ago():
    block = model_facts.worked_out("when", [{"title": "Dentist", "content": "# Dentist\n\nCheck-up was on 8 December 2026."}], TODAY)
    assert "was 12 days ago" in block, block


def test_a_price_is_set_against_the_stated_limit():
    block = model_facts.worked_out("can I afford the corolla", [BUDGET, CARS], TODAY)
    assert "Corolla (Cars): 16,900 is 1,900 over the limit of 15,000" in block and "Mazda 3 (Cars): 14,500 is 500 under" in block, block


def test_amounts_are_added_when_the_question_asks_for_a_total():
    owed = {"title": "Money owed", "content": "# Money owed\n\nTom owes me 50 for the tickets. Sam owes me 25.50 for dinner."}
    assert "add up to 75.5" in model_facts.worked_out("how much am I owed in total", [owed], TODAY)
    assert "add up" not in model_facts.worked_out("who owes me", [owed], TODAY)


def test_no_figure_means_no_block():
    assert model_facts.worked_out("hello", [{"title": "A", "content": "Nothing numeric."}], TODAY) == ""


def test_the_block_reaches_the_prompt_after_the_notes():
    messages = librarian.build_messages("can I afford the corolla", [BUDGET, CARS])
    user = messages[-1]["content"]
    assert "Worked out by the app" in user and user.index("Worked out") > user.index("My notes:") and user.index("Worked out") < user.index("My question:")


def test_a_drafting_ask_drops_the_notes_only_rule():
    system = librarian.build_messages("draft a text to karen saying I can't cover thursday", [JAPAN])[0]["content"]
    assert "never say you cannot find notes" in system and "Use ONLY" not in system
    plain = librarian.build_messages("what did karen say", [JAPAN])[0]["content"]
    assert "never say you cannot find notes" not in plain


def test_a_reply_cut_by_the_cap_ends_at_the_last_full_sentence():
    assert model_facts.whole("Tom owes you 50. Sam owes you 20. Priya o") == "Tom owes you 50. Sam owes you 20."
    assert model_facts.whole("Tom owes you 50.") is None
    assert model_facts.whole("Tomorrow at 9") is None
    assert model_facts.whole("Intro line.\n\n- one\n- two so") is None


def test_the_stream_replaces_a_capped_reply_with_its_whole_sentences(ai_client, fake_ollama):
    fake_ollama.librarian_reply = "Tom owes you 50 for the tickets. Priya is owed 20 for lu"
    fake_ollama.stats = {**fake_ollama.stats, "output_tokens": 4096}
    ai_client.post("/entries", json={"content": "# Money owed\n\nTom owes me 50 for the tickets. I owe Priya 20 for lunch."})
    events = []
    with ai_client.stream("POST", "/chat/stream", json={"question": "tell me everything about the money I owe and am owed", "use_tools": False, "notes_only": False}) as response:
        events = [json.loads(line) for line in response.iter_lines() if line.strip()]
    finals = [e for e in events if e.get("type") == "answer_final"]
    assert finals and finals[-1]["text"] == "Tom owes you 50 for the tickets.", [e for e in events if e.get("type") in ("answer", "answer_final")]


def test_an_uncapped_reply_is_left_alone(ai_client, fake_ollama):
    fake_ollama.librarian_reply = "Tom owes you 50 for the tickets. Priya is owed 20 for lu"
    ai_client.post("/entries", json={"content": "# Money owed\n\nTom owes me 50 for the tickets. I owe Priya 20 for lunch."})
    with ai_client.stream("POST", "/chat/stream", json={"question": "tell me everything about the money I owe and am owed", "use_tools": False}) as response:
        events = [json.loads(line) for line in response.iter_lines() if line.strip()]
    assert not [e for e in events if e.get("type") == "answer_final"]
