"""Source text: a drawn card needs a browser; its kinds run in node and what it is dressed from is asked over HTTP.

L-general-5517 (the owner, 2026-12-23: "can you render some links as like cards or smth cooler??"): a link on its own line shows its
kind, and the title, words, icon and picture the notebook's own bookmark of it kept. Drawing one never asks the web."""

from __future__ import annotations

import json
import re
import shutil
import subprocess

import pytest

from tests._app_js import frontend_text

CARDS = frontend_text("link-cards.js")


def _add(client, url, **more):
    return client.post("/bookmarks", json={"url": url, "fetch": False, **more}).json()


def _known(client, *urls):
    return client.post("/bookmarks/known", json={"urls": list(urls)}).json()["saved"]


def test_a_saved_address_answers_with_its_bookmark_and_another_is_absent(client):
    _add(client, "https://sqlite.org/lang.html", title="SQL as SQLite reads it", note="The one to keep")
    asked = ["https://sqlite.org/lang.html", "https://example.org/unsaved"]
    saved = _known(client, *asked)
    assert list(saved) == asked[:1]
    assert (saved[asked[0]]["title"], saved[asked[0]]["note"]) == ("SQL as SQLite reads it", "The one to keep")


def test_the_slash_a_browser_adds_is_the_same_page(client):
    _add(client, "https://example.org/", title="Example")
    assert _known(client, "https://example.org")["https://example.org"]["title"] == "Example"


def test_a_binned_bookmark_is_not_shown_and_nothing_is_asked_for_nothing(client):
    gone = _add(client, "https://example.org/gone", title="Gone")
    client.delete(f"/bookmarks/{gone['id']}")
    assert _known(client, "https://example.org/gone") == {}
    assert _known(client) == {}


def test_looking_up_an_address_never_fetches_it(client, monkeypatch):
    from tessellate.core import webclip

    monkeypatch.setattr(webclip, "fetch_page", lambda url: pytest.fail(f"asked the web for {url}"))
    assert _known(client, "https://example.org/a") == {}


@pytest.mark.parametrize(
    ("url", "word"),
    [
        ("https://www.youtube.com/watch?v=1", "Video"),
        ("https://github.com/a/b", "Code"),
        ("https://en.wikipedia.org/wiki/Bread", "Article"),
        ("https://example.org/report.PDF?x=1", "PDF"),
        ("https://www.google.com/maps/place/x", "Map"),
        ("https://notgithub.com/a", ""),
        ("https://example.org/", ""),
    ],
)
def test_a_page_says_what_it_is_from_its_address(url, word):
    node = shutil.which("node")
    if not node:
        pytest.skip("node is not installed")
    pictures = re.search(r"const isPictureName = .*;", frontend_text("att-chip.js")).group(0)
    tables = pictures + CARDS[CARDS.index("const BY_FILE") : CARDS.index("const el =")]
    out = subprocess.run([node, "-e", f"{tables}\nconsole.log(JSON.stringify(kindOf({json.dumps(url)})))"], capture_output=True, text=True, timeout=30, check=True)
    assert json.loads(out.stdout)[1] == word


def test_the_card_asks_only_this_notebook():
    #: `/bookmarks/preview` is the one that goes online, from the Get preview press alone (test_link_preview_6350.py).
    asked = re.findall(r'(?:api|apiJson|fetch)\("([^"]+)"', CARDS)
    assert set(asked) == {"/bookmarks/known", "/bookmarks", "/bookmarks/preview"}
