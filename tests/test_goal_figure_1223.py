"""L-general-3070: a figure said for a goal says where it goes."""

from __future__ import annotations

from tests.test_chat_quiz_route_l283 import _chat


def test_a_figure_for_a_goal_says_goals_keep_steps(client):
    client.post("/goals", json={"title": "Running", "steps": ["shoes"]})
    said = _chat(client, "log 12 km on my running goal")["text"]
    assert "Your Running goal keeps steps, not figures." in said, said
    assert "counter for running km with 12 today" in said, said


def test_a_counter_with_no_goal_says_nothing_about_goals(client):
    assert "goal" not in _chat(client, "log 12 swimming")["text"]
