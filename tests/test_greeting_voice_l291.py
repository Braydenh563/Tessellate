"""Persona greetings with no model (L-chat-291): the banner follows each persona's
prompt text, not its name, from per-voice tables and the day's facts."""

from __future__ import annotations

from datetime import datetime, timedelta, timezone

import pytest

from tessellate.ai import address
from tessellate.ai import greeting_compose as gc
from tessellate.ai import greeting_voice as gv
from tessellate.ai import greeting_voice_tables as tables
from tessellate.ai import librarian

ZONE = timezone(timedelta(hours=8))
FACTS = gc.NotebookFacts(total=30, today=2, this_week=9, days_since_last=0, streak=4)
PIRATE = "You are a pirate captain who reads the notes like sea charts and answers in short sailor talk."
FORMAL = "Always reply in a formal, professional register. Be polite and precise about every note."
NO_CUES = "Speak plainly, know these notes well and keep every answer short."


def _lines(prompt: str, persona: str = "", facts=FACTS) -> set[str]:
    voice = gv.voice_of(prompt, persona)
    return {gv.compose(datetime(2026, 11, day, hour, 5, tzinfo=ZONE), facts, voice)[0] for day in range(1, 29) for hour in range(24)}


def _pool(voice: str) -> set[str]:
    """A table voice's lines as the banner says them: a whole sentence, its final mark taken off."""
    return {gv._marked(p)[0] for s in tables.SLOTS[voice].values() for p in s}


def _builtin(name: str) -> str:
    return next(p["prompt"] for p in librarian.BUILTIN_PERSONAS if p["name"] == name)


def test_every_builtin_persona_has_its_own_voice():
    voices = {p["name"]: gv.voice_of(p["prompt"], p["name"]).names for p in librarian.BUILTIN_PERSONAS}
    assert voices == {"Atlas": ("atlas",), "Coach": ("coach",), "Analyst": ("analyst",)}, voices
    seen = {name: _lines(_builtin(name), name) for name in voices}
    for name, lines in seen.items():
        assert len(lines) >= 12, (name, lines)
    names = list(seen)
    for i, a in enumerate(names):
        for b in names[i + 1:]:
            assert seen[a] != seen[b] and len(seen[a] & seen[b]) < min(len(seen[a]), len(seen[b])) / 2, (a, b)


def test_every_table_voice_has_every_slot_and_its_own_lines():
    for name, slots in tables.SLOTS.items():
        assert set(slots) == {slot for _end, slot in gc.SLOTS}, name
        assert all(len(lines) >= 3 for lines in slots.values()), name
    assert set(tables.BUILTIN_VOICE.values()) <= set(tables.SLOTS) | {"atlas"}


def test_custom_prompts_pirate_formal_and_none_each_differ_and_never_quote_the_prompt():
    pirate, formal, plain = (_lines(p, n) for p, n in ((PIRATE, "Pirate"), (FORMAL, "Butler"), (NO_CUES, "Brief")))
    assert gv.voice_of(PIRATE, "Pirate").names == ("pirate",)
    assert gv.voice_of(FORMAL, "Butler").names[0] == "formal"
    assert gv.voice_of(NO_CUES, "Brief").names[0] in tables.BUILTIN_VOICE.values()
    assert pirate != formal != plain and pirate != plain
    assert any("matey" in line or "Ahoy" in line for line in pirate) and not any("matey" in line for line in formal | plain)
    for prompt, lines in ((PIRATE, pirate), (FORMAL, formal), (NO_CUES, plain)):
        words = prompt.lower().split()
        grams = {" ".join(words[i:i + 3]) for i in range(len(words) - 2)}
        assert not any(g in line.lower() for line in lines for g in grams), prompt


def test_no_cue_takes_the_nearest_built_in_and_a_coach_like_prompt_is_coached():
    assert gv.voice_of("You motivate me and celebrate my progress.", "Mine").names == ("coach",)
    assert gv.voice_of("Extract numbers and patterns.", "Mine").names == ("analyst",)
    assert gv.voice_of(NO_CUES, "Mine").names == ("atlas",)


def test_tone_words_pick_and_two_cues_blend():
    assert gv.voice_of("Be cheerful.", "x").names == ("cheerful",)
    assert gv.voice_of("Dry, deadpan humour.", "x").names == ("dry",)
    assert gv.voice_of("Sound tired and sleepy.", "x").names == ("tired",)
    blend = gv.voice_of("A cheerful pirate.", "x").names
    assert set(blend) == {"cheerful", "pirate"}
    lines = _lines("A cheerful pirate.", "x")
    assert lines & _pool("pirate") and lines & _pool("cheerful")


def test_the_name_placeholder_asks_for_the_users_name():
    assert gv.voice_of("Greet {name} like a pirate.", "x").names_you
    assert not gv.voice_of(PIRATE, "x").names_you


