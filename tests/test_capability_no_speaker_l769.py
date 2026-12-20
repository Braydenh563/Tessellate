"""L-chat-769: the capability answer (no model) names no speaker, so no persona is answered by "Atlas here"."""

from __future__ import annotations

import itertools

from tessellate.ai import capability

QUESTIONS = ("what can you do", "what can you do briefly", "tell me everything you can do", "what can you do in detail")


def test_no_producible_capability_text_says_atlas() -> None:
    bad = []
    for q, running, voice, seed in itertools.product(QUESTIONS, (False,), ("natural", "professional"), range(40)):
        said = capability.overview(q, model_running=running, voice=voice, seed=f"s{seed}", recent=())
        if "Atlas" in said:
            bad.append((q, running, voice, seed))
    assert bad == []
