"""L-chat-792: on an empty notebook every voice's greeting says the notebook is empty, in its own words."""

from __future__ import annotations

from datetime import datetime

import pytest

from tessellate.ai import greeting_compose as gc
from tessellate.ai import greeting_empty, greeting_voice as gv
from tessellate.ai import persona_voices as pv
from tessellate.ai.greeting_voice import Voice

HOURS = (2, 7, 9, 12, 15, 19, 22)


def test_every_voice_has_an_empty_state_line() -> None:
    assert set(greeting_empty.EMPTY) == set(pv.NAMES)


@pytest.mark.parametrize("hour", HOURS)
def test_every_voice_greets_an_empty_notebook_with_the_empty_state(hour: int) -> None:
    facts, bad = gc.NotebookFacts(), []
    for name in pv.NAMES:
        for rotate in range(4):
            said, _mark = gv.compose(datetime(2026, 1, 5, hour), facts, Voice(names=(name,), mark="m"), rotate)
            if said + "." not in greeting_empty.EMPTY[name]:
                bad.append((name, hour, said))
    assert bad == []


def test_a_full_notebook_keeps_its_usual_lines() -> None:
    said = {gv.compose(datetime(2026, 1, 5, 9), gc.NotebookFacts(total=40), Voice(names=("coach",), mark="m"), r)[0] for r in range(6)}
    assert not any(line + "." in greeting_empty.EMPTY["coach"] for line in said)


def test_every_empty_state_line_is_a_clean_sentence() -> None:
    import re

    from tests.test_greeting_sentences_l765 import sentence_problems

    bad = {(n, line): sentence_problems(line) for n, lines in greeting_empty.EMPTY.items() for line in lines if sentence_problems(line)}
    assert bad == {}
    for lines in greeting_empty.EMPTY.values():
        for line in lines:
            assert line.count(",") <= 1 and not re.search(r"[!\u2014\d]", line), line


def test_chat_starters_on_an_empty_notebook_work_with_nothing_saved(client) -> None:
    from tessellate.api.chat_recent import EMPTY_STARTERS

    picks = client.get("/chat/suggestions").json()
    assert picks == EMPTY_STARTERS and not any("saved" in p.lower() or "summar" in p.lower() for p in picks)
