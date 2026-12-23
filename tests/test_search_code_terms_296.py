"""L-documents-296: a one-letter or symbol term finds the code file that holds it.

`/search?q=x = 1` returned total 0 while conf.py held it and `counts.code` read 33 with an empty list:
the list and the counts must agree, and a literal phrase finds its file."""

from __future__ import annotations

import pytest

from tests._clock import SUITE_NOW, pin_clock


@pytest.fixture()
def conf(session, monkeypatch):
    pin_clock(monkeypatch, SUITE_NOW)
    from tessellate.core.database import Document

    doc = Document(title="conf.py", content="import os\nx = 1\nname = 'zorbconf'\n", file_type="py")
    session.add(doc)
    session.flush()
    session.commit()
    return doc.id


def _code_hits(client, q: str) -> list[int]:
    got = client.get("/search", params={"q": q, "kind": "code"}).json()
    return [h["id"] for h in got["hits"] if h.get("kind") == "code"]


def test_a_literal_phrase_finds_the_code_file(client, conf):
    assert conf in _code_hits(client, "x = 1")


def test_a_one_letter_term_finds_the_code_file(client, conf):
    assert conf in _code_hits(client, "x")


def test_a_symbol_term_finds_the_code_file(client, conf):
    assert conf in _code_hits(client, "=")


def test_total_matches_the_list(client, conf):
    got = client.get("/search", params={"q": "x = 1"}).json()
    assert got["total"] == len(got["hits"]) and got["total"] >= 1


def test_a_word_finds_it_as_a_control(client, conf):
    assert conf in _code_hits(client, "zorbconf")


def test_a_query_of_stop_words_still_asks_for_nothing(client, conf):
    got = client.get("/search", params={"q": "how do I"}).json()
    assert got["hits"] == [] and got["found"]["code"] == 0


def test_found_and_hits_agree_for_a_symbol_query(client, conf):
    got = client.get("/search", params={"q": "x = 1"}).json()
    assert got["found"]["code"] == len([h for h in got["hits"] if h["kind"] == "code"]) == 1
    assert got["hits"][0]["snippet"] == "x = 1" and got["hits"][0]["type"] == "Python"


def test_a_code_hit_names_its_line_and_quotes_it_whole_l_documents_2126(client, session):
    from tessellate.core.database import Document

    body = "\n".join(f"line {i}" for i in range(1, 6001)) + "\n    result = zorbfind(a, b)  # why\nlast\n"
    doc = Document(title="big.py", content=body, file_type="py")
    session.add(doc)
    session.commit()
    for q in ("zorbfind", "result = zorbfind"):
        hit = next(h for h in client.get("/search", params={"q": q, "kind": "code"}).json()["hits"] if h["id"] == doc.id)
        assert hit.get("line") == 6001, (q, {k: hit[k] for k in ("snippet", "source")})
        assert hit["snippet"] == "result = zorbfind(a, b)  # why", q


def test_the_finder_opens_a_code_hit_on_its_line_l_documents_2126():
    from tests._app_js import JS_DIR

    #: The finder hands its row to the one opener (L-general-3325), which reads the line off it.
    assert "openThing(hit.kind, hit.id, { ...hit" in (JS_DIR / "search.js").read_text(encoding="utf-8")
    assert "item.line && jumpToDocLine(item.line - 1)" in (JS_DIR / "things-open.js").read_text(encoding="utf-8")
