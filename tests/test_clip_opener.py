"""The bookmarklet clip page keeps window.opener (L-general-2212)."""

from __future__ import annotations


def test_clip_page_keeps_its_opener_but_the_app_stays_isolated(client):
    assert client.get("/clip.html").headers["cross-origin-opener-policy"] == "unsafe-none"
    assert client.get("/").headers["cross-origin-opener-policy"] == "same-origin"
