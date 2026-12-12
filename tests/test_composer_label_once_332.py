"""L-chat-332: an invented label and a repeated label never head a line; a heading's label stays once. Fixed clock."""

from __future__ import annotations

from tessellate.ai import composer_label_once

INVENTED = frozenset({"how it went", "prices"})


def test_invented_and_repeated_labels_go():
    shelf = ["**How it went:** study group met.", "**Sunday:** a run.", "**Sunday:** a swim.", "**Prices:** last week, you spent $40."]
    composer_label_once.once([shelf], INVENTED)
    assert shelf == ["Study group met.", "**Sunday:** a run.", "A swim.", "Last week, you spent $40."]


def test_more_right_pointer_is_gone():
    from tessellate.ai.composer_digest_sentences import PHRASES

    assert "right" not in PHRASES["more_right"]


def test_a_note_on_another_subject_gets_no_connector():
    # Before: "Elsewhere in your notes:", "In another part of your notebook:" joined unrelated notes.
    from tessellate.ai import composer_body

    assert composer_body._joiners("separately", None) == [""]

