"""Source text: the finish toast's undo is wired in goals-view.js; the test reads that a finish offers undo and that the menu call stays in load order, which needs a browser to drive.

The owner, 2026-12-06: "I pressed finish on a goal and it dissappeared but I cant undo or ctrl z it".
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
    finished = client.patch(f"/goals/{made['id']}", json={"done": True})
    assert finished.status_code == 200
    assert made["id"] not in [g["id"] for g in client.get("/goals?state=open").json()["goals"]]
    assert made["id"] in [g["id"] for g in client.get("/goals?state=done").json()["goals"]]
    reopened = client.patch(f"/goals/{made['id']}", json={"done": False})
    assert reopened.status_code == 200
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


def test_what_was_just_made_is_never_behind_the_show_filter():
    """There is no "open" option in Show (All, Goals, Lists, Finished); `value = "open"` left it blank.
    Use again, New goal and New list share the step (hunt-daily 1222: a goal made in Finished was not shown)."""
    start = GOALS.index("function showKind(")
    body = GOALS[start:GOALS.index("\n  }\n", start)]
    assert '$("goals-show").value = goalsView.kind = ""' in body and 'goalsView.state = "open"' in body
    assert '.value = "open"' not in body
    assert "showKind(goal.kind, goal.term)" in _body("useAgain") and "showKind(kind)" in _body("makeOne")
    assert 'showKind("goal", made.term)' in GOALS


def test_a_prompt_dialog_leaves_enter_and_escape_in_the_date_panel_alone():
    """The typed phrase, a picked day and the calendar opener all take Enter; the dialog's capture
    listener used to save the unchanged day first, and an Escape that shut the calendar cancelled the dialog."""
    from tests._app_js import app_js_text

    text = app_js_text()
    start = text.index("function promptDialog(")
    body = text[start:text.index("\nfunction ", start + 10)]
    assert 'closest?.(".timeline-monthpop")' in body
    assert "if (inPanel ||" in body and body.index("if (inPanel ||") < body.index("accept();")


def test_an_empty_open_list_says_what_was_finished(client):
    """Finishing the only goal answered "No goals or lists yet" (a first-time tester, 2026-12-27)."""
    goal = client.post("/goals", json={"title": "Fire the kiln", "kind": "goal"}).json()
    first = client.get("/goals").json()
    client.patch(f"/goals/{goal['id']}", json={"done": True})
    after = client.get("/goals").json()
    assert (first["finished"], after["finished"], after["goals"]) == (0, 1, [])
