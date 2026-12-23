"""The Guide leads acting on several notes with selecting them (L-general-4813)."""

import pytest

from tessellate.ai import help_chat


@pytest.mark.parametrize("question, lead", [
    ("how do I tag several notes at once?", "To add a tag to many notes at once, press Select in Notes"),
    ("how can I add a tag to multiple notes?", "To add a tag to many notes at once, press Select in Notes"),
    ("how do I delete several notes?", "Select ticks notes to move, tag or delete together"),
    ("how do I move several notes at once?", "Select ticks notes to move, tag or delete together"),
])
def test_the_answer_opens_on_select(question, lead):
    content = help_chat.offline_answer(question)["content"]
    assert content.startswith(lead), content
