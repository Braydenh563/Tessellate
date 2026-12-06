"""Characterisation of tool_handoff.validate_run_skill beyond test_run_skill (complexity seed L-world-class-916)."""

from __future__ import annotations

import pytest

from tessellate.ai import skills, tools
from tessellate.core import deps


def _save(skill: dict) -> None:
    config = deps.get_config()
    config.set_preference("skills", [*skills.stored(config), skill])


def _topic():
    _save(
        {
            "name": "Topic digest",
            "prompt": "About {{topic}} and {{depth}}.",
            "inputs": [{"name": "topic", "required": True}, {"name": "depth", "label": "How deep?", "required": True}],
        }
    )


def test_a_held_back_skill_is_refused_with_the_reason(app_state, monkeypatch):
    _topic()
    monkeypatch.setattr(skills, "held_back_reason", lambda config, name: "it is too big.")
    with pytest.raises(tools.ToolError) as exc:
        tools.validate_run_skill({"name": "Topic digest", "inputs": {"topic": "a", "depth": "b"}})
    assert str(exc.value) == (
        "“Topic digest” needs a larger model than the one in use: it is too big. "
        "Do the job step by step with your tools instead, or say so."
    )


def test_every_missing_input_is_named_with_its_label(app_state):
    _topic()
    with pytest.raises(tools.ToolError) as exc:
        tools.validate_run_skill({"name": "Topic digest", "inputs": {"topic": "  "}})
    assert str(exc.value) == (
        "“Topic digest” needs topic (topic?), depth (How deep?). Pass them in `inputs`, or ask the user with ask_user first."
    )


def test_values_are_stripped_clipped_and_listed_in_the_label(app_state):
    _topic()
    long = "x" * (skills.MAX_INPUT_VALUE + 50)
    event = tools.validate_run_skill({"name": "Topic digest", "inputs": {"topic": " beans ", "depth": long, "zzz": "no"}})
    assert event["inputs"] == {"topic": "beans", "depth": "x" * skills.MAX_INPUT_VALUE}
    assert event["label"] == f"ph:lightning Running “Topic digest”, beans, {'x' * skills.MAX_INPUT_VALUE}"
    assert event["type"] == "run_skill" and event["skill"] == "Topic digest"


@pytest.mark.parametrize("raw", [["a"], "not json", "[1]", 5, None])
def test_inputs_that_are_not_an_object_count_as_none(app_state, raw):
    _topic()
    with pytest.raises(tools.ToolError) as exc:
        tools.validate_run_skill({"name": "Topic digest", "inputs": raw})
    assert "needs topic (topic?), depth (How deep?)" in str(exc.value)


def test_no_inputs_declared_gives_a_bare_label(app_state):
    _save({"name": "Plain one", "prompt": "Do it."})
    event = tools.validate_run_skill({"name": "Plain one", "inputs": {"x": "y"}})
    assert event["inputs"] == {} and event["label"] == "ph:lightning Running “Plain one”"
    assert event["changes_notes"] is False


def test_an_unknown_name_with_no_skills_says_none_are_saved(app_state, monkeypatch):
    monkeypatch.setattr(skills, "catalog", lambda *a, **k: [])
    with pytest.raises(tools.ToolError) as exc:
        tools.validate_run_skill({"name": "x" * 500})
    msg = str(exc.value)
    assert msg.endswith("There are none saved. Call list_skills to see them, or don't run one.")
    assert "x" * 500 not in msg
