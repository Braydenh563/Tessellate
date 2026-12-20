"""L-general-684: web search may also send rule-based variants of a query, fused by URL (off by default)."""

from __future__ import annotations

from pathlib import Path

from tessellate.core import config as config_module
from tessellate.search import websearch

ROOT = Path(__file__).resolve().parents[1]


def _row(url, title="t"):
    return {"title": title, "url": url, "snippet": "", "domain": "x", "engine": "ddg"}


def test_variants_strip_question_filler_and_keep_the_words_that_name_things():
    out = websearch.query_variants("how do I fix a leaking kitchen tap")
    assert out and out[0] == "fix leaking kitchen tap"
    assert len(out) <= websearch.MAX_VARIANTS


def test_a_short_keyword_query_has_no_variant_of_that_kind():
    assert websearch.query_variants("python") == []
    assert websearch.query_variants("") == []


def test_fusing_by_url_ranks_agreement_first_and_drops_repeats():
    a = [_row("https://a"), _row("https://b"), _row("https://c")]
    b = [_row("https://c"), _row("https://d")]
    fused = websearch.fuse_by_url([a, b], limit=4)
    urls = [r["url"] for r in fused]
    assert urls[0] in ("https://a", "https://c")
    assert sorted(urls) == ["https://a", "https://b", "https://c", "https://d"]
    assert "https://c" in urls[:2]


def test_expansion_sends_each_variant_once_and_falls_back_when_one_fails(monkeypatch):
    sent = []

    def fake(query, limit=5, searxng_url=None, provider="auto", expand=False):
        sent.append(query)
        if query == "fix leaking kitchen tap":
            raise websearch.WebSearchError("down")
        return [_row("https://x/" + query.split()[0])]

    monkeypatch.setattr(websearch, "_search_plain", fake)
    out = websearch.search_web("how do I fix a leaking kitchen tap", limit=3, provider="auto", expand=True)
    assert sent[0] == "how do I fix a leaking kitchen tap" and len(sent) == len(set(sent))
    assert out and out[0]["url"] == "https://x/how"


def test_off_sends_only_the_query(monkeypatch):
    sent = []
    monkeypatch.setattr(websearch, "_search_plain", lambda q, *a, **k: sent.append(q) or [_row("https://x")])
    websearch.search_web("how do I fix a leaking kitchen tap", limit=3)
    assert sent == ["how do I fix a leaking kitchen tap"]


def test_the_switch_is_off_by_default_and_in_settings():
    assert config_module.DEFAULT_PREFERENCES["web_search_expand"] is False
    html = (ROOT / "frontend/surfaces/settings.html").read_text()
    assert 'id="pref-web-expand"' in html
