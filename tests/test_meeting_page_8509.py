"""A meeting is a page (L-general-8509): the note it is stored in, read and
written by `entry/meeting_page.py`, and the route the page saves through."""

from __future__ import annotations

from datetime import timedelta

import pytest
from hypothesis import given, settings
from hypothesis import strategies as st

from tessellate.entry import meeting_page as page
from tessellate.entry import meetings
from tests._clock import SUITE_NOW, pin_clock


@pytest.fixture(autouse=True)
def _suite_clock(monkeypatch):
    pin_clock(monkeypatch, SUITE_NOW)


def test_a_point_added_from_elsewhere_goes_on_with_the_agendas_numbers():
    """Before you meet, "Open the meeting": it was a bullet after "2." (blind test, 2026-12-26)."""
    added = meetings.append_to_section(NOTE.replace("\nA line nobody asked for.\n", ""), "Agenda", ["- The keys", "- The rota"])
    assert "3. Launch date (5 min, took 12)\n4. The keys\n5. The rota\n" in added
    bullets = "# Sync\n\n## Agenda\n\n- One\n\n## Notes\n"
    assert "- One\n- Two\n" in meetings.append_to_section(bullets, "Agenda", ["- Two"])


NOTE = """---
type: Meeting
date: 2026-10-07 14:00
---
# Weekly sync

## Agenda

1. Cabinet (10 min)
   - the oak one
2. Volunteers (10 min, done)
3. Launch date (5 min, took 12)

A line nobody asked for.

## Notes

Said before the first point.

### Cabinet

Measure it first.

#### Depth
40 cm.

### Something else

Kept.

## Decisions

- ship on friday

## Action items

- [ ] Send the deck @Sam by Friday, from “send the deck”
- [x] Book the room

## Afterwards

Untouched.
"""


def _parts(content: str) -> dict:
    return page.read_page(content)


def test_read_page_reads_points_notes_and_what_it_does_not_know() -> None:
    got = _parts(NOTE)
    assert [(p["text"], p["minutes"], p["done"], p["took"]) for p in got["agenda"]] == [
        ("Cabinet", 10, False, None),
        ("Volunteers", 10, True, None),
        ("Launch date", 5, True, 12),
    ]
    assert got["agenda"][0]["notes"] == "Measure it first.\n\n#### Depth\n40 cm."
    assert got["notes"] == "Said before the first point."
    assert got["extra"] == [{"name": "Something else", "text": "Kept."}]
    assert got["decisions"] == [{"key": 0, "text": "ship on friday", "fixed": False}]
    #: A point is never a task, or it would be listed as outstanding everywhere.
    assert [a["text"] for a in meetings.action_items(NOTE)] == ["Send the deck @Sam by Friday", "Book the room"]


def test_a_points_heading_does_not_end_the_notes_section() -> None:
    assert "Measure it first." in meetings.section_text(NOTE, meetings.NOTES)
    assert meetings.section_items(NOTE, meetings.DECISIONS) == ["ship on friday"]


def test_writing_back_what_was_read_changes_nothing() -> None:
    got = _parts(NOTE)
    actions = [{"line": a["line"], "text": a["text"], "done": a["done"]} for a in meetings.action_items(NOTE)]
    assert page.write_page(NOTE, got["agenda"], got["notes"], got["decisions"], actions) == NOTE


@pytest.mark.parametrize(
    ("typed", "words", "minutes"),
    [
        ("Cabinet 10 min", "Cabinet", 10),
        ("Cabinet 10m", "Cabinet", 10),
        ("Cabinet (10)", "Cabinet", 10),
        ("Cabinet (10 min)", "Cabinet", 10),
        ("Cabinet 10 minutes", "Cabinet", 10),
        ("Cabinet", "Cabinet", None),
        ("Budget (the old one)", "Budget (the old one)", None),
        ("Room 10", "Room 10", None),
        ("10 min", "10 min", None),
    ],
)
def test_a_typed_point_reads_its_minutes(typed: str, words: str, minutes: int | None) -> None:
    point = page.read_point(typed, typed=True)
    assert (point["text"], point["minutes"]) == (words, minutes)


