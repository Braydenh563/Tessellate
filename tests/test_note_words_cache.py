"""note_words keeps what it counted, so Statistics does not recount every note per call (L-general-2207)."""

from __future__ import annotations

from tessellate.ai import composer_frame, composer_note_words_cache


def test_a_repeated_note_is_counted_once_and_an_edit_counts_afresh(monkeypatch):
    composer_note_words_cache.kept.cache_clear()
    assert composer_frame.note_words("# Title\nalpha beta - gamma") == 3
    assert composer_frame.note_words("# Title\nalpha beta - gamma") == 3
    info = composer_note_words_cache.kept.cache_info()
    assert (info.hits, info.misses) == (1, 1)
    assert composer_frame.note_words("# Title\nalpha beta - gamma delta") == 4


def test_a_huge_note_is_counted_but_not_kept():
    composer_note_words_cache.kept.cache_clear()
    big = "word " * (composer_note_words_cache.KEPT_CHARS // 5 + 10)
    assert composer_frame.note_words(big) == composer_note_words_cache.KEPT_CHARS // 5 + 10
    assert composer_note_words_cache.kept.cache_info().currsize == 0


def test_ticking_a_box_adds_no_word():
    from tessellate.ai.composer_frame import note_words

    assert note_words("# Jobs\n\n- [ ] sweep the path") == note_words("# Jobs\n\n- [x] sweep the path") == 3
