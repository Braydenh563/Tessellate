"""Source text: the wire sizes come from a browser run; the routes are driven and the callers read as text.

L-general-514: Settings search pulled /help/topics whole (454 KB, 148 KB gzipped) and /changelog had no default window (2.9 MB).

Measured with Playwright `requestfinished` sizes: focusing the Settings search box fetched
/help/topics at 148,537 B on the wire; the slim listing is 36.6 KB gzipped (129 KB decoded).
The Help pane and the Guide still ask for the whole listing."""

from __future__ import annotations

from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def _topics(groups):
    return [t for g in groups for t in g["topics"]]


def test_the_slim_listing_has_every_topic_without_its_text_or_picture(client):
    full = client.get("/help/topics")
    slim = client.get("/help/topics", params={"slim": "true"})
    assert slim.status_code == 200
    assert len(slim.content) < 140_000 < 400_000 < len(full.content)
    whole, thin = _topics(full.json()["groups"]), _topics(slim.json()["groups"])
    assert [t["id"] for t in thin] == [t["id"] for t in whole]
    assert all("body" not in t and "image" not in t for t in thin)
    assert all(t["title"] and "find" in t and "lead" in t for t in thin)
    assert all("body" in t for t in whole), "the manual and the Help pane read the whole"


def test_each_listing_is_answered_304_to_a_repeat_ask(client):
    for params in ({}, {"slim": "true"}):
        tag = client.get("/help/topics", params=params).headers["etag"]
        assert client.get("/help/topics", params=params, headers={"if-none-match": tag}).status_code == 304


def test_the_search_asks_slim_and_the_help_pane_asks_whole():
    find = (ROOT / "frontend/js/settings-find.js").read_text(encoding="utf-8")
    assert 'full ? "/help/topics" : "/help/topics?slim=1"' in find
    assert 'window.renderHelpTopics?.(true)' in (ROOT / "frontend/js/settings.js").read_text(encoding="utf-8")
    assert 'apiJson("/help/topics")' in (ROOT / "frontend/js/manual.js").read_text(encoding="utf-8")


def test_the_changelog_without_a_limit_is_a_window(client):
    body = client.get("/changelog").json()
    assert body["next"] and len(body["markdown"]) < 100_000


def _body_only_word(whole):
    """A word that is in one topic's text and in no topic's title, lead, keywords or path."""
    import re

    heads = " ".join(f"{t['title']} {t['lead']} {t['find']} {t['path']}" for t in whole).lower()
    counts: dict[str, list[str]] = {}
    for t in whole:
        for word in set(re.findall(r"[a-z]{9,}", t["body"].lower())):
            if word not in heads:
                counts.setdefault(word, []).append(t["id"])
    word, ids = next((w, i) for w, i in sorted(counts.items()) if len(i) == 1)
    return word, ids[0]


def test_a_word_only_in_a_topics_text_is_found_by_the_slim_query(client):
    """The Settings search keeps matching help text: the slim index has none, so the server answers for it."""
    whole = _topics(client.get("/help/topics").json()["groups"])
    word, topic_id = _body_only_word(whole)
    slim = client.get("/help/topics", params={"slim": "true"})
    assert word not in slim.text.lower(), "the slim index alone cannot find it"
    hit = client.get("/help/topics", params={"q": word, "slim": "true"})
    found = _topics(hit.json()["groups"])
    assert [t["id"] for t in found] == [topic_id]
    assert all("body" not in t for t in found) and len(hit.content) < 2_000
    assert _topics(client.get("/help/topics", params={"q": "zzqxnotaword", "slim": "true"}).json()["groups"]) == []


def test_every_word_of_the_query_must_be_in_the_topic(client):
    whole = _topics(client.get("/help/topics").json()["groups"])
    word, topic_id = _body_only_word(whole)
    miss = client.get("/help/topics", params={"q": f"{word} zzqxnotaword", "slim": "true"})
    assert _topics(miss.json()["groups"]) == []


def test_the_settings_search_asks_the_server_after_the_shared_pause():
    text = (ROOT / "frontend/js/settings-pane-tools.js").read_text(encoding="utf-8")
    assert "debounced(" in text and "/help/topics?slim=true&q=" in text
    assert "_helpBase" in text, "a hit adds the query to the row's search text, and is reset on the next query"