def test_a_stored_line_needs_its_unit() -> None:
    assert page.read_point("Plans for (2027)")["minutes"] is None


def test_renaming_a_point_renames_its_heading() -> None:
    agenda = _parts(NOTE)["agenda"]
    agenda[0]["text"] = "The cabinet"
    out = page.write_page(NOTE, agenda=agenda)
    assert "1. The cabinet (10 min)\n   - the oak one\n" in out
    assert "### The cabinet\n\nMeasure it first." in out and "### Cabinet" not in out
    assert "A line nobody asked for." in out and "## Afterwards\n\nUntouched." in out


def test_reordering_takes_a_points_own_lines_with_it() -> None:
    agenda = _parts(NOTE)["agenda"]
    out = page.write_page(NOTE, agenda=[agenda[1], agenda[0], agenda[2]])
    assert "1. Volunteers (10 min, done)\n2. Cabinet (10 min)\n   - the oak one\n3. Launch date (5 min, took 12)" in out


def test_removing_a_point_keeps_its_notes_and_adding_it_back_finds_them() -> None:
    agenda = _parts(NOTE)["agenda"]
    out = page.write_page(NOTE, agenda=agenda[1:])
    assert "1. Volunteers" in out and "Measure it first." in out and "A line nobody asked for." in out
    back = _parts(out)["agenda"]
    again = page.write_page(out, agenda=[{**agenda[0], "key": None}, *back])
    assert _parts(again)["agenda"][0]["notes"] == agenda[0]["notes"]
    assert "   - the oak one" in again


def test_notes_for_a_point_that_had_none_get_a_heading_and_emptied_ones_lose_it() -> None:
    agenda = _parts(NOTE)["agenda"]
    agenda[1]["notes"] = "Two more people.\n## not a heading"
    out = page.write_page(NOTE, agenda=agenda)
    assert "### Volunteers\n\nTwo more people.\n\\## not a heading" in out
    assert _parts(out)["agenda"][1]["notes"] == "Two more people.\n## not a heading"
    agenda = _parts(out)["agenda"]
    agenda[1]["notes"] = ""
    assert "### Volunteers" not in page.write_page(out, agenda=agenda)


def test_tasks_are_ticked_edited_removed_and_added_by_line() -> None:
    first, second = meetings.action_items(NOTE)
    out = page.write_page(NOTE, actions=[{"line": first["line"], "text": first["text"], "done": True}, {"line": None, "text": "Call Priya", "done": False}])
    #: The tick keeps the line's cited words; the removed task's line goes.
    assert "- [x] Send the deck @Sam by Friday, from “send the deck”\n- [ ] Call Priya\n" in out
    assert "Book the room" not in out
    edited = page.write_page(NOTE, actions=[{"line": first["line"], "text": "Send it", "done": False}, {"line": second["line"], "text": second["text"], "done": True}])
    assert "- [ ] Send it\n- [x] Book the room" in edited


def test_a_missing_section_is_added_in_its_place() -> None:
    out = page.write_page("# Standup\n\n## Decisions\n\n- yes\n", agenda=[{"key": None, "text": "News", "minutes": 5}])
    assert out == "# Standup\n\n## Agenda\n\n1. News (5 min)\n\n## Decisions\n\n- yes\n"


def test_an_inline_decision_line_is_shown_and_left_alone() -> None:
    content = "# Call\n\nDecisions: ship Friday; hire Sam.\n"
    got = _parts(content)["decisions"]
    assert [(d["text"], d["fixed"]) for d in got] == [("ship Friday", True), ("hire Sam", True)]
    out = page.write_page(content, decisions=[*got, {"key": None, "text": "Book it"}])
    assert "Decisions: ship Friday; hire Sam." in out and "## Decisions\n\n- Book it\n" in out


def test_tidy_takes_out_empty_rows_and_headings_only() -> None:
    old = "# Sync\n\n## Agenda\n\n1. \n\n## Notes\n\nwe talked\n\n### Cabinet\n\n## Decisions\n\n- \n\n## Action items\n\n- [ ] \n"
    assert page.tidy(old) == "# Sync\n\n## Notes\n\nwe talked\n"
    assert page.tidy(NOTE) == NOTE
    empty = meetings.compose("Sync")
    assert page.tidy(empty).endswith("# Sync\n")
    assert page.tidy(page.tidy(empty)) == page.tidy(empty)


