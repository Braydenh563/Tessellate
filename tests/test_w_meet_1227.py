"""The meeting page, from a tester's six findings (L-general-12000 to 12005, 2026-12-27)."""

from __future__ import annotations

import re

from datetime import datetime

from tessellate.ai import promises_owned, promises_read
from tessellate.entry import meeting_page
from tests._app_js import JS_DIR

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


def test_a_move_to_another_page_closes_the_meeting_first() -> None:
    """Source text: L-general-12000, the clock button opened Reminders behind the meeting."""
    nav = (JS_DIR / "navigation-tabs.js").read_text(encoding="utf-8")
    switch = nav[nav.index("function switchTab(") :]
    assert 'document.dispatchEvent(new Event("tab-leave"));' in switch[: switch.index("\n}\n")]
    page = (JS_DIR / "meetings-page.js").read_text(encoding="utf-8")
    assert 'document.addEventListener("tab-leave", ' in page


def test_the_phone_meetings_rows_cannot_paint_over_its_main_button() -> None:
    """Source text: L-general-12001, a note link in Before you meet (z-index 2) painted over Start meeting."""
    css = (JS_DIR.parent / "css" / "meetings-lazy.css").read_text(encoding="utf-8")
    assert re.search(r"\.meeting-page \.mp-grid \{[^}]*isolation: isolate;", css)


def test_before_you_meet_says_the_owner_by_the_whole_name(client) -> None:
    """The last meeting's open rows said "Owner Tom" for "@Tom Okafor", while the page said "Tom Okafor"."""
    client.post("/contacts", json={"name": "Tom Okafor"})
    last = client.post("/meetings", json={"title": "Refit", "when": "2026-01-05 10:00", "attendees": ["Tom Okafor"]}).json()
    read = client.get(f"/entries/{last['id']}/meeting").json()
    jobs = [{"text": "Order tiles @Tom Okafor"}, {"text": "Send the quote @Tom"}]
    client.put(f"/entries/{last['id']}/meeting", json={"base_hash": read["content_hash"], "actions": jobs})
    coming = client.post("/meetings", json={"title": "Refit", "when": "2030-01-05 10:00", "attendees": ["Tom Okafor"]}).json()
    before = client.get(f"/entries/{coming['id']}/meeting/before").json()
    assert [row["owner"] for row in before["last"]["open"]] == ["Tom Okafor", "Tom Okafor"]


def test_a_carried_over_agenda_line_is_not_a_day_waiting_for_a_reminder(client) -> None:
    """The dashboard said "no reminder yet" of a job whose reminder was set, from the next meeting's agenda."""
    client.post("/meetings", json={"title": "Refit", "when": "2030-01-05 10:00", "agenda": ["Ring the plumber on 3 March 2030"]})
    assert [d for d in client.get("/reminders/noted").json()["dates"] if "plumber" in d["text"]] == []


def test_a_first_escape_in_a_box_with_words_stays_on_the_meeting() -> None:
    """Source text: L-general-12250, Escape in Add a decision closed the whole meeting."""
    page = (JS_DIR / "meetings-page.js").read_text(encoding="utf-8")
    assert '(event.key === "Escape" && input.value.trim())' in page
