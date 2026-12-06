"""A checkbox line is a task everywhere, so the Questions view never lists one (L-general-136).

`- [ ] Is this a todo?` was listed as a question showing "[ ] Is this a todo?", while the view's own empty state
says a to-do is not a question. One classifier (`ai/line_kind.py`) now serves facts, act_steps, composer_ages
and chat_pool, .
"""
from tessellate.ai import facts, line_kind

NOTE = (
    "Planning\n- [ ] Is this a todo?\n- [x] Did I call the dentist?\n- Why is the sky blue?\n"
    "- [ ] I think the sun is warm today\nSomething else I wonder about the raised bed."
)


def test_the_classifier_names_each_kind():
    assert line_kind.kind("- [ ] call") == "open_task"
    assert line_kind.kind("  * [x] call") == "done_task"
    assert line_kind.kind("1. a step") == "item" and line_kind.kind("- a bullet") == "item"
    assert line_kind.kind("plain words") == "text"


def test_a_checkbox_line_is_not_a_question_or_a_claim():
    found = facts.candidates(NOTE)
    texts = [item.text for item in found]
    assert not any("[" in text for text in texts)
    assert "todo" not in " ".join(texts) and "dentist" not in " ".join(texts)
    assert [item.kind for item in found] == ["question", "question"]


def test_the_span_still_reads_exactly_and_a_plain_bullet_question_stays():
    for item in facts.candidates(NOTE):
        assert NOTE[item.start : item.end] == item.text
        assert "[" not in item.text
    assert "- Why is the sky blue?" in [item.text for item in facts.candidates(NOTE)]
