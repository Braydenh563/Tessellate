"""An Undo in Adapt to me takes back its own change and nothing else, and its token is never handed out twice."""

from __future__ import annotations

from datetime import datetime
from urllib.parse import quote

import pytest

from tessellate.ai import adapt, adapt_answers, adapt_capture, adapt_home, adapt_pacing, adapt_store
from tessellate.core import clock, deps
from tests._clock import pin_clock

NOW = datetime(2026, 12, 21, 9, 0)


@pytest.fixture(autouse=True)
def _one_clock(monkeypatch):
    """What is written here is dated NOW, and the app reads the same moment: use fades with the days."""
    pin_clock(monkeypatch, NOW)
    monkeypatch.setattr(clock, "wall", lambda: NOW)


def _save(client, content="A note about the standup", **extra):
    return client.post("/entries", json={"content": content, **extra})


def _ids(client, source):
    return {i["id"] for i in next(s for s in client.get("/adapt").json()["sources"] if s["id"] == source)["items"]}


def _tune(client):
    return client.get("/preferences").json()["word_tune"]


@pytest.mark.parametrize("order", [(0, 1), (1, 0)])
def test_two_added_words_undone_in_either_order_leave_none(client, order):
    tokens = [client.post("/adapt/words", json={"text": w}).json()["undo"] for w in ("alpha", "beta")]
    client.post(f"/adapt/undo/{tokens[order[0]]}")
    assert set(_tune(client)) == {("alpha", "beta")[order[1]]}
    client.post(f"/adapt/undo/{tokens[order[1]]}")
    assert _tune(client) == {}


def test_undoing_a_step_keeps_the_step_after_it(client):
    client.post("/adapt/words", json={"text": "alpha"})
    first = client.post("/adapt/words/alpha/adjust", json={"step": 1}).json()["undo"]
    client.post("/adapt/words/alpha/adjust", json={"step": 1})
    client.post(f"/adapt/undo/{first}")
    assert _tune(client)["alpha"] == pytest.approx(1.6)


def test_undoing_an_add_after_the_word_was_renamed_does_not_bring_it_back(client):
    add = client.post("/adapt/words", json={"text": "alpha"}).json()["undo"]
    rename = client.patch("/adapt/words/alpha", json={"text": "gamma"}).json()["undo"]
    client.post(f"/adapt/undo/{rename}")
    client.post(f"/adapt/undo/{add}")
    assert _tune(client) == {}


def test_undoing_a_chip_keeps_what_was_learned_after_it(client):
    for _ in range(3):
        _save(client, tags=["one"])
    token = client.post("/adapt/capture/removed", json={"id": "tag:one"}).json()["undo"]
    for _ in range(6):  # "two" on 6 of 9 notes: a habit, so it is listed
        _save(client, category="Work", tags=["one", "two"])
    client.post(f"/adapt/undo/{token}")
    #: "one" is on every note, so the list shows it with the removal or without: the removal itself must be gone.
    assert adapt_capture._data(deps.get_config().data_dir)["removed"] == []
    assert _ids(client, "capture") == {"category:Work", "tag:one", "tag:two"}


@pytest.mark.parametrize("order", [(0, 1), (1, 0)])
def test_two_tags_of_the_same_notes_removed_and_put_back_in_either_order(client, order):
    for _ in range(3):
        _save(client, category="Work", tags=["one", "two"])
    start = adapt_capture.guess(deps.get_config().data_dir, NOW)
    tokens = [client.delete(f"/adapt/capture/tag:{t}").json()["undo"] for t in ("one", "two")]
    client.post(f"/adapt/undo/{tokens[order[0]]}")
    assert _ids(client, "capture") == {"category:Work", f"tag:{('one', 'two')[order[0]]}"}
    client.post(f"/adapt/undo/{tokens[order[1]]}")
    assert adapt_capture.guess(deps.get_config().data_dir, NOW) == start


