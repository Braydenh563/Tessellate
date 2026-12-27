"""A note written again and again (`entry/again.py`): "Kiln log 5" is one of the kiln logs, 5 of 9, with the ones before
and after it a press away. Precision first: a wrong neighbour is worse than none."""

from __future__ import annotations

import re
from datetime import date, datetime, timedelta

import pytest

from tessellate.entry import again
from tests._app_js import frontend_text

START = datetime(2026, 1, 3, 9, 0)


def rows(*titles: str, every: int = 7) -> list[tuple[int, str, datetime]]:
    return [(i + 1, f"# {t}\n\nwords", START + timedelta(days=every * i)) for i, t in enumerate(titles)]


@pytest.mark.parametrize(("title", "name"), [
    ("Kiln log 5", "Kiln log"),
    ("Kiln log #5: a crack in the foot", "Kiln log"),
    ("Easy 14 km", "Easy"),
    ("Weekly review 2026-03-12", "Weekly review"),
    ("Weekly review, Thu 12 March 2026", "Weekly review"),
    ("Standup Monday", "Standup"),
    ("Sunday run", "Sunday run"),
    ("Book: The Salt Path", "Book: The Salt Path"),
    ("Chapter 3 - The harbour", "Chapter"),
    ("Entretien nº 4 à Évian", "Entretien nº à Évian"),
    ("日記 12", "日記"),
    ("May 2026", ""),
    ("12 March", ""),
    ("2026-03-12", ""),
    ("5", ""),
    ("Untitled note", ""),
    ("The long line that opens a note with no title of its own at all", ""),
])
def test_the_name_is_the_title_less_its_number_and_date(title: str, name: str):
    assert again.name_of(title) == name


def test_the_notes_of_one_name_oldest_first():
    found = again.gather("# Kiln log 2", [*reversed(rows("Kiln log 1", "Kiln log 2", "Kiln log 3: cracked")), (9, "# Kiln shelf", START)])
    assert found.label == "Kiln log" and [r[0] for r in found.rows] == [1, 2, 3]


def test_two_are_not_a_run_and_a_longer_name_is_another():
    assert again.gather("# Kiln log 2", rows("Kiln log 1", "Kiln log 2", "Kiln log book 3")) is None


@pytest.mark.parametrize(("gaps", "said"), [
    ([1, 1, 1, 2], "most days"), ([7, 7, 6, 8], "about every week"), ([20, 21, 23], "about every 3 weeks"),
    ([30, 31, 30], "about every month"), ([364, 366, 365], "about every year"), ([2, 90, 14, 200], ""), ([7], ""),
])
def test_a_rhythm_is_said_only_when_there_is_one(gaps: list[int], said: str):
    days = [date(2024, 1, 1)]
    for gap in gaps:
        days.append(days[-1] + timedelta(days=gap))
    assert again.rhythm(days) == said


@pytest.mark.parametrize(("titles", "said"), [
    (("Kiln log 7", "Kiln log 8", "Kiln log 9: cracked"), "Kiln log 10"),
    (("Week 08", "Week 09", "Week 10"), "Week 11"),
    (("Easy 14 km", "Easy 5 km", "Easy 12 km"), "Easy"),
    (("Knee again", "Knee again", "Knee again"), "Knee again"),
    (("Review 2026-01-03", "Review 2026-01-10", "Review 2026-01-17"), "Review 2026-02-01"),
    (("Review 3 January", "Review 10 January", "Review 17 January"), "Review"),
])
def test_the_next_one_is_called(titles: tuple[str, ...], said: str):
    found = again.gather(f"# {titles[0]}", rows(*titles))
    assert again.next_title(found, date(2026, 2, 1)) == said


def test_the_next_starts_from_the_latest_ones_headings():
    text = "# Kiln log 3\n\n## Firing\n\ncone 6\n\n```\n## not this\n```\n\n### Glaze on 12 March\n\nwords"
    assert again.headings(text) == "## Firing"


# --- the route ---------------------------------------------------------------------------


def _write(client, title: str) -> int:
    made = client.post("/entries", json={"content": f"# {title}\n\nwords"}).json()
    return made.get("id") or made["entry"]["id"]


