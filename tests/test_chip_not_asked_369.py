"""L-chat-369: a composer follow-on chip is never the question just asked."""

from tessellate.ai import composer_dialogue


def test_ask_key_reads_variants_as_one():
    assert composer_dialogue.ask_key("What's the latest on Japan?") == composer_dialogue.ask_key("what is latest on japan")


def test_next_questions_drop_the_question_asked(monkeypatch):
    same = [("template", "What's the latest on Japan?")]
    other = [("template", "When did I last write about Japan?")]
    monkeypatch.setattr(composer_dialogue, "_shared_tag_pick", lambda *a: None)
    monkeypatch.setattr(composer_dialogue, "_unquoted_note_pick", lambda *a: None)
    monkeypatch.setattr(composer_dialogue, "_subject_pick", lambda *a: same)
    assert composer_dialogue._next_questions("what is the latest on japan", "fact", ["japan"], [], set()) == []
    monkeypatch.setattr(composer_dialogue, "_subject_pick", lambda *a: other)
    assert composer_dialogue._next_questions("what is the latest on japan", "fact", ["japan"], [], set()) == [other]
