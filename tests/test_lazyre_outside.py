"""`lazyre.outside`: the words between a pattern's matches are rewritten, the matches are not."""

from __future__ import annotations

import re

from tessellate.core.lazyre import outside


def test_matches_are_kept_and_the_rest_is_rewritten():
    assert outside(re.compile(r'"[^"]*"'), str.upper, 'a "b c" d "e" f') == 'A "b c" D "e" F'


def test_a_text_with_no_match_is_rewritten_whole():
    assert outside(re.compile("zz"), str.upper, "abc") == "ABC"