def test_as_read_says_who_and_by_when() -> None:
    now = SUITE_NOW.replace(tzinfo=None)
    assert page.as_read("Send the deck @Sam by Friday", now) == {"what": "Send the deck", "owner": "Sam", "due": "by Friday"}
    assert page.as_read("Book the room", now) == {"what": "Book the room", "owner": None, "due": ""}


_words = st.text(alphabet=st.characters(blacklist_categories=("Cs", "Cc"), blacklist_characters="\u2028\u2029"), max_size=30)
_line = st.one_of(
    _words,
    st.sampled_from(["## Agenda", "## Notes", "## Decisions", "## Action items", "### A", "### B", "1. A (5 min)", "- B", "  - sub", "- [ ] do", "", "# T", "Decisions: x; y."]),
    _words.map(lambda w: f"- {w}"),
)
_note = st.lists(_line, max_size=25).map("\n".join)


@settings(max_examples=200, deadline=None)
@given(_note)
def test_a_parse_write_round_trip_never_changes_any_text(content: str) -> None:
    got = page.read_page(content)
    actions = [{"line": a["line"], "text": a["text"], "done": a["done"]} for a in meetings.action_items(content) if meetings._task_words(content.split("\n")[a["line"]]) is not None]
    assert page.write_page(content, got["agenda"], got["notes"], got["decisions"], actions) == content


@settings(max_examples=200, deadline=None)
@given(_note, st.data())
def test_an_edit_never_loses_a_line_it_does_not_name(content: str, data) -> None:
    got = page.read_page(content)
    agenda = data.draw(st.permutations(got["agenda"]))
    out = page.write_page(content, agenda=[*agenda, {"key": None, "text": "New point", "minutes": 3}], decisions=[*got["decisions"], {"key": None, "text": "New decision"}])
    kept = out.split("\n")
    for line in content.split("\n"):
        item = page._item_words(line)
        if line.strip() and item is None and not meetings._is_placeholder(line.rstrip()):
            assert line in kept or line.strip() in [k.strip() for k in kept], (line, out)


# --- the route ---------------------------------------------------------------


def _meeting(client, **more) -> dict:
    body = {"title": "Weekly sync", "when": "2026-10-07 14:00", "attendees": ["Sam"], "agenda": ["Cabinet 10 min", "News"], **more}
    return client.post("/meetings", json=body).json()


def _read(client, entry_id: int) -> dict:
    return client.get(f"/entries/{entry_id}/meeting").json()


def test_the_page_saves_its_parts_and_reads_them_back(client) -> None:
    made = _meeting(client)
    got = _read(client, made["id"])
    assert [(p["text"], p["minutes"]) for p in got["agenda"]] == [("Cabinet", 10), ("News", None)]
    got["agenda"][0]["notes"] = "Measure it."
    saved = client.put(
        f"/entries/{made['id']}/meeting",
        json={"base_hash": got["content_hash"], "agenda": got["agenda"], "decisions": [{"text": "Oak"}], "actions": [{"text": "Order it @Sam by Friday"}]},
    )
    assert saved.status_code == 200, saved.text
    after = saved.json()
    assert after["agenda"][0]["notes"] == "Measure it." and after["decisions"] == ["Oak"] and after["decision_rows"][0]["text"] == "Oak"
    assert (after["actions"][0]["what"], after["actions"][0]["owner"], after["actions"][0]["due"]) == ("Order it", "Sam", "by Friday")
    assert after["content_hash"] != got["content_hash"]
    content = client.get(f"/entries/{made['id']}").json()["content"]
    assert "### Cabinet\n\nMeasure it." in content and "- [ ] Order it @Sam by Friday" in content


