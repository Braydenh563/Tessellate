"""What feeds Adapt to me: the person's own choices, never a private note's, never at the cost of the action."""

from __future__ import annotations

from datetime import datetime, timezone

import pytest

from tessellate.ai import adapt_answers_use, adapt_capture, adapt_store
from tessellate.core import deps, events
from tessellate.entry import tidy
from tests._clock import pin_clock

NOW = datetime(2026, 12, 21, 9, tzinfo=timezone.utc)
SOON = "2027-01-04T09:00:00+00:00"


def _save(client, content="A note about the standup", **extra):
    made = client.post("/entries", json={"content": content, **extra})
    assert made.status_code == 201, made.text
    return made.json()


def _guess(client, **headers):
    return [row["id"] for row in client.get("/adapt/capture/guess", headers=headers).json()]


def _filed_at_home(client):
    """Three notes that taught nothing, and a "Work" to move them to."""
    client.post("/categories", json={"name": "Home"})
    client.post("/categories", json={"name": "Work"})
    ids = [_save(client, f"note {i}", guessed=["category:Home"])["id"] for i in range(3)]
    assert _guess(client) == []
    return ids


# --- guesses that no longer hold -------------------------------------------------------


def test_a_guessed_category_deleted_before_save_is_not_made_again(client):
    for _ in range(3):
        _save(client, category="Work", tags=["standup"])
    guessed = _guess(client)
    work = next(c["id"] for c in client.get("/categories").json() if c["name"] == "Work")
    answer = client.delete(f"/categories/{work}")
    assert answer.status_code == 200
    late = _save(client, "late", guessed=guessed)
    assert late["category"] != "Work" and late["tags"] == [], "a tag offer not pressed is not taken"
    left = client.get("/categories").json()
    assert "Work" not in {c["name"] for c in left}


def test_a_guessed_tag_nothing_has_is_dropped(client):
    assert _save(client, guessed=["tag:gone"])["tags"] == []


def test_a_default_the_person_renamed_is_kept_although_no_note_has_it_yet(client):
    for _ in range(3):
        _save(client, tags=["standup"])
    client.patch("/adapt/capture/tag:standup", json={"text": "daily"})
    assert _guess(client) == ["tag:daily"]
    assert _save(client, guessed=["tag:daily"])["tags"] == [], "offered, and added only by a press"


# --- private notes ---------------------------------------------------------------------


def test_a_private_note_takes_no_guess(client, unlocked_vault):
    for _ in range(3):
        _save(client, category="Work", tags=["standup"])
    note = _save(client, "secret", private=True, guessed=["category:Work", "tag:standup"])
    assert note["category"] == "Uncategorised" and note["tags"] == []


def test_a_private_space_is_offered_no_guess(client, unlocked_vault, monkeypatch):
    from tessellate.entry import private_space

    for _ in range(3):
        _save(client, category="Work", tags=["standup"])
    assert _guess(client)
    monkeypatch.setattr(private_space, "is_private_space", lambda session, space: True)
    assert _guess(client) == []


@pytest.mark.parametrize("path", ["complete", "put"])
def test_a_private_notes_reminder_teaches_no_hour(client, unlocked_vault, monkeypatch, path):
    monkeypatch.setattr(adapt_answers_use, "_now", lambda tz=0: NOW)
    pin_clock(monkeypatch, NOW)  # `SOON` is ahead of it whatever day this runs
    secret, plain = _save(client, "secret pills", private=True)["id"], _save(client, "open pills")["id"]

    def tick(entry_id):
        made = client.post("/reminders", json={"text": "pill", "due_at": SOON, "entry_id": entry_id}).json()
        done = client.post(f"/reminders/{made['id']}/complete") if path == "complete" else client.put(f"/reminders/{made['id']}", json={"done": True})
        assert done.status_code == 200

    for _ in range(3):
        tick(secret)
    answer = client.get("/adapt/reminder-hours")
    assert answer.json() == {"hours": []}
    for _ in range(3):
        tick(plain)
    answer = client.get("/adapt/reminder-hours")
    assert len(answer.json()["hours"]) == 1


