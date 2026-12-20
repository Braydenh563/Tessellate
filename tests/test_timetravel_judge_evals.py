"""Time travel's model judge on a real model (WORLD_CLASS_PLAN I5, LEDGER L-world-class-974).

Needs a real model (`pytest -m evals`, TESSELLATE_EVALS_URL and _MODEL). `timetravel.model_judge`
asks the utility model one question for all pairs (`JUDGE_PROMPT`) and reads one word per pair. Three
claim pairs, one of each kind the person cares about: a claim revised, a claim reworded with the
same meaning, a claim contradicted. Two of three right is the bar: a small model is allowed one slip,
a judge that cannot tell a rewording from a reversal is not. The as-of meaning rank needs the
embedder and is not covered here.
"""

from __future__ import annotations

import os

import pytest

URL = os.environ.get("TESSELLATE_EVALS_URL", "").strip()
MODEL = os.environ.get("TESSELLATE_EVALS_MODEL", "").strip()
pytestmark = pytest.mark.skipif(not (URL and MODEL), reason="no real model: export TESSELLATE_EVALS_URL and _MODEL")

MIN_RIGHT = 2
#: (kind, then, now, the verdict that is right). A reversal may be read as a revision by a small model,
#: so only the word the prompt names for it counts.
PAIRS = [
    ("revised", "The batch size should stay at 32.", "The batch size is 64 after the memory fix.", "changed"),
    ("reworded", "The rota is shared between the four of us.", "All four of us take turns on the rota.", "same"),
    ("contradicted", "The garden club pays for the kiln.", "The garden club does not pay for the kiln; the studio does.", "contradicts"),
]


@pytest.mark.evals
def test_a_real_model_tells_a_revision_from_a_rewording_from_a_reversal(app_state):
    from tessellate.ai import timetravel
    from tessellate.ai.openai_client import OpenAICompatClient
    from tessellate.core import deps

    client = OpenAICompatClient(base_url=URL)
    if not client.is_running():
        pytest.fail(f"TESSELLATE_EVALS_URL is {URL} and nothing is answering there")
    deps.override_ai(ollama=client)
    config = deps.get_config()
    config.set_preference("llm_provider", "openai")
    config.set_preference("llm_base_url", URL)
    config.set_preference("chat_model", MODEL)
    judge, model = timetravel.model_judge(client, deps.get_model_manager())
    assert judge is not None, "model_judge found no running model"
    verdicts = judge([(then, now) for _kind, then, now, _want in PAIRS])
    assert verdicts is not None, "the model's reply was not a JSON object of verdicts"
    wrong = [kind for (kind, _t, _n, want), got in zip(PAIRS, verdicts) if got != want]
    right = len(PAIRS) - len(wrong)
    print(f"\n  time travel judge: {right} of {len(PAIRS)} right, wrong kinds {wrong}")
    assert right >= MIN_RIGHT, f"{right} of {len(PAIRS)} verdicts right; wrong: {', '.join(wrong)}"
