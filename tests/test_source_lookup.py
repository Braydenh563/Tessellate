"""What a page or a DOI says of itself, kept on a saved link and looked up for a citation (L-documents-9600, 9601)."""

from __future__ import annotations

import json

import pytest

from tessellate.core import source_lookup, webclip
from tests.test_webclip import FakeResponse, net  # noqa: F401  (a fixture)

PAPER = b"""<html><head><title>Deep learning | Nature</title>
<meta property="og:site_name" content="Nature">
<meta name="citation_author" content="LeCun, Yann"><meta name="citation_author" content="Bengio, Yoshua">
<meta name="dc.creator" content="Somebody Else">
<meta name="citation_publication_date" content="2015/5/27"><meta name="citation_journal_title" content="Nature">
<meta name="citation_volume" content="521"><meta name="citation_issue" content="7553">
<meta name="citation_firstpage" content="436"><meta name="citation_lastpage" content="444">
</head><body><article><p>Words of the paper.</p></article></body></html>"""
FACTS = {"site": "Nature", "author": "LeCun, Yann; Bengio, Yoshua", "published": "2015-05-27", "journal": "Nature", "volume": "521(7553), 436-444"}
RECORD = {
    "type": "journal-article", "title": "Deep <i>learning</i>", "container-title": ["Nature"], "volume": "521", "issue": "7553", "page": "436-444",
    "author": [{"family": "LeCun", "given": "Yann"}, {"literal": "World Health Organization"}], "issued": {"date-parts": [[2015, 5, 27]]}, "publisher": "Springer",
}  # fmt: skip


@pytest.fixture
def online(net, app_state):  # noqa: F811
    names, pages, _ = net
    app_state.set_preference("web_search_enabled", True)
    names["paper.example"] = names["doi.org"] = ["93.184.216.34"]
    pages["paper.example"] = FakeResponse(200, PAPER)
    return net


def test_a_page_names_every_author_and_where_the_article_stands() -> None:
    assert webclip.page_facts(PAPER.decode()) == FACTS
    assert webclip.page_facts('<meta name="author" content="Kim Lee"><meta name="citation_volume" content="3">') == {"author": "Kim Lee"}, "a volume of nothing is no place"


def test_a_saved_link_keeps_what_its_page_says_of_itself(client, online, monkeypatch) -> None:  # noqa: F811
    monkeypatch.setattr(webclip, "fetch_icon", lambda url: "")
    made = client.post("/bookmarks", json={"url": "https://paper.example/a"}).json()
    assert made["facts"] == {}
    kept = client.post(f"/bookmarks/{made['id']}/refresh").json()
    assert kept["facts"] == FACTS
    rows = client.get("/bookmarks").json()
    assert next(b for b in rows if b["id"] == made["id"])["facts"] == FACTS, "the picker's row"
    gone = client.delete(f"/bookmarks/{made['id']}/preview").json()
    assert gone["bookmark"]["facts"] == {} and gone["kept"]["facts"] == FACTS
    back = client.put(f"/bookmarks/{made['id']}/preview", json=gone["kept"]).json()
    assert back["facts"] == FACTS
    moved = client.put(f"/bookmarks/{made['id']}", json={"url": "https://other.example/"}).json()
    assert moved["facts"] == {}, "they were the old page's"


def test_a_synced_link_brings_them_along(client, online) -> None:  # noqa: F811
    from tessellate.entry.sync_bookmarks import Bookmarks
    from tessellate.core.database import Bookmark

    kind = Bookmarks()
    row = Bookmark(url="https://paper.example/a", title="", note="", group_name="", tags="", excerpt="", facts=json.dumps(FACTS))
    line = kind.record(row)
    assert line["facts"] == FACTS and json.loads(kind.values(line)["facts"]) == FACTS
    row.facts = ""
    assert "facts" not in kind.record(row) and kind.values({"url": "https://a.example", "facts": ["no"]})["facts"] == ""


def test_a_look_up_reads_the_page_or_the_dois_record(client, online) -> None:  # noqa: F811
    got = client.get("/links/source", params={"url": "https://paper.example/a"}).json()
    assert got == {"title": "Deep learning | Nature", **FACTS, "source": "https://paper.example/a"}
    _, pages, log = online
    pages["doi.org"] = FakeResponse(200, json.dumps(RECORD).encode(), {"content-type": "application/vnd.citationstyles.csl+json"})
    got = client.get("/links/source", params={"url": "doi:10.1038/nature14539."}).json()
    assert got == {
        "title": "Deep learning", "author": "LeCun, Yann; World Health Organization", "published": "2015-05-27", "site": "Springer",
        "journal": "Nature", "volume": "521(7553), 436-444", "source": "https://doi.org/10.1038/nature14539",
    }  # fmt: skip
    pages["doi.org"] = FakeResponse(404, b"")
    said = client.get("/links/source", params={"url": "10.1038/nature1"})
    assert said.status_code == 404 and "10.1038/nature1" in said.json()["detail"]


def test_a_look_up_waits_for_the_web_switch(client, net, app_state) -> None:  # noqa: F811
    app_state.set_preference("web_search_enabled", False)
    said = client.get("/links/source", params={"url": "https://paper.example/a"})
    assert said.status_code == 403 and "Settings, Web search" in said.json()["detail"] and net[2] == [], "nothing was asked"


@pytest.mark.parametrize(
    ("said", "doi"),
    [("https://doi.org/10.1000/a(b)c).", "10.1000/a(b)c"), ("see 10.1000/x, and", "10.1000/x"), ("version 10.2/3", ""), ("", "")],
)
def test_a_doi_ends_where_its_sentence_goes_on(said: str, doi: str) -> None:
    assert source_lookup.doi_in(said) == doi
