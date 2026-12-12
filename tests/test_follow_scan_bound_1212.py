"""Source text: deep audit 1212 harness row 8 (L-chat-514). The wait before
the model is asked grew with history: every question re-read every earlier
turn in full, twice. An earlier turn is read once per question, and only its
head."""

from datetime import datetime

from tessellate.ai import reading

NOW = datetime(2026, 12, 12, 10, 0)


def test_earlier_turns_are_read_once_and_only_their_head(monkeypatch):
    seen: list[int] = []
    real = reading._read

    def counting(text, **kw):
        seen.append(len(text))
        return real(text, **kw)

    monkeypatch.setattr(reading, "_read", counting)
    reading._turn_read.cache_clear()
    long = "what do I know about the trip to Lisbon " * 500
    turns = [{"text": f"{long} {i}", "objects": []} for i in range(5)]
    reading.cited_follow("tell me more about it", turns, NOW)
    reading.follow("tell me more about it", turns, NOW)
    assert seen and max(seen) <= reading._TURN_SCAN
    assert len(seen) == 5


def test_a_long_turn_still_names_its_subject():
    reading._turn_read.cache_clear()
    turn = {"text": "what do I know about the boiler " + "and so on " * 2000, "objects": []}
    assert reading._turn_object(turn, NOW)
