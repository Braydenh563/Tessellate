"""The Guide leads acting on several notes with selecting them (L-general-4813)."""

import pytest

from tessellate.ai import help_chat


@pytest.mark.parametrize("question, lead", [
    ("how do I tag several notes at once?", "Select ticks notes to move, tag or delete together"),
    ("how can I add a tag to multiple notes?", "Select ticks notes to move, tag or delete together"),
    ("how do I delete several notes?", "Select ticks notes to move, tag or delete together"),
    ("how do I move several notes at once?", "Select ticks notes to move, tag or delete together"),
])
def test_the_answer_opens_on_select(question, lead):
    content = help_chat.offline_answer(question)["content"]
    assert content.startswith(lead), content
    if "tag" in question:
        assert "To add or remove a tag on all of them, press Tags in the selection bar" in content.split("\n\n")[0], content
