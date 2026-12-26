"""Source text: the new-goal dialog is markup and a script; its look is measured in the app, not asserted (the owner, 2026-12-13: "the new goal popup should be a little more detailed with optional things like term and such").

New goal opens a sheet with a name, an optional term and target day and first steps; New list keeps the bare name prompt.
Repeat is not on it: only a list repeats (`goal_repeat.set_repeat`), and a list keeps the simple prompt.
"""

from __future__ import annotations

import re
from pathlib import Path

from tests._app_js import frontend_text

ROOT = Path(__file__).resolve().parents[1]
HTML = (ROOT / "frontend" / "index.html").read_text(encoding="utf-8")
GOALS = frontend_text("goals-view.js")
CSS = (ROOT / "frontend" / "css" / "goals-lazy.css").read_text(encoding="utf-8")


def _host() -> str:
    start = HTML.index('<sheet-host id="goal-new-dialog"')
    return HTML[start:HTML.index("</sheet-host>", start)]


def test_the_dialog_is_a_sheet_host_with_a_labelled_field_each():
    host = _host()
    for field in ("goal-new-name", "goal-new-term", "goal-new-date"):
        assert re.search(rf'<label for="{field}">', host), field
        assert f'id="{field}"' in host
    assert 'id="goal-new-name"' in host and "required" in host.split('id="goal-new-name"')[1].split(">")[0]
    assert 'type="date"' in host, "the date field recipe is enhanced from a plain date input"
    assert '<form id="goal-new-form"' in host and 'type="submit"' in host
    assert 'data-close-dialog="goal-new-dialog"' in host
    for term in ("short", "medium", "long", "someday"):
        assert f'value="{term}"' in host
    assert 'id="goal-new-steps"' in host and 'id="goal-new-add-step"' in host
    assert "repeat" not in host.lower(), "a goal does not repeat"


def test_it_is_a_surface_and_a_sheet_kind():
    assert 'data-surface="goalNew"' in HTML
    assert '"goal-new-dialog": "sheet"' in (ROOT / "tests" / "test_ui_recipes.py").read_text(encoding="utf-8")


def test_new_goal_opens_it_and_new_list_keeps_the_prompt():
    assert 'promptDialog("Name the list"' in GOALS and '"Name the goal"' not in GOALS
    assert 'surfaceBuild("goalNew")' in GOALS
    assert "newGoalDialog()" in GOALS
    start = GOALS.index("function newGoalDialog(")
    body = GOALS[start:GOALS.index("function initGoalsView")]
    assert "showModal()" in body and "$(\"goal-new-name\").focus()" in body
    assert "term: " in body and "target_date: " in body and "items }" in body
    assert 'send("", "POST"' in body
    assert "style." not in body.replace("el.style", ""), "no inline style"


def test_steps_add_and_remove_and_enter_submits():
    assert "function addStepRow(" in GOALS
    assert 'aria-label", "Remove step"' in GOALS or "Remove step" in GOALS
    assert '"submit"' in GOALS, "the form's submit (Enter) creates the goal"


def test_the_stylesheet_has_the_step_row_and_no_hex_colours():
    assert ".goal-new-step" in CSS
    block = CSS[CSS.index(".goal-new-step"):]
    assert not re.search(r"#[0-9a-fA-F]{3,6}\b", block)


def test_a_goal_made_with_term_day_and_steps_round_trips(client):
    made = client.post("/goals", json={"title": "Learn Spanish", "kind": "goal", "term": "long", "target_date": "2027-06-01",
                                       "items": [{"text": "Vocab"}, {"text": "Verbs"}]})
    assert made.status_code == 201, made.text
    body = made.json()
    assert body["term"] == "long" and body["target_date"] == "2027-06-01"
    assert [i["text"] for i in body["items"]] == ["Vocab", "Verbs"]
    listed = client.get("/goals").json()["goals"]
    assert any(g["id"] == body["id"] and g["term"] == "long" and len(g["items"]) == 2 for g in listed)


def test_a_goal_cannot_repeat(client):
    reply = client.post("/goals", json={"title": "x", "kind": "goal", "repeat": "daily"})
    assert reply.status_code == 422


def test_a_close_button_in_a_sheet_built_later_still_closes_it():
    #: Owner, 2026-12-13: the New goal x did nothing. Its sheet is built from a template on first open,
    #: after the page bound its close buttons, so the closers are one delegated listener now.
    find = frontend_text("spaces-find.js")
    assert 'event.target.closest?.("[data-close-dialog]")' in find
    assert 'document.querySelectorAll("[data-close-dialog]")' not in find
