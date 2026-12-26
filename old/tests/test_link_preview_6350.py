"""L-general-5702: "Get preview" on a link card reads the page once, keeps its title and picture in the notebook, and never asks the web
by itself. The pages are canned; the card's own press is driven in a browser and its source read here."""

from __future__ import annotations

import pytest

from tessellate.core import webimage
from tests._app_js import frontend_text
from tests.test_webclip import FakeResponse, net  # noqa: F401  (a fixture)

URL = "https://bread.example/loaf"
HEAD = b'<html><head><meta content="/hero.png" property="og:image"><title>Bread</title></head><body><article><p>Flour, water, salt.</p></article></body></html>'
KEPT = "data:image/png;base64,iVBORw0KGgo="


@pytest.fixture()
def bread(net, app_state, monkeypatch):  # noqa: F811
    app_state.set_preference("web_search_enabled", True)
    names, pages, log = net
    names["bread.example"] = ["93.184.216.34"]
    pages["bread.example"] = FakeResponse(200, HEAD)
    monkeypatch.setattr(webimage, "fetch_cover", lambda url: KEPT)
    return names, pages, log


def _preview(client, url=URL, **more):
    return client.post("/bookmarks/preview", json={"url": url, **more})


def test_the_press_keeps_title_and_picture_and_they_are_shown_with_no_web(client, app_state, bread):
    said = _preview(client).json()
    assert said["made"] is True
    assert said["bookmark"]["title"] == "Bread" and said["bookmark"]["excerpt"]
    asked = len(bread[2])
    app_state.set_preference("web_search_enabled", False)
    saved = client.post("/bookmarks/known", json={"urls": [URL]}).json()["saved"][URL]
    assert saved["picture"] and client.get(saved["picture"]).headers["content-type"] == "image/png"
    assert len(bread[2]) == asked, "showing it asked the web again"


def test_a_saved_link_is_filled_in_not_saved_twice_and_keeps_its_own_name(client, bread):
    mine = client.post("/bookmarks", json={"url": URL, "title": "My loaf"}).json()
    said = _preview(client).json()
    assert said["made"] is False
    assert (said["bookmark"]["id"], said["bookmark"]["title"]) == (mine["id"], "My loaf")
    assert len(client.get("/bookmarks").json()) == 1


def test_removing_the_preview_leaves_the_link(client, bread):
    kept = _preview(client).json()["bookmark"]
    shelf = kept["id"]
    gone = client.delete(f"/bookmarks/{shelf}/preview").json()
    bare = gone["bookmark"]
    assert (bare["picture"], bare["favicon"], bare["excerpt"], bare["has_text"]) == ("", "", "", False)
    assert bare["title"] == "Bread" and client.get(kept["picture"]).status_code == 404
    asked = len(bread[2])
    back = client.put(f"/bookmarks/{shelf}/preview", json=gone["kept"]).json()
    assert back == kept and client.get(kept["picture"]).status_code == 200
    assert len(bread[2]) == asked, "Undo asked the web again"
    page = client.put(f"/bookmarks/{shelf}/preview", json={"picture": "data:text/html;base64,PGI+"})
    assert page.status_code == 422, "only an image goes back as one"


def test_the_picture_is_in_a_backup_and_goes_to_the_bin_with_its_link(client, bread, app_state):
    kept = _preview(client).json()["bookmark"]
    client.delete(f"/bookmarks/{kept['id']}")
    assert client.get(kept["picture"]).status_code == 404
    back = client.post(f"/bin/bookmark/{kept['id']}/restore").json()
    assert client.get(kept["picture"]).status_code == 200, back


@pytest.mark.parametrize("why", ["off", "inside", "nothing", "scheme", "lock"])
def test_a_refusal_says_why_and_keeps_nothing(client, app_state, bread, why, monkeypatch):
    names, pages, log = bread
    url = URL
    if why == "off":
        app_state.set_preference("web_search_enabled", False)
    elif why == "inside":
        names["bread.example"] = ["192.168.1.4"]
    elif why == "nothing":
        pages["bread.example"] = FakeResponse(200, b"<html><body></body></html>")
    elif why == "scheme":
        url = "mailto:baker@bread.example"
    else:
        from tessellate.core import egress

        monkeypatch.setitem(egress._lock_state, "on", True)
        names.clear()
    said = _preview(client, url)
    assert 400 <= said.status_code < 500 and len(said.json()["detail"]) > 20, said.text
    assert why != "lock" or "Offline lock" in said.json()["detail"]
    assert client.get("/bookmarks").json() == []
    assert why == "nothing" or log == [], "nothing was requested"


def test_the_picture_loads_as_an_image_does_with_the_cookie_alone(client, bread, app_state):
    """A password on the notebook: an `<img>` sends no X-Auth-Token, so the address has to be one the media cookie opens."""
    from tessellate.api import app_rows

    kept = _preview(client).json()["bookmark"]
    assert kept["picture"].startswith("/media/")
    row = next(r for r in app_rows.ROUTER_ROWS if r.module == "routes_bookmarks" and r.attr == "media_router")
    assert row.gate == app_rows.MEDIA


def test_a_redone_save_asks_the_bin_by_its_own_address():
    assert "/restore`" in frontend_text("link-cards.js").split("/bin/bookmark/", 1)[1][:40]


def test_only_the_press_asks_and_a_private_note_is_told_first():
    cards = frontend_text("link-cards.js")
    assert cards.count('"/bookmarks/preview"') == 1
    press = cards[cards.index("async function isPrivate(") : cards.index('"/bookmarks/preview"')]
    assert "mayAskAbout.words(" in press and "confirmDialog(" in press
    assert "once`, preview)" in cards[cards.index("function offer(") :], "a button's press, never the drawing"
