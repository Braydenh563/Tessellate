"""Web search that may also send rule-based variants of a query (L-general-684).

Off until Settings, Web search turns it on. Variants are the query with its filler
words cut, and the same with its main word swapped for its first everyday synonym
(`related_terms`, no model); each is one more request to the same engine, and the
lists are fused by URL so a page two phrasings found comes first. The callers pass
exactly the arguments they passed `websearch.search_web`; with the switch off this
is that one call."""

from __future__ import annotations

import logging

from tessellate.search import websearch

#: Most extra queries one search may send: each is one more request to the engine.
MAX_VARIANTS = 2
_FILLER = frozenset(
    """a an and are as at be been but by can could did do does for from had has have how i if in into is it its
    me my of on or our please should so than that the their them then there these they this to was we were what
    when where which who why will with would you your""".split()
)


def _words(query: str) -> tuple[list[str], list[str]]:
    words = [w for w in (query or "").split() if w]
    keep = [w.strip("?.,!") for w in words if w.lower().strip("?.,!") not in _FILLER]
    return words, [w for w in keep if w]


def _swap(keep: list[str]) -> str | None:
    """`keep` with its longest word swapped for its first close word, if it has one."""
    main = max(keep, key=len)
    try:
        from tessellate.ai import related_terms

        close = related_terms.close(main.lower())
    except Exception:  # noqa: BLE001  # a variant is a courtesy
        logging.getLogger(__name__).debug("no close word for %r: the search keeps its own words", main, exc_info=True)
        return None
    return " ".join(close[0] if w == main else w for w in keep) if close else None


def query_variants(query: str) -> list[str]:
    """Rewrites of `query` to send beside it, never the query itself. Empty for a query
    already that short."""
    words, keep = _words(query)
    if len(keep) < 2 or len(keep) == len(words):
        return []
    out = [" ".join(keep), _swap(keep)]
    own = query.strip().lower()
    return [v for v in dict.fromkeys(o for o in out if o) if v.lower() != own][:MAX_VARIANTS]


def fuse_by_url(lists: list[list[dict]], limit: int) -> list[dict]:
    """The lists as one, ranked by reciprocal rank summed over lists, one row per URL."""
    score: dict[str, float] = {}
    first: dict[str, dict] = {}
    for rows in lists:
        for place, row in enumerate(rows):
            url = row.get("url") or ""
            score[url] = score.get(url, 0.0) + 1 / (10 + place)
            first.setdefault(url, row)
    return [first[url] for url in sorted(score, key=lambda u: -score[u])][:limit]


def search(config, query: str, **kwargs) -> list[dict]:  # noqa: ANN001, ANN003
    """`websearch.search_web(query, **kwargs)`, and with the switch on the variants too,
    fused. A variant that fails is dropped; the query itself failing is the search failing."""
    first = websearch.search_web(query, **kwargs)
    variants = query_variants(query) if config.get_preference("web_search_expand", False) is True else []
    if not variants:
        return first
    lists = [first]
    for variant in variants:
        try:
            lists.append(websearch.search_web(variant, **kwargs))
        except websearch.WebSearchError:
            continue
    return fuse_by_url(lists, kwargs.get("limit", 5))
