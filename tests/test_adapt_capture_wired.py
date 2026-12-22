"""Capture defaults are wired (L-general-2322): learned from the person's saves and moves, offered, removable."""

from tessellate.ai import adapt, adapt_capture
from tests._clock import SUITE_LOCAL


NONE = {"category": None, "tags": []}


def _save(client, content="A note about the standup", **extra):
    return client.post("/entries", json={"content": content, **extra})


def _guess(client):
    rows = client.get("/adapt/capture/guess").json()
    assert all(r["why"] for r in rows)
    values = [r["id"].partition(":") for r in rows]
    return {"category": next((v for k, _, v in values if k == "category"), None), "tags": [v for k, _, v in values if k == "tag"]}


def test_chosen_category_and_tags_become_defaults_with_a_why(client):
    for _ in range(3):
        saved = _save(client, category="Work", tags=["standup"])
        assert saved.status_code == 201
    g = _guess(client)
    assert g["category"] == "Work"
    assert g["tags"] == ["standup"]


def test_a_split_history_guesses_no_category(client):
    for name in ("Work", "Home", "Work", "Home"):
        _save(client, category=name)
    assert _guess(client)["category"] is None


def test_a_kept_guess_is_not_counted_again(client, app_state):
    _save(client, guessed=["category:Work", "tag:standup"])
    assert _guess(client) == NONE


def test_a_category_left_at_save_is_taken_a_tag_offer_never_is(client):
    """The owner's "Dentist appointment Tuesday" was saved with #portugal #harbor #books: an offer is not a default."""
    #: A chip names what the notebook has: a name nothing has is dropped now, not made (test_adapt_learns_right).
    _save(client, content="The one they were guessed from", category="Work", tags=["standup"])
    taken = _save(client, content="Dentist appointment Tuesday", guessed=["category:Work", "tag:standup"]).json()
    assert taken["category"] == "Work" and taken["tags"] == []
    own = _save(client, content="Another one", category="Home", guessed=["category:Work"]).json()
    assert own["category"] == "Home"


def test_a_tag_is_offered_only_when_most_recent_notes_carry_it(client):
    for _ in range(3):
        _save(client, category="Work", tags=["portugal"])
    assert _guess(client)["tags"] == ["portugal"]
    for _ in range(3):
        _save(client, category="Work", tags=["harbor"])
    for _ in range(2):
        _save(client, category="Work")
    assert _guess(client)["tags"] == [], "3 of 8 notes is no habit, however often it was used"


def test_untagged_notes_the_app_filed_count_against_a_tag(client):
    """They recorded nothing, so a tag on the only two tagged notes stayed "most recent notes" for good."""
    for _ in range(2):
        _save(client, category="Work", tags=["work"])
    for i in range(4):
        _save(client, content=f"Plain note {i}")
    assert _guess(client)["tags"] == []


def test_a_note_moved_by_hand_is_not_a_new_note_to_the_tag_habit(client):
    ids = [_save(client, tags=["work"]).json()["id"] for _ in range(2)]
    for i in ids * 2:
        for category in ("Home", "Work"):
            moved = client.put(f"/entries/{i}", json={"category": category})
            assert moved.status_code == 200
    assert _guess(client)["tags"] == ["work"]


def test_two_tags_that_both_go_on_most_notes_are_both_offered(client):
    for _ in range(3):
        _save(client, tags=["work", "standup"])
    assert sorted(_guess(client)["tags"]) == ["standup", "work"]


def test_private_notes_and_the_switch_teach_nothing(client):
    for _ in range(3):
        _save(client, category="Work", tags=["secret"], private=True)
    assert _guess(client) == NONE
    client.put("/adapt/switch", json={"on": False})
    for _ in range(3):
        _save(client, category="Work", tags=["standup"])
    client.put("/adapt/switch", json={"on": True})
    assert _guess(client) == NONE
    adapt.set_on(True)


def test_moving_a_note_teaches_the_new_category(client):
    ids = [_save(client, guessed=["category:Home"]).json()["id"] for _ in range(3)]
    for i in ids:
        moved = client.put(f"/entries/{i}", json={"category": "Work"})
        assert moved.status_code == 200
    assert _guess(client)["category"] == "Work"


def test_removing_a_chip_stops_it(client):
    for _ in range(3):
        _save(client, category="Work", tags=["standup"])
    taken = client.post("/adapt/capture/removed", json={"id": "tag:standup"})
    assert taken.status_code == 200
    assert _guess(client)["tags"] == []
    client.post(f"/adapt/undo/{taken.json()['undo']}")
    assert _guess(client)["tags"] == ["standup"]


def test_a_category_that_is_gone_is_not_guessed(client, app_state):
    from tessellate.core import deps

    now = SUITE_LOCAL
    for _ in range(3):
        adapt_capture.record_filed(deps.get_config().data_dir, "Nowhere", [], now)
    assert _guess(client)["category"] is None


def test_the_adapt_page_lists_edits_removes_resets_and_undoes(client):
    for _ in range(3):
        _save(client, category="Work", tags=["standup"])
    src = next(s for s in client.get("/adapt").json()["sources"] if s["id"] == "capture")
    assert {i["id"] for i in src["items"]} == {"category:Work", "tag:standup"}
    assert src["can_edit"] and src["can_remove"] and src["can_reset"]
    client.patch("/adapt/capture/tag:standup", json={"text": "daily"})
    assert _guess(client)["tags"] == ["daily"]
    undo = client.delete("/adapt/capture/tag:daily").json()["undo"]
    assert _guess(client)["tags"] == []
    client.post(f"/adapt/undo/{undo}")
    assert _guess(client)["tags"] == ["daily"]
    changed = client.post("/adapt/capture/reset").json()["changed"]
    assert changed == 2
    assert _guess(client) == NONE