def test_a_note_changed_elsewhere_is_never_written_over(client) -> None:
    made = _meeting(client)
    got = _read(client, made["id"])
    text = client.get(f"/entries/{made['id']}").json()["content"] + "\nFrom another window.\n"
    client.put(f"/entries/{made['id']}", json={"content": text})
    refused = client.put(f"/entries/{made['id']}/meeting", json={"base_hash": got["content_hash"], "notes": "mine"})
    assert refused.status_code == 409
    answer = client.get(f"/entries/{made['id']}")
    assert answer.json()["content"] == text


def test_finish_tidies_and_only_a_meeting_is_written(client) -> None:
    made = _meeting(client, agenda=[])
    got = _read(client, made["id"])
    done = client.put(f"/entries/{made['id']}/meeting", json={"base_hash": got["content_hash"], "tidy": True}).json()
    assert done["agenda"] == [] and done["decisions"] == [] and done["actions"] == []
    answer = client.get(f"/entries/{made['id']}")
    assert "## " not in answer.json()["content"]
    plain = client.post("/entries", json={"content": "Not one", "category": "Work"}).json()
    refused = client.put(f"/entries/{plain['id']}/meeting", json={"base_hash": "x", "notes": "y"})
    assert refused.status_code == 422


def _last(client, entry_id: int) -> dict | None:
    return client.get(f"/entries/{entry_id}/meeting/before").json()["last"]


def test_last_time_brings_the_points_never_reached(client) -> None:
    first = _meeting(client, when="2026-09-01 09:00", agenda=["Cabinet", "News", "Paint"])
    today = _meeting(client, when="2027-02-01 14:00")
    assert _last(client, today["id"])["points"] == [], "nothing was ticked, so it was never run from the page"
    read = _read(client, first["id"])
    read["agenda"][0]["done"] = True
    client.put(f"/entries/{first['id']}/meeting", json={"base_hash": read["content_hash"], "agenda": read["agenda"], "actions": [{"text": "Count plates"}]})
    last = _last(client, today["id"])
    assert (last["id"], last["points"], [item["text"] for item in last["open"]]) == (first["id"], ["News", "Paint"], ["Count plates"])
    client.delete(f"/entries/{first['id']}")
    assert _last(client, today["id"]) is None, "a binned one is not read"


def test_last_time_never_reads_a_private_note_into_a_public_one(client) -> None:
    token = client.post("/auth/setup", json={"password": "testpassword123"}).json()["token"]
    client.headers["X-Auth-Token"] = token
    first = _meeting(client, when="2026-09-01 09:00")
    answer = client.post(f"/entries/{first['id']}/privacy", json={"private": True})
    assert answer.status_code == 200
    today = _meeting(client, when="2027-02-01 14:00")
    assert _last(client, today["id"]) is None
    #: A private one looks back only at private ones.
    client.post(f"/entries/{today['id']}/privacy", json={"private": True})
    assert _last(client, today["id"])["id"] == first["id"]
    client.post("/auth/lock")
    answer = client.put(f"/entries/{today['id']}/meeting", json={"base_hash": "x", "notes": "y"})
    assert answer.status_code in (401, 409)


def test_finish_reminds_about_the_open_ones_that_say_when_and_points_carry_on(client) -> None:
    made = _meeting(client)
    read = _read(client, made["id"])
    client.put(f"/entries/{made['id']}/meeting", json={"base_hash": read["content_hash"], "actions": [{"text": "Send it tomorrow at 9am"}, {"text": "Think"}]})
    wrap = client.post(f"/entries/{made['id']}/meeting/wrap", json={"remind_open": True, "next_when": "2026-12-28T10:00"})
    assert wrap.status_code == 200, wrap.text
    assert len(wrap.json()["reminder_ids"]) == 1
    again = client.post(f"/entries/{made['id']}/meeting/wrap", json={"remind_open": True})
    assert again.json()["reminder_ids"] == []
    later = _read(client, wrap.json()["next_id"])
    assert [(p["text"], p["minutes"]) for p in later["agenda"]] == [("Cabinet", 10), ("News", None), ("Send it tomorrow at 9am", None), ("Think", None)]


