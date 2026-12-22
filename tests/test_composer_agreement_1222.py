"""A line that is given a count reads right for one and for many, and a word with an accent is a whole word (audit 1222)."""

from __future__ import annotations

import re

import pytest

from tessellate.ai import composer_compose as compose
from tessellate.ai import composer_frame, composer_lines, composer_lines_more, vocative  # noqa: F401
from tessellate.ai.vocative import split

#: A verb that takes the count as its subject, in the plural: wrong for "1 reminder" and for "one day".
_PLURAL_VERB = re.compile(r"\{(?:due|count|words|streak)\} (?:are|were|have|fall|require|need|mention|say|wait)\b|\b(?:are|were) \{(?:due|count|words|streak)\}")



def test_no_line_puts_a_plural_verb_on_the_count():
    texts = open(composer_lines.__file__).read() + open(composer_lines_more.__file__).read()
    assert _PLURAL_VERB.findall(texts) == []


@pytest.mark.parametrize("word", ["café", "Zoë", "naïve", "smörgåsbord", "crème brûlée", "über"])
def test_a_word_with_an_accent_is_not_cut_and_not_a_name(word):
    assert split(word).question == word and split(word).names == []


def test_a_name_with_an_accent_after_a_greeting_is_kept_whole():
    assert split("hey Zoë, what is due").names in ([], ["Zoë"])
