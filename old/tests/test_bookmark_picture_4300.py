"""L-library-4300: a bookmark keeps the picture its page offers (og:image), on this computer, and its page draws it."""

from __future__ import annotations

import base64
import io

import pytest

from tessellate.core import webclip, webimage
from tests.test_webclip import FakeResponse, net  # noqa: F401  (a fixture)

HEAD = b'<html><head><meta content="/hero.png?a=1&amp;b=2" property="og:image"><title>Bread</title></head><body><article><p>Flour, water, salt.</p></article></body></html>'


def _png(width: int, height: int) -> bytes:
    image = pytest.importorskip("PIL.Image")
    out = io.BytesIO()
    image.effect_noise((width, height), 60).convert("RGB").save(out, "PNG")
    return out.getvalue()


def test_the_picture_a_page_offers_is_read_from_its_head():
    page = HEAD.decode()
    assert webclip.page_picture_href(page, "https://x.example/a/b") == "https://x.example/hero.png?a=1&b=2"
    assert webclip.page_picture_href('<meta name="twitter:image" content="t.jpg">', "https://x.example/a/b") == "https://x.example/a/t.jpg"
    both = '<meta name="twitter:image" content="t.jpg"><meta property="og:image" content="o.jpg">'
    assert webclip.page_picture_href(both, "https://x.example/") == "https://x.example/o.jpg", "the page's own word first"
    assert webclip.page_picture_href("<head></head>", "https://x.example/") == "", "no guess where a page offers none"
    assert webclip.page_picture_href('<meta property="og:image" content="data:image/png;base64,AA">', "https://x.example/") == ""


def test_a_picture_is_kept_small_and_a_script_in_its_clothes_is_not(net):  # noqa: F811
    names, pages, _log = net
    names["x.example"] = ["93.184.216.34"]
    big = _png(1400, 700)
    pages["x.example"] = FakeResponse(200, big, {"content-type": "image/png"})
    kept = webimage.fetch_cover("https://x.example/hero.png")
    assert kept.startswith("data:image/") and len(kept) <= webimage.COVER_MAX_CHARS < len(big)
    from PIL import Image

    small = Image.open(io.BytesIO(base64.b64decode(kept.partition(",")[2])))
    assert small.size == (webimage.COVER_WIDTH, webimage.COVER_WIDTH // 2)
    for body, kind in ((b"<svg xmlns='x'/>", "image/svg+xml"), (b"<script>1</script>", "image/png"), (b"\x89PNG\r\n\x1a\nbroken", "image/png")):
        pages["x.example"] = FakeResponse(200, body, {"content-type": kind})
        assert webimage.fetch_cover("https://x.example/hero.png") == ""
    names["home.example"] = ["127.0.0.1"]
    assert webimage.fetch_cover("https://home.example/hero.png") == "", "an address inside the network is never asked"


def test_refresh_keeps_the_picture_and_a_new_address_drops_it(client, app_state, net, monkeypatch):  # noqa: F811
    app_state.set_preference("web_search_enabled", True)
    names, pages, _log = net
    names["bread.example"] = ["93.184.216.34"]
    pages["bread.example"] = FakeResponse(200, HEAD)
    monkeypatch.setattr(webclip, "fetch_icon", lambda url: "")
    asked = []
    monkeypatch.setattr(webimage, "fetch_cover", lambda url: asked.append(url) or "data:image/png;base64,AAAA")
    made = client.post("/bookmarks", json={"url": "https://bread.example/loaf"}).json()
    assert made["picture"] == ""
    bookmark_id = made["id"]
    assert client.get(f"/media/bookmark/{bookmark_id}/picture").status_code == 404
    kept = client.post(f"/bookmarks/{made['id']}/refresh").json()
    assert asked == ["https://bread.example/hero.png?a=1&b=2"]
    assert kept["picture"] == f"/media/bookmark/{bookmark_id}/picture", "an address, never the bytes"
    shown = client.get(kept["picture"])
    assert (shown.status_code, shown.content, shown.headers["x-content-type-options"]) == (200, b"\x00\x00\x00", "nosniff")
    assert client.get(kept["picture"], headers={"If-None-Match": shown.headers["etag"]}).status_code == 304
    moved = client.put(f"/bookmarks/{made['id']}", json={"url": "https://bread.example/other"}).json()
    assert moved["picture"] == ""


def test_the_picture_is_sealed_in_a_private_notebook_and_goes_with_a_synced_address():
    from tessellate.core.database import _SEALED_COLUMNS, Bookmark
    from tessellate.entry.sync_bookmarks import Bookmarks

    assert "picture" in _SEALED_COLUMNS[Bookmark]
    assert Bookmarks.changing(None, Bookmark(url="https://a.example/"), {"url": "https://b.example/"})["picture"] == ""