def test_a_note_knows_its_place_among_the_ones_of_its_name(client):
    ids = [_write(client, f"Kiln log {n}") for n in (1, 2, 3)]
    _write(client, "Kiln shelf")
    said = client.get(f"/entries/{ids[1]}/again").json()
    assert (said["label"], said["at"], said["count"], said["first"]) == ("Kiln log", 2, 3, 1)
    assert [row["id"] for row in said["items"]] == ids
    assert said["next"]["title"] == "Kiln log 4"


def test_a_note_of_its_own_and_a_binned_one_have_none(client):
    ids = [_write(client, f"Kiln log {n}") for n in (1, 2, 3)]
    alone = _write(client, "Kiln shelf")
    said = client.get(f"/entries/{alone}/again").json()
    assert said == {"count": 0}
    client.delete(f"/entries/{ids[0]}")
    said = client.get(f"/entries/{ids[1]}/again").json()
    assert said == {"count": 0}


def test_a_private_note_is_never_matched(client):
    said = client.post("/auth/setup", json={"password": "a long password 1"}).json()
    client.headers["X-Auth-Token"] = said["token"]
    ids = [_write(client, f"Kiln log {n}") for n in (1, 2, 3, 4)]
    said = client.post(f"/entries/{ids[3]}/privacy", json={"private": True}).json()
    assert said["is_private"] is True
    said = client.get(f"/entries/{ids[1]}/again").json()
    assert said["count"] == 3
    said = client.get(f"/entries/{ids[3]}/again").json()
    assert said == {"count": 0}


# --- where it is shown, and the links every reader draws ------------------------------------


@pytest.mark.parametrize("name", ["timeline-detail.js", "graph-popup-mentions.js", "connections.js"])
def test_the_strip_is_on_each_place_a_note_opens(name: str):
    source = frontend_text(name)
    assert 'lazyScript("/js/note-again.js")' in source and "noteAgain(" in source


def test_the_strip_is_worked_by_its_arrows_and_never_writes_over_a_draft():
    source = frontend_text("note-again.js")
    assert 'line.setAttribute("aria-hidden", "true")' in source and '"ph:caret-left", "Earlier"' in source
    draft = source.index("if (box.value.trim())")
    assert draft < source.index("box.value = start")
    assert "box.value === start" in source, "an untouched start is not left behind as a draft"


@pytest.mark.parametrize("name", [
    "timeline-detail.js", "library-cards.js", "answer-tools.js", "beside.js", "whiteboard.js", "notes-list-late.js", "wiring.js", "documents-preview.js",
])
def test_a_reader_draws_a_notes_links(name: str):
    """`renderMarkdown` leaves `[[ ]]` as typed; a reader that forgets the pass after it shows the brackets."""
    assert re.search(r"wikiLinks\.layer(\?\.)?\(", frontend_text(name)), name


#: L-world-class-6700: what changed since the last one of a numbered series, read with no model.
def test_the_readings_that_changed_since_the_last_one():
    old = "# Sourdough, attempt 3\nflour 500g, water 350g, salt 10g.\nProve 2 hours."
    new = "# Sourdough, attempt 4\nflour 500g, 375g water, salt 10g, honey 20g.\nProve 2 hours."
    assert again.since(old, new) == ["water 350g to 375g", "new: honey 20g"]
    assert again.since(old, old) == []
    assert again.since("# Run 1\nsaw 3 herons and 2 ducks", "# Run 2\nsaw 4 herons") == []  # two numbers a clause: no reading


def test_a_numbered_pair_says_what_changed_and_draws_no_run(client):
    first = _write(client, "Sourdough, attempt 3\n\nwater 350g")
    second = _write(client, "Sourdough, attempt 4\n\nwater 375g")
    said = client.get(f"/entries/{second}/again").json()
    assert said["count"] == 0
    assert said["since"] == {"id": first, "title": "Sourdough, attempt 3", "changes": ["water 350g to 375g"]}
    earlier = client.get(f"/entries/{first}/again").json()
    assert earlier == {"count": 0}
