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