def test_minutes_typed_on_the_page_are_read(client) -> None:
    made = client.post("/meetings", json={"title": "Board", "when": "2026-10-07 14:00"}).json()
    page = client.get(f"/entries/{made['id']}/meeting").json()
    typed = [{"text": words, "typed": True} for words in ("Cabinet (10)", "Budget 15m", "Holidays 5 min", "Room 12")]
    saved = client.put(f"/entries/{made['id']}/meeting", json={"base_hash": page["content_hash"], "agenda": typed})
    assert saved.status_code == 200, saved.text
    assert [(p["text"], p["minutes"]) for p in saved.json()["agenda"]] == [("Cabinet", 10), ("Budget", 15), ("Holidays", 5), ("Room 12", None)]


def test_finish_says_when_and_the_meeting_is_no_longer_coming(client, monkeypatch) -> None:
    contact = client.post("/contacts", json={"name": "Ines Varga"}).json()["id"]
    made = _meeting(client, when="2026-12-30 10:00", attendees=["Ines Varga"], agenda=["Ribbon", "Paper"])
    page_of = client.get(f"/contacts/{contact}").json()
    assert page_of["meetings"][0]["coming"] is True and page_of["brief"]["next"]["id"] == made["id"]
    got = _read(client, made["id"])
    assert got["finished"] == ""
    done = client.put(f"/entries/{made['id']}/meeting", json={"base_hash": got["content_hash"], "tidy": True}).json()
    now = f"{SUITE_NOW:%Y-%m-%d %H:%M}"
    assert (done["finished"], done["date"]) == (now, "2026-12-30 10:00")
    pin_clock(monkeypatch, SUITE_NOW + timedelta(minutes=1))
    page_of = client.get(f"/contacts/{contact}").json()
    assert (page_of["meetings"][0]["coming"], page_of["meetings"][0]["at"]) == (False, now)
    assert page_of["brief"]["next"] is None and page_of["brief"]["last"]["id"] == made["id"]
    #: Finished with no point ticked, every one of them was not reached.
    follow = _meeting(client, when="2027-01-06 10:00", attendees=["Ines Varga"], agenda=[])
    assert _last(client, follow["id"])["points"] == ["Ribbon", "Paper"]


@pytest.mark.parametrize(
    "said,owner",
    [("Ines sends the invoice", "Ines Varga"), ("ines varga to call the printer", "Ines Varga"), ("Ask Ines about paper", None), ("Ines's invoice", None), ("Rosa sends the invoice", None)],
)
def test_a_job_that_starts_with_somebody_there_is_theirs(client, said, owner) -> None:
    #: L-general-12005: one person is said by one name, the whole one, however much of it was typed.
    made = _meeting(client, attendees=["Ines Varga"])
    got = _read(client, made["id"])
    done = client.put(f"/entries/{made['id']}/meeting", json={"base_hash": got["content_hash"], "actions": [{"text": said}]}).json()
    assert done["actions"][0]["owner"] == owner


def test_what_is_noted_about_somebody_is_said_before_the_meeting(client) -> None:
    client.post("/contacts", json={"name": "Ines Varga", "fields": [{"label": "Allergy", "value": "Nuts"}]})
    made = _meeting(client, when="2026-12-30 10:00", attendees=["Ines Varga"])
    [row] = client.get(f"/entries/{made['id']}/meeting/before").json()["people"]
    assert row["known"] == [{"label": "Allergy", "value": "Nuts"}]


def test_somebody_known_who_was_not_there_is_named_not_you(client) -> None:
    """"Tom to send report" read "You, by Friday" when Tom is a contact and was not marked as there."""
    client.post("/contacts", json={"name": "Tom Okafor"})
    made = _meeting(client, attendees=["Ines Varga"])
    got = _read(client, made["id"])
    said = ["Tom to send report", "Tom Okafor will call", "Book the hall", "Mark tasks as done"]
    done = client.put(f"/entries/{made['id']}/meeting", json={"base_hash": got["content_hash"], "actions": [{"text": t} for t in said]}).json()
    #: The whole name, as for the chip (L-general-12005).
    assert [a["owner"] for a in done["actions"]] == ["Tom Okafor", "Tom Okafor", None, None]
