"""L-chat-883: Settings' clock default says "From my language and region", and
the page's own times followed it while every time a server sentence named was
12 hour ("at 10am" to a German browser). The browser's locale decides it."""

from __future__ import annotations

from datetime import datetime

import pytest

from tessellate.ai import clock_words, recognise_windows

AT = datetime(2031, 5, 4, 19, 0)


@pytest.mark.parametrize(
    ("locale", "said"),
    [(None, "7pm"), ("en", "7pm"), ("en-US", "7pm"), ("ar-EG", "7pm"), ("de-DE", "19:00"), ("de", "19:00"), ("en-GB", "19:00"), ("zh-Hans-CN", "19:00")],
)
def test_auto_follows_the_browsers_region(monkeypatch, locale, said):
    monkeypatch.setitem(clock_words._TIME_FORMAT, "setting", "auto")
    with recognise_windows._in_locale(locale):
        assert clock_words.clock_time(AT) == said


def test_a_chosen_clock_beats_the_region(monkeypatch):
    monkeypatch.setitem(clock_words._TIME_FORMAT, "setting", "12")
    with recognise_windows._in_locale("de-DE"):
        assert clock_words.clock_time(AT) == "7pm"
