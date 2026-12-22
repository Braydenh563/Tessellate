"""L-general-2320: what a long note still cost to create and save. Counted, not timed, so a slow runner cannot flake it."""

from __future__ import annotations

from datetime import date

from tessellate.ai import lexical_filing
from tessellate.entry import filing_offer, timewords


class _NoCount(tuple):
    def count(self, value):  # one call per distinct word was quadratic: 1.15 s of a 3 s create
        raise AssertionError("a word was counted on its own")


def test_the_nearest_notes_query_is_tallied_in_one_pass(client, monkeypatch):
    client.post("/auth/setup", json={"password": "testpassword123"})
    monkeypatch.setattr(lexical_filing, "note_words", lambda _c: _NoCount(("harbour", "violin", "harbour")))
    from tessellate.core import deps
    from tessellate.core.database import Entry

    with deps.brief_session() as session:
        assert filing_offer._nearest(session, Entry(content="x"), "x", set()) == []


class _Unscanned:
    """A date rule whose case-insensitive form may confirm a find but never scan the whole text."""

    def __init__(self, real):
        self.real, self.pattern, self.match = real, real.pattern, real.match

    def finditer(self, _text):
        raise AssertionError("the whole text was scanned ignoring case")


def test_dates_are_looked_for_in_lower_case_text_and_read_as_written(monkeypatch):
    text = "Call HER Tomorrow at 5pm, then NEXT Friday, the 3rd of March and 2026-02-01."
    today = date(2026, 1, 7)
    before = timewords.find(text, today)
    assert [m.phrase for m in before][:2] == ["Tomorrow at 5pm", "NEXT Friday"]
    monkeypatch.setattr(timewords, "_COMPILED", [(_Unscanned(p), r) for p, r in timewords._COMPILED])
    assert timewords.find(text, today) == before


def test_text_that_lower_cases_to_another_length_still_reads_its_dates():
    assert [m.phrase for m in timewords.find("İstanbul tomorrow", date(2026, 1, 7))] == ["tomorrow"]


def test_no_date_rule_has_an_upper_case_letter_the_lower_case_scan_would_miss():
    import re

    assert not [p for p, _ in timewords._RULES if re.search(r"[A-Z]", re.sub(r"\\.|\(\?P<\w+>", "", p))]