def test_a_custom_persona_speaks_its_own_name_and_a_built_in_does_not():
    assert "This is Pirate, and you are welcome here" in _lines(PIRATE, "Pirate")
    assert not any(line.endswith(", and you are welcome here") for line in _lines(_builtin("Coach"), "Coach"))
    assert not any(line.endswith(", and you are welcome here") for line in _lines(PIRATE, "<script>x</script>"))


def test_personas_off_is_atlas():
    assert gv.voice_of(None, "Pirate") == gv.Voice()


def test_regenerate_steps_through_the_days_frames_with_no_repeat():
    voice = gv.voice_of(PIRATE, "Pirate")
    now = datetime(2026, 11, 10, 9, 5, tzinfo=ZONE)
    steps = [gv.compose(now, FACTS, voice, n) for n in range(6)]
    assert all(steps[i] != steps[i + 1] for i in range(5)) and len(set(steps)) == 6
    assert gv.compose(now, FACTS, voice, 3) == steps[3]
    assert gv.compose(now, FACTS, voice, 0) == gv.compose(now, FACTS, voice)


def test_the_headline_greets_and_never_counts():
    """L-chat-302 (the owner 2026-12-06, "that is not a welcome message"): the
    headline read "Open goals: 2, Brayden." when a fact frame came up. Every
    voice, every hour of a month, with a busy notebook: a welcome, no number,
    no "Label: value" report. The counts are the sub line's (dashboard.js)."""
    busy = gc.NotebookFacts(total=30, today=5, this_week=12, days_since_last=6, streak=9, recent_category="University")
    prompts = [PIRATE, "", "You are a precise analyst of numbers.", "Formal and polite.", "Dry and sarcastic.", "Cheerful coach."]
    for prompt in prompts:
        for line in _lines(prompt, "", busy):
            assert not any(c.isdigit() for c in line) and ":" not in line, (prompt, line)
    voice = gv.voice_of(PIRATE, "Pirate")
    assert voice.names == ("pirate",)


def test_every_line_is_short_plain_and_sentence_case_copy():
    every = [p for s in tables.SLOTS.values() for lines in s.values() for p in lines]
    every += [p for lines in tables.ANY.values() for p in lines]
    for line in every:
        assert len(line) <= 56 and len(line.split()) <= 9, line
        assert "!" not in line and "\u2014" not in line and "oops" not in line.lower(), line
        assert line[0].isupper() or line[0] == "{", line


@pytest.fixture
def no_model(monkeypatch):
    from tessellate.api import routes_insights

    monkeypatch.setattr(routes_insights.backend_hint, "running", lambda _ollama: False)


def test_route_speaks_as_the_banner_persona_and_regenerate_rotates(ai_client, no_model):
    ai_client.put("/preferences", json={"personas": [{"name": "Pirate", "prompt": PIRATE}], "dashboard_persona": "Pirate"})
    ai_client.post("/entries", json={"content": "a note about gardens"})  # an empty notebook has its own line (L-chat-792)
    pool = _pool("pirate") | {gv._marked(p)[0] for p in tables.ANY["pirate"]} | {"This is Pirate, and you are welcome here"}
    seen = []
    for n in range(4):
        body = ai_client.get(f"/insights/greeting?block=morning&rotate={n}").json()
        assert body["source"] == "composed"
        assert body["greeting"] in pool, body  # L-chat-302: a welcome, never a count
        seen.append(body["greeting"])
    assert len(set(seen)) == 4, seen
    assert ai_client.get("/insights/greeting?block=morning&rotate=-1").status_code == 422


def test_route_name_placeholder_forces_the_name(ai_client, no_model):
    ai_client.put("/preferences", json={"personas": [{"name": "Named", "prompt": "Greet {name} warmly."}], "dashboard_persona": "Named", "display_name": "Sam"})
    ai_client.post("/entries", json={"content": "a note about gardens"})
    for rotate in range(6):
        body = ai_client.get(f"/insights/greeting?block=morning&rotate={rotate}").json()
        #: Asked for by `{name}`: taken wherever the sentence reads with it, never on a question (L-chat-1102).
        assert body["append_name"] is (body["punctuation"] != "?") or not address.name_fits(body["greeting"]), body
        assert not (body["append_name"] and body["punctuation"] == "?"), body


def test_route_with_personas_off_uses_atlas(ai_client, no_model):
    ai_client.put("/preferences", json={"personas": [{"name": "Pirate", "prompt": PIRATE}], "dashboard_persona": "Pirate", "personas_off": True})
    body = ai_client.get("/insights/greeting?block=morning").json()
    assert body["greeting"] not in {p for s in tables.SLOTS["pirate"].values() for p in s}