def test_pacing_answers_and_home_undo_only_their_own_change(client):
    data = deps.get_config().data_dir
    for kind in ("link", "merge"):
        for _ in range(3):
            adapt_pacing.record(data, kind, "less", NOW)
    first = client.delete("/adapt/pacing/link").json()["undo"]
    second = client.delete("/adapt/pacing/merge").json()["undo"]
    client.post(f"/adapt/undo/{first}")
    assert _ids(client, "pacing") >= {"link"} and "merge" not in _ids(client, "pacing")
    client.post(f"/adapt/undo/{second}")
    assert _ids(client, "pacing") >= {"link", "merge"}

    for _ in range(3):
        adapt_answers.record_ask(data, "shorter", NOW)
    token = client.post("/adapt/answers/reset").json()["undo"]
    adapt_answers.record_reminder(data, "done", NOW)
    client.post(f"/adapt/undo/{token}")
    assert adapt_answers.default_style(data) == "shorter"
    assert len(adapt_store.read(data, "answers", {})["times"]) == 1

    for _ in range(4):
        adapt_home.record_use(data, "widget", "streak", NOW)
    token = client.delete("/adapt/home/widget:streak").json()["undo"]
    for _ in range(4):
        adapt_home.record_use(data, "widget", "tasks", NOW)
    client.post(f"/adapt/undo/{token}")
    assert _ids(client, "home") == {"widget:streak", "widget:tasks"}


def test_two_held_widgets_let_go_come_back_in_either_order(client):
    client.put("/preferences", json={"dashboard_layout": {"locked": ["streak", "tasks"]}})
    first = client.delete("/adapt/home/lock:streak").json()["undo"]
    second = client.delete("/adapt/home/lock:tasks").json()["undo"]
    client.post(f"/adapt/undo/{first}")
    assert _ids(client, "home") == {"lock:streak"}
    client.post(f"/adapt/undo/{second}")
    assert _ids(client, "home") == {"lock:streak", "lock:tasks"}


def test_an_undo_token_is_never_handed_out_again():
    #: Far past the 50 kept: an evicted undo's memory address was the next one's token.
    tokens = [adapt.keep_undo(lambda _session, i=i: i) for i in range(400)]
    assert len(set(tokens)) == len(tokens)


def test_a_name_with_a_slash_can_be_edited_adjusted_and_removed(client):
    for _ in range(3):
        _save(client, category="Work/Home", tags=["a/b"])
    held = _ids(client, "capture")
    assert "category:Work/Home" in held
    tag = next(i for i in held if i.startswith("tag:"))
    answer = client.patch("/adapt/capture/" + quote(tag, safe=""), json={"text": "daily"})
    assert answer.status_code == 200
    gone = client.delete("/adapt/capture/" + quote("category:Work/Home", safe=""))
    assert gone.status_code == 200 and gone.json()["undo"]
    assert "category:Work/Home" not in _ids(client, "capture")
    #: The adjust route answers for itself (this source has no more or less), not with a 404 or 405 of the router.
    stepped = client.post("/adapt/capture/" + quote("category:Work/Home", safe="") + "/adjust", json={"step": 1})
    assert stepped.status_code == 422 and "turned up" in stepped.json()["detail"]


def test_the_fixed_adapt_routes_still_answer(client):
    answer = client.get("/adapt/capture/guess")
    assert answer.status_code == 200
    answer = client.get("/adapt/home/view")
    assert answer.status_code == 200
    answer = client.post("/adapt/capture/removed", json={"id": "tag:x"})
    assert answer.status_code == 200
    answer = client.post("/adapt/group/writing/reset")
    assert answer.json()["changed"] == 0
    answer = client.post("/adapt/capture/reset")
    assert answer.status_code == 200
    answer = client.post("/adapt/undo/nothing")
    assert answer.status_code == 404


def test_undo_of_less_of_this_takes_the_press_back_and_no_other(client):
    """The opposite press as Undo left two words in the count: three undone presses still made a quiet hour."""
    first = client.post("/adapt/signal", json={"kind": "merge", "action": "less"}).json()
    client.post("/adapt/signal", json={"kind": "link", "action": "more"})
    undone = client.post(f"/adapt/undo/{first['undo']}")
    assert undone.status_code == 200
    assert _ids(client, "pacing") == {"link"}
