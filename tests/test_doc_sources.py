"""The sources manager: one list of the sources every document defines, and the edits the page makes from it.

The route (`GET /documents/sources`) and the engine's `sourcesIn` read the same lines the same way.
"""

from __future__ import annotations

import pytest

from tessellate.core import cited_sources

from tests.test_doc_refs import _js, node

LEE = 'Lee, Kim (2020). "Short naps". In Sleep, 12(3), 44-59. https://doi.org/10.1000/ab12.'
TEXT = f"""---
title: x
---
One [@lee, p. 4][@web] and again [-@lee].

```
[@hidden]: not a source
[@web]
```

[Bibliography: ghost]

[@lee]: {LEE}
[@web]: <https://www.example.org/page/>
[@ghost]: Ghost, A. (1999). "Listed only".
[@idle]: Idle, B. (2001). "Never used".
"""
FOUND = [("lee", LEE, 2), ("web", "<https://www.example.org/page/>", 1), ("ghost", 'Ghost, A. (1999). "Listed only".', 1), ("idle", 'Idle, B. (2001). "Never used".', 0)]


def test_a_text_gives_its_sources_with_how_often_each_is_cited() -> None:
    assert [(one["key"], one["said"], one["uses"]) for one in cited_sources.sources_in(TEXT)] == FOUND
    assert cited_sources.sources_in("no sources [@lee]") == []


@node
def test_the_page_reads_the_same_sources() -> None:
    got = _js("R.sourcesIn(given.text).map((s) => [s.key, s.said, s.uses])", text=TEXT)
    assert got == [list(one) for one in FOUND]


@node
def test_the_same_source_is_told_by_doi_address_or_title_and_year() -> None:
    said = [
        LEE,
        'Lee, K. (2020). "Short Naps". doi:10.1000/AB12',
        'Other (1990). "A". https://example.org/page',
        "<http://www.example.org/page/>",
        'Kim (2020). "short naps".',
        'Kim (2021). "Short naps".',
    ]
    got = _js("R.grouped(given.said.map((s, i) => ({ key: `k${i}`, said: s })), C.parse).map((g) => g.map((s) => s.key))", said=said)
    assert got == [["k0", "k1", "k4"], ["k2", "k3"], ["k5"]]


@node
def test_a_merge_rewrites_the_marks_and_drops_the_second_line() -> None:
    text = "A [@b, p. 2] and [-@b] but `[@b]`.\n\n[Bibliography: a, b]\n\n[@a]: One.\n[@b]: One again.\n"
    assert _js("R.mergeKeys(given.text, 'b', 'a')", text=text) == "A [@a, p. 2] and [-@a] but `[@b]`.\n\n[Bibliography: a]\n\n[@a]: One.\n"


@node
def test_an_unused_source_is_removed_and_a_shared_one_reworded() -> None:
    text = "Words.\n\n[@a]: Old words.\n[@b]: Other.\n"
    assert _js("R.dropSource(given.text, 'b')", text=text) == "Words.\n\n[@a]: Old words.\n"
    assert _js("R.reword(given.text, 'Old words.', 'New words.', C.parse)", text=text) == "Words.\n\n[@a]: New words.\n[@b]: Other.\n"


def _make(client, title: str, content: str) -> int:
    return client.post("/documents", json={"title": title, "content": content}).json()["id"]


def test_the_route_lists_every_live_documents_sources(client) -> None:
    first = _make(client, "One", TEXT)
    second = _make(client, "Two", 'See [@a].\n\n[@a]: Lee (2020). "Short naps".\n')
    gone = _make(client, "Shelved", "[@z]: Zed.\n")
    client.put(f"/documents/{gone}/archive")
    got = client.get("/documents/sources").json()
    assert got["more"] is False
    assert [(s["document_id"], s["title"], s["key"], s["uses"]) for s in got["sources"]] == [
        (second, "Two", "a", 1),
        (first, "One", "lee", 2),
        (first, "One", "web", 1),
        (first, "One", "ghost", 1),
        (first, "One", "idle", 0),
    ]


@pytest.mark.parametrize("cap", [1])
def test_the_route_is_bounded_and_says_so(client, monkeypatch, cap) -> None:
    from tessellate.api import routes_documents

    monkeypatch.setattr(routes_documents, "SOURCES_MAX", cap)
    _make(client, "One", TEXT)
    got = client.get("/documents/sources").json()
    assert len(got["sources"]) == cap and got["more"] is True
