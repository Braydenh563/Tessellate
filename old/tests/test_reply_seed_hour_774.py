"""A new chat's greeting seed moves with the hour (L-chat-774)."""
from datetime import datetime
from types import SimpleNamespace

from tessellate.api import chat_said
from tessellate.core import clock


def _seed(hour, monkeypatch):
    monkeypatch.setattr(clock, "wall", lambda: datetime(2026, 12, 20, hour, 30))
    req = SimpleNamespace(history=[], body=SimpleNamespace(attempt=0))
    return chat_said._reply_seed(req, hourly=True)[1]


def test_seed_differs_by_hour_and_repeats_within_one(monkeypatch):
    assert _seed(9, monkeypatch) != _seed(15, monkeypatch)
    assert _seed(9, monkeypatch) == _seed(9, monkeypatch)


def test_an_answers_seed_holds_the_day_not_the_hour(monkeypatch):
    """Only a hello moves with the hour: an answer's wording is the day's, so
    "what is due this week" reads the same at 9 and at 3."""
    req = SimpleNamespace(history=[], body=SimpleNamespace(attempt=0))
    monkeypatch.setattr(clock, "wall", lambda: datetime(2026, 12, 20, 9, 30))
    morning = chat_said._reply_seed(req)[1]
    monkeypatch.setattr(clock, "wall", lambda: datetime(2026, 12, 20, 15, 30))
    assert chat_said._reply_seed(req)[1] == morning
