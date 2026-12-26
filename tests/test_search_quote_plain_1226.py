"""A search result quotes a note's words, not its markdown (Find anything read "4 ## Ingredients - 500g flour")."""

import time

from tessellate.search.engine import _snippet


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
    start = time.perf_counter()
    quote = _snippet(body, ["needle"])
    assert "needle here" in quote and quote.startswith("…") and quote.endswith("…") and len(quote) <= 165
    assert time.perf_counter() - start < 1


def test_nothing_matched_quotes_the_opening():
    assert _snippet("## Plan\n\n- call Lena", ["absent"]) == "Plan · call Lena"
    assert _snippet("", ["x"]) == ""
