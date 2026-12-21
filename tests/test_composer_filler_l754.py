"""Filler lines that add no fact are gone (L-chat-754, deep audit composer C-26): the closing tails and the
one-note line said nothing the answer had not."""

from __future__ import annotations

from tessellate.ai import composer_digest_sentences, persona_vary_parts


def test_no_tail_or_only_note_line_is_filler():
    tails = " ".join(persona_vary_parts.FOUND_TAILS)
    assert "exact words" not in tails and "noted that yourself" not in tails
    assert not any("just the one note" in line for line in composer_digest_sentences.only_note_lines())
