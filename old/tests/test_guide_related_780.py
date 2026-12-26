"""L-chat-780: Guide source labels are topic titles and Related links share a word with the question."""
from tessellate.ai import help_chat


def test_persona_question_does_not_relate_people_and_things():
    topics = help_chat._matching_topics("what is a persona")
    out = help_chat.system_answer(topics, "", "what is a persona")["content"]
    assert "People and things" not in out


def test_source_labels_are_titles_without_underscores():
    for q in ("what does the companion do", "what is a persona", "how do I set a reminder"):
        for name in help_chat.source_names(help_chat._matching_topics(q)):
            assert "_" not in name and name == name.strip()


def test_a_related_topic_that_shares_a_word_stays():
    topics = help_chat._matching_topics("what is a persona")
    topics[1]["keywords"] = (*topics[1]["keywords"], "persona")
    out = help_chat.system_answer(topics, "", "what is a persona")["content"]
    assert "**Related:**" in out
