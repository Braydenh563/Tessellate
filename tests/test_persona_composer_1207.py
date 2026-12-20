"""Personas without a model (the owner, 2026-12-07): "can the composer generate
sentences and respond based on personas??"

With no model the persona reached only the greeting (L-chat-291): Regenerate as
Coach, or as a custom "Tired Wizard", gave back the same composed answer word
for word. Now a grounded composer answer opens and closes in the persona's
voice, read by `greeting_voice.voice_of` from the prompt's traits (and a custom
persona's own name); the facts between, and every citation, are unchanged.
Atlas, and Personas off, keep the plain answer. Through the real
`/chat/stream`, no model, on a fixed clock.

L-chat-952 moved the closing to the sign-off turn and the opening to one turn in three.
"""

from __future__ import annotations

import json
import re

import pytest

from tessellate.ai import greeting_voice, persona_answer
from tessellate.entry import manager
from tests._clock import SUITE_NOW, pin_clock

NOTE = "# Banana bread\n\nBake the banana bread at 180C for 50 minutes. It needs three ripe bananas."
QUESTION = "how long do I bake the banana bread"

#: The owner's custom personas, each a one-line prompt.
CUSTOM = [
    {"name": "Snarky Overachiever", "prompt": "You are a snarky overachiever who answers with smug confidence."},
    {"name": "Chaotic Good Intern", "prompt": "You are a chaotic good intern, eager to help and a little scattered."},
    {"name": "Overly Dramatic Narrator", "prompt": "You narrate every answer as an overly dramatic epic."},
    {"name": "Tired Wizard", "prompt": "You are a tired old wizard who has seen it all."},
]


@pytest.fixture(autouse=True)
def _scratch(tmp_path, monkeypatch):
    monkeypatch.setenv("TESSELLATE_DATA_DIR", str(tmp_path))
    pin_clock(monkeypatch, SUITE_NOW)


def _seed(client, session) -> int:
    client.put("/preferences", json={"personas": CUSTOM})
    note = manager.create_entry(session, NOTE, category_name="Recipes")
    session.commit()
    return note.id


def _ask(client, persona: str | None = None) -> dict:
    body = {"question": QUESTION, **({"persona": persona} if persona else {})}
    events: dict[str, list] = {}
    with client.stream("POST", "/chat/stream", json=body) as response:
        assert response.status_code == 200
        for line in response.iter_lines():
            if line.strip():
                event = json.loads(line)
                events.setdefault(event["type"], []).append(event)
    events["text"] = "".join(e["delta"] for e in events.get("answer", []))
    return events


def _grounding(events: dict) -> list[tuple]:
    rows = (events.get("grounding") or [{}])[0].get("sentences", [])
    return [(r.get("note_id"), r.get("sentence")) for r in rows]


def test_atlas_answers_plainly_and_the_answer_is_grounded(client, session):
    note = _seed(client, session)
    plain = _ask(client)
    assert "50 minutes" in plain["text"], plain["text"]
    assert {n for n, _ in _grounding(plain)} == {note}
    assert _ask(client, "Atlas")["text"] == plain["text"]


@pytest.mark.parametrize("persona", ["Coach", "Analyst", *(p["name"] for p in CUSTOM)])
def test_a_persona_opens_in_its_voice_around_the_same_facts_and_closes_only_on_a_sign_off(client, session, persona):
    _seed(client, session)
    plain = _ask(client)
    voiced = _ask(client, persona)
    assert voiced["text"] != plain["text"], persona
    assert plain["text"].strip() in voiced["text"], (persona, voiced["text"])
    first, *_, last = [p for p in voiced["text"].split("\n\n") if p.strip()]
    #: The first turn opens; a closing line is for "thanks" and "bye" only (L-chat-952).
    assert first not in plain["text"] and last in plain["text"], voiced["text"]
    assert _grounding(voiced) == _grounding(plain), persona


def test_each_persona_reads_differently(client, session):
    _seed(client, session)
    said = {name: _ask(client, name)["text"] for name in ["Coach", "Analyst", *(p["name"] for p in CUSTOM)]}
    assert len(set(said.values())) == len(said), said


def test_the_custom_personas_take_the_voices_their_words_ask_for():
    voices = {p["name"]: greeting_voice.voice_of(p["prompt"], p["name"]).names for p in CUSTOM}
    assert set(voices["Snarky Overachiever"]) == {"dry", "coach"}, voices
    assert "cheerful" in voices["Chaotic Good Intern"], voices
    assert voices["Overly Dramatic Narrator"][0] == "dramatic", voices
    assert set(voices["Tired Wizard"]) == {"tired", "wizard"}, voices


def test_personas_off_answers_plainly(client, session):
    _seed(client, session)
    plain = _ask(client)
    client.put("/preferences", json={"personas_off": True})
    assert _ask(client, "Tired Wizard")["text"] == plain["text"]


def test_regenerate_says_it_another_way():
    """Ask again (`attempt`) steps to another opening, so a retry is not the same words."""
    voice = greeting_voice.voice_of(CUSTOM[3]["prompt"], CUSTOM[3]["name"])
    said = {persona_answer.dressed("It takes fifty minutes.", voice, f"q:{n}") for n in range(6)}
    assert len(said) > 1, said


def test_a_closing_question_stays_last():
    """An answer that ends on an offer ("Want the steps?") keeps it last: the
    closer goes before it, and the who card's offer test still finds it."""
    voice = greeting_voice.voice_of("A cheerful helper.", "Sunny")
    out = persona_answer.dressed("It takes fifty minutes.\n\nWant the steps?", voice, "s")
    assert out.rstrip().endswith("Want the steps?"), out


def test_a_count_or_who_lead_keeps_its_place():
    """A digest's count ("Five notes ...") and who card read the first paragraph."""
    voice = greeting_voice.voice_of("A cheerful helper.", "Sunny")
    out = persona_answer.dressed("You have five notes about bread.", voice, "s", lead=False)
    assert out.startswith("You have five notes about bread."), out


def test_the_lines_keep_the_copy_rules():
    for table in (persona_answer.OPEN, persona_answer.CLOSE):
        for voice, lines in table.items():
            assert voice != "atlas" and len(lines) >= 3, voice
            for line in lines:
                assert line[0].isupper() and line[-1] in ".?", line
                assert "!" not in line and "\u2014" not in line and "oops" not in line.lower(), line
                assert not re.search(r"\d", line) and len(line.split()) <= 9, line
    from tessellate.ai import greeting_voice_tables as tables

    assert set(persona_answer.OPEN) == set(persona_answer.CLOSE) == set(tables.SLOTS), "every voice opens and closes"
