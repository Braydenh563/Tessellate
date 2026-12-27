"""The meeting page, from a tester's six findings (L-general-12000 to 12005, 2026-12-27)."""

from __future__ import annotations

from datetime import datetime

from tessellate.ai import promises_owned, promises_read
from tessellate.entry import meeting_page

NOW = datetime(2026, 12, 27, 9, 0)


def test_an_owner_is_said_by_the_whole_name_however_it_was_written() -> None:
    people = ["Tom Okafor", "Priya"]
    for words in ("Send the quote @Tom by Friday", "Send the quote @Tom Okafor by Friday", "Tom Okafor to send the quote", "Tom to send the quote"):
        assert meeting_page.as_read(words, NOW, people)["owner"] == "Tom Okafor", words
    said = meeting_page.as_read("Send the quote @Tom Okafor by Friday", NOW, people)
    assert said["what"] == "Send the quote"
    #: Two Toms: the word alone says which of them no better than it did.
    assert meeting_page.as_read("Call @Tom", NOW, ["Tom Okafor", "Tom Reyes"])["owner"] == "Tom"
    assert meeting_page.as_read("Call @Priya", NOW, people)["owner"] == "Priya"


def test_a_carried_over_agenda_line_is_not_a_second_promise() -> None:
    content = "---\ntype: Meeting\n---\n# Kitchen refit\n\n## Agenda\n\n1. @Priya to book the fitter\n\n## Notes\n\nI'll send Sam the plan\n"
    lines = promises_owned.over(promises_read.read_note(content, NOW, frozenset({"sam", "priya"}), (), None), content, NOW)
    assert [line.what for line in lines if "fitter" in line.quote] == []
    assert any("Sam" in line.quote for line in lines), "what is said under Notes is still read"


def test_a_meeting_hit_says_its_day_and_not_the_word_agenda(client) -> None:  # noqa: ANN001
    for day in ("2026-12-20T10:00", "2026-12-27T10:00"):
        client.post("/meetings", json={"title": "Kitchen refit", "when": day, "agenda": ["Worktops"]})
    hits = [hit for hit in client.get("/search", params={"q": "kitchen"}).json()["hits"] if hit["kind"] == "meeting"]
    assert sorted(hit["held"] for hit in hits) == ["2026-12-20 10:00", "2026-12-27 10:00"]
    assert all("Worktops" in hit["snippet"] for hit in hits), [hit["snippet"] for hit in hits]
