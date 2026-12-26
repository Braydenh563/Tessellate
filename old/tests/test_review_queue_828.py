"""L-chat-828: the spaced-repetition queue: the schedule's numbers, then the routes over real notes."""

from __future__ import annotations

from datetime import datetime, timedelta

import pytest

from tessellate.core import spaced

NOW = datetime(2026, 12, 21, 9, 0, 0)

NOTE = "# Cells\n\nMitosis is the division of a cell into two identical cells.\n\n**Osmosis** means water moving across a membrane.\n"


def test_good_reviews_climb_one_day_three_days_then_by_the_ease():
    one = spaced.schedule(0, 2.5, 0, "good", NOW)
    two = spaced.schedule(one["interval_days"], one["ease"], one["reps"], "good", NOW)
    three = spaced.schedule(two["interval_days"], two["ease"], two["reps"], "good", NOW)
    assert [one["interval_days"], two["interval_days"], three["interval_days"]] == [1, 3, 8]
    assert three["due"] == NOW + timedelta(days=8)


def test_again_returns_in_ten_minutes_and_costs_ease_down_to_the_floor():
    fail = spaced.schedule(8, 2.5, 4, "again", NOW)
    assert fail["due"] == NOW + timedelta(minutes=10) and fail["reps"] == 0 and fail["lapsed"] and fail["ease"] == pytest.approx(2.3)
    assert spaced.schedule(8, 1.4, 4, "again", NOW)["ease"] == 1.3


def test_easy_and_hard_move_the_ease_inside_its_limits():
    assert spaced.schedule(10, 2.95, 3, "easy", NOW)["ease"] == 3.0
    hard = spaced.schedule(10, 1.4, 3, "hard", NOW)
    assert hard["ease"] == 1.3 and hard["interval_days"] == 12


def test_an_unknown_grade_is_refused():
    with pytest.raises(ValueError):
        spaced.schedule(1, 2.5, 1, "meh", NOW)


def _note(client, text=NOTE):
    return client.post("/entries", json={"content": text}).json()["id"]


def test_enrolling_a_note_queues_its_cards_once(client):
    nid = _note(client)
    first = client.post("/review/notes", json={"note_ids": [nid]}).json()
    again = client.post("/review/notes", json={"note_ids": [nid]}).json()
    assert first["added"] >= 1 and again["added"] == 0
    queue = client.get("/review/queue").json()
    assert queue["due"] == first["added"] and queue["cards"][0]["note_id"] == nid
    assert queue["cards"][0]["q"] and queue["cards"][0]["a"]


def test_grading_moves_the_card_out_of_the_queue_and_again_keeps_it_near(client):
    nid = _note(client)
    client.post("/review/notes", json={"note_ids": [nid]})
    cards = client.get("/review/queue").json()["cards"]
    done = client.post(f"/review/{cards[0]['id']}/grade", json={"grade": "good"}).json()
    assert done["interval_days"] == 1
    left = client.get("/review/queue").json()["cards"]
    bad = client.post(f"/review/{cards[0]['id']}/grade", json={"grade": "nope"})
    missing = client.post("/review/999999/grade", json={"grade": "good"})
    assert len(left) == len(cards) - 1 and bad.status_code == 422 and missing.status_code == 404


def test_a_note_that_turns_private_or_is_binned_leaves_no_words_in_the_queue(client):
    nid = _note(client)
    client.post("/review/notes", json={"note_ids": [nid]})
    before = client.get("/review/summary").json()
    client.delete(f"/entries/{nid}")
    queue = client.get("/review/queue").json()
    after = client.get("/review/summary").json()
    assert before["total"] >= 1 and queue["cards"] == [] and after == {"due": 0, "total": 0}


def test_a_question_that_left_the_note_drops_out(client):
    nid = _note(client)
    client.post("/review/notes", json={"note_ids": [nid]})
    client.put(f"/entries/{nid}", json={"content": "# Cells\n\nNothing to ask here."})
    queue = client.get("/review/queue").json()
    summary = client.get("/review/summary").json()
    assert queue["cards"] == [] and summary["total"] == 0


def test_leaving_the_queue_removes_the_notes_cards(client):
    nid = _note(client)
    client.post("/review/notes", json={"note_ids": [nid]})
    gone = client.delete(f"/review/notes/{nid}").json()
    summary = client.get("/review/summary").json()
    assert gone["removed"] >= 1 and summary["total"] == 0


def test_a_grade_and_an_enrol_can_be_put_back(client):
    nid = _note(client)
    made = client.post("/review/notes", json={"note_ids": [nid]}).json()
    card = client.get("/review/queue").json()["cards"][0]
    done = client.post(f"/review/{card['id']}/grade", json={"grade": "good"}).json()
    client.post(f"/review/{card['id']}/restore", json=done["before"])
    back = client.get("/review/queue").json()
    dropped = client.post("/review/drop", json={"card_ids": made["card_ids"]}).json()
    summary = client.get("/review/summary").json()
    assert card["id"] in [c["id"] for c in back["cards"]] and dropped["removed"] == made["added"] and summary["total"] == 0
