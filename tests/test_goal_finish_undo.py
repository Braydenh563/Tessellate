"""The owner, 2026-12-06: "I pressed finish on a goal and it dissappeared but I cant undo or ctrl z it".
Finish and Reopen in the Goals tab go through `setDone`, which offers Undo (toast and Ctrl+Z, `offerUndo`
pushes onto the undo stack) and says where a finished goal went; the API sets a goal back with done false."""

from __future__ import annotations

import re

from tests._app_js import frontend_text

GOALS = frontend_text("goals-view.js")


def _body(name: str) -> str:
    start = GOALS.index(f"async function {name}(")
    return GOALS[start:GOALS.index("\n  }\n", start)]


def test_finish_and_reopen_both_go_through_set_done():
    assert re.search(r'label: "ph:flag-checkered Finish".*run: \(\) => setDone\(goal, true\)', GOALS)
    assert re.search(r'label: "ph:arrow-counter-clockwise Reopen", run: \(\) => setDone\(goal, false\)', GOALS)
    assert not re.search(r'PATCH", \{ done: (?:true|false) \}\), "(?:finish|reopen) that"\)', GOALS)


def test_set_done_offers_undo_and_names_where_it_went():
    body = _body("setDone")
    assert "offerUndo(" in body
    assert "flip(!done)" in body and "flip(done)" in body
    assert "Show, Finished" in body


def test_a_finished_goal_reopens_through_the_api(client):
    made = client.post("/goals", json={"title": "Run 5k", "kind": "goal"}).json()
    assert client.patch(f"/goals/{made['id']}", json={"done": True}).status_code == 200
    assert made["id"] not in [g["id"] for g in client.get("/goals?state=open").json()["goals"]]
    assert made["id"] in [g["id"] for g in client.get("/goals?state=done").json()["goals"]]
    assert client.patch(f"/goals/{made['id']}", json={"done": False}).status_code == 200
    assert made["id"] in [g["id"] for g in client.get("/goals?state=open").json()["goals"]]


def test_use_again_copies_the_steps_unticked_with_undo():
    body = _body("useAgain")
    assert 'label: "ph:copy Use again"' in GOALS and "run: () => useAgain(goal)" in GOALS
    assert "map((item) => ({ text: item.text }))" in body  # every step unticked
    assert "target_date" not in body  # an old target day would be past
    assert "offerUndo(" in body and "DELETE" in body


def test_a_copy_through_the_api_is_open_with_steps_unticked(client):
    made = client.post("/goals", json={"title": "Trip", "kind": "list", "items": [{"text": "Pack", "done": True}]}).json()
    client.patch(f"/goals/{made['id']}", json={"done": True})
    copy = client.post("/goals", json={"title": "Trip (again)", "kind": "list", "items": [{"text": "Pack"}]}).json()
    assert [i["done"] for i in copy["items"]] == [False]
    assert copy["id"] in [g["id"] for g in client.get("/goals?state=open").json()["goals"]]
