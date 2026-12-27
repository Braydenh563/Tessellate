"""The thing past the window in another year was said "Saturday 16 January 2027 2027"."""

from datetime import datetime

from tests._clock import pin_clock
from tests.test_chat_quiz_route_l283 import _chat


def test_the_year_is_said_once(client, monkeypatch):
    pin_clock(monkeypatch, datetime(2026, 12, 28, 10, 0))
    for content in ("Dentist on 30 December 2026.", "Renew the passport by 16/01/2027."):
        client.post("/entries", json={"content": content})
    said = _chat(client, "what's due in the next few days?")["text"]
    assert "16 January" in said and "2027 2027" not in said, said
