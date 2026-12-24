"""L-chat-790: the capability text a model is handed (model running) names no speaker, so a persona's model does not repeat "Atlas here ... Atlas can also write drafts"."""

from __future__ import annotations

import itertools

from tessellate.ai import capability

QUESTIONS = ("what can you do", "what can you do briefly", "tell me everything you can do", "what can you do in detail")


def test_no_producible_model_facing_capability_text_says_atlas() -> None:
    bad = []
    for q, running, voice, seed in itertools.product(QUESTIONS, (True,), ("natural", "professional"), range(40)):
        said = capability.overview(q, model_running=running, voice=voice, seed=f"s{seed}", recent=())
        if "Atlas" in said:
            bad.append((q, running, voice, seed))
    assert bad == []
