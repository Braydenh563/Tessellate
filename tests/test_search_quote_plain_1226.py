"""A search result quotes a note's words, not its markdown (Find anything read "4 ## Ingredients - 500g flour")."""

import pytest

from tessellate.search.engine import _snippet
from tests._clock import least_cpu


def test_a_quote_reads_the_markdown_as_the_library_does():
    body = "# Slow focaccia\n\nServes 4\n\n## Ingredients\n\n- **500g** strong flour\n- [ ] 1 tsp salt\n- [oil](https://x.test/a)\n"
    quote = _snippet(body, ["salt"])
    assert "strong flour" in quote and "1 tsp salt" in quote and "oil" in quote
    assert not any(mark in quote for mark in ("#", "**", "[ ]", "- ", "https", "]("))


def test_a_word_only_in_the_markup_is_still_quoted_where_it_is():
    body = "Opening words. " * 30 + "\n\nSee [the page](https://example.test/zebra) today."
    assert "zebra" in _snippet(body, ["zebra"])
    assert "snake_case__name" in _snippet("Call `snake_case__name` first", ["snake_case__name"])


def test_the_word_is_found_deep_in_one_long_line_and_quickly():
    body = "word " * 40_000 + "needle here " + "tail " * 40_000
    took, quote = least_cpu(lambda: _snippet(body, ["needle"]), under=1)
    assert "needle here" in quote and quote.startswith("…") and quote.endswith("…") and len(quote) <= 165
    assert took.took < 1


def test_nothing_matched_quotes_the_opening():
    assert _snippet("## Plan\n\n- call Lena", ["absent"]) == "Plan · call Lena"
    assert _snippet("", ["x"]) == ""


@pytest.mark.parametrize("text, line", [
    ("`x = a ** 2`", "x = a ** 2"), ("2 * 3 * 4", "2 * 3 * 4"), ("a__b", "a__b"), ("2024. was good", "2024. was good"),
    ("```py\ndef __init__(self):\n```\n", "def __init__(self):"), ("**bold** and *it*", "bold and it"), ("* one", "one"),
])
def test_what_only_looks_like_markdown_is_quoted_as_written(text, line):
    from tessellate.search.plain_line import plain_line

    assert plain_line(text) == line


@pytest.mark.parametrize("text, line", [
    ("Run `a[0] + f(x) - y > #1` now", "Run a[0] + f(x) - y > #1 now"),
    ("```py\n# [a](b) done\n- x + 1\n> y\n```\n", "# [a](b) done · - x + 1 · > y"),
    ("~~~\n__init__ **kw\n~~~\n", "__init__ **kw"),
    ("```\na\n```\n\n**bold** after\n", "a · bold after"),
    ("~~~\n~~x~~ never closed", "~~x~~ never closed"),
    ("a \ue000 b \ue003 `*`", "a \ue000 b \ue003 *"),
])
def test_code_is_quoted_as_written_and_no_real_character_is_taken(text, line):
    from tessellate.search.plain_line import plain_line

    got = plain_line(text)
    assert got.replace(" · ", " ") == line.replace(" · ", " ")