def test_a_suggestion_about_a_private_note_paces_nothing(client, unlocked_vault):
    from tessellate.ai import learning

    note = _save(client, "secret", private=True)["id"]
    with deps.get_db().session() as session:
        learning.record(session, kind="dismiss_resurface", subject={"entry_id": note})
        session.commit()
        assert adapt_store.read(deps.get_config().data_dir, "pacing", {}) == {}
        learning.record(session, kind="dismiss_resurface", subject={"entry_id": _save(client, "open")["id"]})
        session.commit()
    assert len(adapt_store.read(deps.get_config().data_dir, "pacing", {})["events"]) == 1


# --- whose move it was -----------------------------------------------------------------


def test_the_persons_own_moves_teach(client):
    ids = _filed_at_home(client)
    client.put(f"/entries/{ids[0]}", json={"category": "Work"})
    client.post("/categories/move", json={"entry_ids": ids[1:], "category": "Work"})
    assert _guess(client) == ["category:Work"]


def test_undoing_a_move_teaches_nothing(client):
    ids = _filed_at_home(client)
    client.post("/categories/move", json={"entry_ids": ids, "category": "Work", "user_filed": True})
    assert _guess(client) == []


def test_a_tidy_run_nobody_pressed_teaches_nothing(client):
    ids = _filed_at_home(client)
    with deps.get_db().session() as session, events.acting_as(tidy.ACTOR):
        tidy._apply_move(session, [{"id": f"move:{i}", "change": "Move to Work"} for i in ids])
        session.commit()
    assert _guess(client) == []


@pytest.mark.parametrize("pressed", [True, False])
def test_a_tidy_proposal_teaches_only_when_the_person_accepted_it(client, monkeypatch, pressed):
    ids = _filed_at_home(client)
    found = [{"id": f"move:{i}", "change": "Move to Work", "selectable": True, "selected": True} for i in ids]
    monkeypatch.setattr(tidy, "rows", lambda session, key, level=None: found)
    chosen = [row["id"] for row in found]
    if pressed:
        answer = client.post("/tidy/uncategorised/apply", json={"ids": chosen})
        assert answer.json()["applied"] == 3
    else:
        with deps.get_db().session() as session:
            assert tidy.apply(session, "uncategorised", chosen)["applied"] == 3
    assert _guess(client) == (["category:Work"] if pressed else [])


def test_the_agents_edits_teach_nothing(client):
    from tessellate.ai.tools import tool_write

    ids = _filed_at_home(client)
    with deps.get_db().session() as session:
        for i in ids:
            tool_write._edit_note(session, {"note_id": i, "id": i, "category": "Work"})
        session.commit()
    assert _guess(client) == []


# --- learning never costs the action ---------------------------------------------------


@pytest.fixture()
def full_disk(client, monkeypatch):
    def boom(*_args, **_kwargs):
        raise OSError("disk full")

    monkeypatch.setattr(adapt_store, "write", boom)


def test_a_store_that_cannot_be_written_costs_no_action(client, full_disk, monkeypatch):
    pin_clock(monkeypatch, NOW)
    made = [client.post("/reminders", json={"text": "pill", "due_at": SOON}).json()["id"] for _ in range(2)]
    answer = client.put(f"/reminders/{made[0]}", json={"done": True})
    assert answer.status_code == 200
    answer = client.post(f"/reminders/{made[1]}/complete")
    assert answer.status_code == 200
    answer = client.post("/usage", json={"features": ["home:tab:notes"]})
    assert answer.json() == {"counted": 1}
    note = _save(client, category="Work", tags=["standup"])
    answer = client.put(f"/entries/{note['id']}", json={"category": "Home"})
    assert answer.status_code == 200


def test_a_chat_turn_survives_a_store_that_cannot_be_written(client, full_disk):
    from tessellate.ai import chat_directives

    turn = chat_directives.begin("shorter answers please", [], None, learns=True)
    assert turn.keys == ["brief"]
    assert chat_directives.begin("Undo that default", [], None, learns=True).reply


def test_the_store_fixture_is_what_the_app_writes_through(app_state):
    """The two tests above mean nothing if the stores stop going through `adapt_store.write`."""
    assert adapt_capture.record_filed(app_state.data_dir, "Work", [], NOW)
    assert adapt_store.read(app_state.data_dir, "capture", {})["filed"]
