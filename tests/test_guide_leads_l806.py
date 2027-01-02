"""The Guide leads with the sentence that answers the question (L-chat-806).

Five audit questions opened on their topic's first sentence, one sent the reader to the
wrong tab, and five source labels carried an internal id ("Act template_section").
"""
import re

from tessellate.ai import help_chat


def _lead(question: str) -> str:
    return help_chat.offline_answer(question)["content"].split("\n\n")[0]


def test_changing_the_persona_says_where_it_is_picked():
    assert "persona and length pill in the bar of the chat box" in _lead("how do I change the persona")


def test_thinking_words_are_explained_by_their_own_sentence():
    assert _lead("what are thinking words").startswith("Each persona also has thinking words")


def test_what_leaves_the_computer_says_nothing_does():
    assert "nothing leaves your computer" in _lead("what leaves my computer")


def test_no_model_says_what_still_works():
    assert _lead("what happens with no model").startswith("With no model, Ask and Chat")


def test_reading_my_notes_is_the_chats_job_not_word_count():
    reply = help_chat.offline_answer("can atlas read my notes")
    assert "Count words" not in reply["content"]
    assert "answer from saved notes" in reply["content"]


def test_a_source_is_named_by_its_title_not_its_id():
    for question in ("how do I add a section to a template", "how do I export a note as a file"):
        for label in help_chat.offline_answer(question, "chat")["sources"]:
            assert not label.startswith("Act "), label
    from tessellate.ai import act_registry

    assert help_chat.source_names([act_registry.act_topic("template_section")]) == ["Change a template"]


def test_every_opening_still_finds_its_sentence():
    """An opening names its sentence by the first words; five had been reworded away and led with
    their topic's first sentence, unseen ("how do I search by tag" opened on what search looks through)."""
    from tessellate.ai import guide_lead
    from tessellate.ai.help_topics_core import HELP_TOPICS

    topics = {topic["id"]: topic for topic in HELP_TOPICS}
    lost = [
        (topic_id, starts)
        for _pattern, topic_id, starts in guide_lead._OPENINGS
        if topic_id not in topics or not any(re.match(starts, s) for s in guide_lead._sentences(topics[topic_id]))
    ]
    assert not lost, f"reword the opening in guide_lead._OPENINGS with the Guide's sentence: {lost}"
