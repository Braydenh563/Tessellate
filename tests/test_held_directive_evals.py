"""L-chat-409: the held-directive prompt line against a real model (pirate, 24 hour time, British spelling).

Same seam as `test_chat_model_evals.py` (TESSELLATE_EVALS_URL and TESSELLATE_EVALS_MODEL, read at import; skipped
without them). Two numbers per directive, printed with `-s`: how often the model's own raw reply follows the line
(`ai/chat_directives.py` `_line`), and that the app's turn follows it every time whatever the model said (the
reshaping in `api/chat_held.py`), which is what is asserted.
"""

from __future__ import annotations

import re

import pytest

from tessellate.ai import chat_directives as cd
from tests.test_harness_evals import EVALS_MODEL, EVALS_URL, _answer, needs_a_model, notebook  # noqa: F401

pytestmark = [pytest.mark.evals, needs_a_model]

#: (the held list, a question, a pattern the raw model reply shows when it followed the line, one the app's reply must match)
CASES = [
    (["pirate"], "Say hello and tell me what a calendar is for.", r"\b(arr+|ahoy|matey|ye|yer|aye)\b", r"\b(arr+|ahoy|matey|ye|yer|aye)\b"),
    (["clock24"], "A meeting starts at 3:30 pm. When is it?", r"\b15:30\b", r"\b15:30\b"),
    (["uk"], "Describe the color of the center of a rainbow.", r"colour|centre", r"colour|centre"),
]
RUNS = 3


def test_the_prompt_line_is_followed_by_the_model_and_always_by_the_app(notebook):  # noqa: F811
    from tessellate.ai.openai_client import OpenAICompatClient

    client = OpenAICompatClient(base_url=EVALS_URL)
    for held, question, raw_pattern, app_pattern in CASES:
        line = cd._line(tuple(held), ())
        raw = sum(
            bool(re.search(raw_pattern, str(client.chat(EVALS_MODEL, [{"role": "system", "content": line}, {"role": "user", "content": question}]).get("content") or ""), re.I))
            for _ in range(RUNS)
        )
        history = [{"question": "set it", "answer": "ok", "held": held}]
        shaped = 0
        for _ in range(RUNS):
            events = _held_turn(notebook, question, history)
            shaped += bool(re.search(app_pattern, _answer(events), re.I))
        print(f"\n  {held}: the model alone followed the line {raw}/{RUNS}; the app's reply did {shaped}/{RUNS}", flush=True)
        assert shaped == RUNS, f"{held}: the app's reply did not carry the directive in {RUNS - shaped} of {RUNS}"


def _held_turn(client, question: str, history: list[dict]) -> list[dict]:
    import json

    with client.stream("POST", "/chat/stream", json={"question": question, "history": history, "use_tools": False}) as response:
        assert response.status_code == 200
        events = [json.loads(line) for line in response.iter_lines() if line]
    finals = [e["text"] for e in events if e.get("type") == "answer_final"]
    return [{"type": "answer", "delta": finals[-1]}] if finals else events
