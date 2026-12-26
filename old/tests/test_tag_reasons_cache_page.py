"""The tag-reasons cache holds a whole 5,000-note page (L-world-class-161).

`GET /entries?limit=5000` reads the same notes in the same order on every load.
An LRU of 1,024 rows evicts each row before the next load reaches it, so the
second load re-ran `tagging.clean` (about 0.4 ms a note) for every note: 2.1 s
warm at 5,000. Counted, not timed: a miss is a call of `_reasons_for`."""

from __future__ import annotations

from tessellate.api import routes_entries
from tessellate.entry import tag_reasons


def test_a_full_page_read_twice_computes_each_note_once(monkeypatch):
    calls = {"n": 0}

    def counted(content: str, tags: tuple[str, ...]):
        calls["n"] += 1
        return tuple((tag, f"in {content}") for tag in tags)

    monkeypatch.setattr(tag_reasons, "_reasons_for", counted)
    tag_reasons._cached_reasons.cache_clear()
    page = routes_entries.ENTRIES_PAGE_SIZE_MAX
    for _load in range(2):
        for i in range(page):
            assert tag_reasons.reasons(f"Note {i} on running", ["running"]) == {"running": f"in Note {i} on running"}
    assert calls["n"] == page
    info = tag_reasons._cached_reasons.cache_info()
    assert (info.hits, info.misses) == (page, page)


def test_the_cache_is_bigger_than_a_page_and_light_per_row():
    assert tag_reasons.REASONS_CACHE_ROWS > routes_entries.ENTRIES_PAGE_SIZE_MAX
    tag_reasons._cached_reasons.cache_clear()
    tag_reasons._cached_reasons("x" * 19_000, ("a",))
    (key,) = tag_reasons._cached_reasons._rows
    assert len(key[0]) == 16  # a digest, not the 19,000-character text


def test_the_oldest_row_goes_first_when_full(monkeypatch):
    monkeypatch.setattr(tag_reasons, "_reasons_for", lambda content, tags: ())
    cache = tag_reasons._ReasonsCache(2)
    for text in ("a", "b", "a", "c"):
        cache(text, ("t",))
    assert cache.cache_info().currsize == 2
    cache("a", ("t",))
    assert cache.cache_info().hits == 2  # "a" was touched, so "b" went


def test_a_very_long_note_is_computed_once_and_costs_a_digest_not_its_text(monkeypatch):
    """L-general-2100: past 20,000 characters a note was recomputed on every list and save
    (0.4 s a read at 420k); the key is a 16-byte digest, so length is no reason not to remember."""
    calls = {"n": 0}

    def counted(content: str, tags: tuple[str, ...]):
        calls["n"] += 1
        return tuple((tag, "why") for tag in tags)

    monkeypatch.setattr(tag_reasons, "_reasons_for", counted)
    tag_reasons._cached_reasons.cache_clear()
    long_note = "running " * 60_000
    for _read in range(3):
        assert tag_reasons.reasons(long_note, ["running"]) == {"running": "why"}
    assert calls["n"] == 1
    (key,) = tag_reasons._cached_reasons._rows
    assert len(key[0]) == 16


def test_said_keeps_the_first_two_spellings_and_stops_folding_after_them(monkeypatch):
    """L-general-2100: `_said` folds each distinct word once and stops at two, same answer as folding all."""
    from tessellate.ai import tagging

    own = "stats here, then statistics, then stats again, then statistical " + "filler " * 5_000
    assert tagging._said(own, "statistics") == ["stats", "statistics"]
    folded: list[str] = []
    real = tagging.tokens
    monkeypatch.setattr(tagging, "tokens", lambda text: (folded.append(text), real(text))[1])
    tagging._said("zzz " * 50_000 + "stats", "statistics")
    assert folded.count("zzz") == 1


def test_word_counts_are_one_pass_and_keep_first_seen_order():
    """L-general-2100: `word_counts` was `list.count` per distinct word (quadratic on a long note)."""
    from tessellate.ai import token_memo

    assert token_memo.word_counts(["b", "a", "b", "c", "a", "b"]) == {"b": 3.0, "a": 2.0, "c": 1.0}
    assert list(token_memo.word_counts(["b", "a", "b"])) == ["b", "a"]
    class Counted(list):
        scans = 0

        def count(self, value):  # a per-word scan is the quadratic shape
            Counted.scans += 1
            return super().count(value)

    token_memo.word_counts(Counted(f"w{i % 400}" for i in range(4_000)))
    assert Counted.scans == 0
