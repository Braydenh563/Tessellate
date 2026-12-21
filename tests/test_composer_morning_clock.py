"""A 'good morning' under Atlas is answered in kind but true at the hour (L-chat-1384)."""

from tessellate.ai import composer_smalltalk, persona_clock


def _said(hour, seeds=60):
    return [composer_smalltalk.social("good morning", seed=f"s{i}", hour=hour) for i in range(seeds)]


def test_late_hour_never_claims_the_morning():
    for line in _said(22):
        assert persona_clock.fits(line, 22), line


def test_morning_hour_keeps_morning_lines():
    assert any("morning" in x.lower() for x in _said(8))


def test_no_hour_is_unchanged():
    assert composer_smalltalk.social("good morning", seed="a")
