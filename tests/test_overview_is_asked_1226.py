""""Give me an overview of my finances" was offered "give a person a nickname" (audit 1222 C1): it asks."""

from __future__ import annotations

import pytest

from tessellate.ai import composer_ask, composer_suggest


@pytest.mark.parametrize("asked", [
    "give me an overview of my finances",
    "give me a summary of my finances",
    "can you give me a quick rundown of my finances",
])
def test_an_overview_is_not_an_act_the_app_lacks(asked):
    assert composer_suggest.unknown_action(asked, []) is None
    assert composer_ask.subject_terms(asked) == ["finances"]
