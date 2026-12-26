"""Source text: the prompt a model gets is asserted on its text, since a fake transport cannot say what a model does with it. L-chat-788: tone lines follow the persona."""

from tessellate.ai import librarian


def _system(messages):
    return messages[0]["content"]


def test_a_non_atlas_persona_gets_no_warm_line():
    for persona in ("You are a precise analyst. Extract the facts.", "Answer my questions."):
        for text in (
            _system(librarian.build_facts_messages("q", "5 notes", persona_prompt=persona)),
            _system(librarian.build_facts_messages("q", "5 notes", persona_prompt=persona, notes=[("t", "b")])),
            _system(librarian.build_conversational_messages("hi", "chat", persona_prompt=persona)),
        ):
            assert "warm" not in text
            assert librarian.STYLE_HINTS["friendly"] not in text


def test_atlas_keeps_the_friendly_line():
    assert librarian.STYLE_HINTS["friendly"] in _system(librarian.build_facts_messages("q", "5 notes"))


def test_the_draft_and_facts_briefs_no_longer_say_warm():
    assert "warm" not in librarian.FACTS_BRIEF and "warm" not in librarian.FACTS_DRAFT_BRIEF
