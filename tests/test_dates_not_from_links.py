"""A link names another note: a day inside its brackets is that note's, not one this note says (a tester, 2026-12-27:
an April note "Mentions Mar 14, 2027" from the note it linked to, and offered to remind of it)."""

from datetime import datetime

from tessellate.ai import offers, recognise
from tessellate.entry import redate, timewords

NOW = datetime(2026, 4, 2, 12)
LINKED = "Ask about the deposit, see [[Flat lease ends 14 March 2027]] and https://example.com/2027/03/14 first."


def test_a_day_inside_a_link_or_an_address_is_not_read():
    assert timewords.find(LINKED, NOW) == []
    assert timewords.find("![[scan 14 March 2027.png]]", NOW) == []
    assert [s for s in recognise.recognise(LINKED, now=NOW) if s.kind in ("date", "datetime")] == []


def test_the_words_a_link_is_shown_as_are_the_writer_s_own():
    [mention] = timewords.find("Ring them [[Flat lease 1 May|on 14 March 2027]].", NOW)
    assert (mention.phrase, mention.at.isoformat()) == ("14 March 2027", "2027-03-14")


def test_a_day_outside_the_link_keeps_its_place():
    text = "See [[Lease 1 May]] before 14 March 2027."
    [mention] = timewords.find(text, NOW)
    assert mention.at.isoformat() == "2027-03-14"
    [span] = [s for s in recognise.recognise(text, now=NOW) if s.kind == "date"]
    assert text[span.start : span.end] == span.text and "14 March" in span.text


def test_no_reminder_is_offered_for_a_linked_note_s_day(client):
    from tessellate.core import deps

    with deps.get_db().session() as session:
        assert [o for o in offers.offers(session, LINKED, now=NOW) if o["kind"] == "reminder"] == []
    assert offers.date_chip(LINKED, now=NOW) is None


def test_stored_dates_from_links_are_read_again():
    assert redate.VERSION >= 8
