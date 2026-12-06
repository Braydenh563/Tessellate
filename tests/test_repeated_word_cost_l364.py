"""L-chat-364: a long question of one repeated unknown word was thousands of identical spell searches."""

from __future__ import annotations

import time

from tessellate.ai import question_noise, spelling


def test_a_repeated_word_is_searched_once():
    spelling.distance.cache_clear()
    question_noise.repair("zxqvbn " * 2800)
    info = spelling.distance.cache_info()
    assert info.hits > 20 * info.misses / 4, info  # most distance calls are answered from the cache


def test_a_19k_repeated_word_repairs_inside_the_budget():
    question_noise.repair("warm up")
    start = time.perf_counter()
    question_noise.repair("zxqvbn " * 2800)
    assert time.perf_counter() - start < 6.0
