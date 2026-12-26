"""Lane P (the owner, 2026-12-13: "can the composer search for and retrieve those all as well??"): Chat finds,
lists and picks boards, mind maps, documents, code files, diagrams, images, files and recordings as linked
results, with a model or none (CHAT_PLAN decision 75). Each link is an address the peek and the router read
(`#/library/board/N`, `#/docs/N`, `#/library/image/N`, `#/library/file/N`, `#/library/recording/N`). Fixed clock."""

from __future__ import annotations

import datetime as dt
import struct
import zlib

import pytest

from tessellate.ai import activity
from tests._clock import pin_clock
from tests.test_chat_quiz_route_l283 import _chat


def _png() -> bytes:
    def chunk(kind: bytes, body: bytes) -> bytes:
        return struct.pack(">I", len(body)) + kind + body + struct.pack(">I", zlib.crc32(kind + body))

    head = chunk(b"IHDR", struct.pack(">IIBBBBB", 1, 1, 8, 0, 0, 0, 0))
    return b"\x89PNG\r\n\x1a\n" + head + chunk(b"IDAT", zlib.compress(b"\x00\x00")) + chunk(b"IEND", b"")


@pytest.fixture(params=["none", "model"])
def chat(request, session, monkeypatch):
    pin_clock(monkeypatch, dt.datetime(2026, 12, 13, 10, 0))
    if request.param == "model":
        request.getfixturevalue("fake_ollama")
        request.getfixturevalue("fake_embeddings")
        client = request.getfixturevalue("ai_client")
    else:
        client = request.getfixturevalue("client")
    note = client.post("/entries", json={"content": "Garden note about tomatoes"}).json()
    client.post("/whiteboard/boards", json={"name": "Garden plan", "type": "board"})
    client.post("/whiteboard/boards", json={"name": "Garden ideas", "type": "map"})
    client.post("/documents", json={"title": "Garden budget", "content": "Seeds and soil cost"})
    client.post("/documents", json={"title": "Garden flow", "content": "graph TD; A-->B", "file_type": "mmd"})
    client.post("/documents", json={"title": "garden.py", "content": "print('garden')", "file_type": "py"})
    image = client.post("/media/upload", files={"file": ("garden.png", _png(), "image/png")}, data={"direct": "true"})
    attached = client.post(f"/entries/{note['id']}/files", files={"file": ("garden-list.txt", b"rake spade", "text/plain")})
    assert (image.status_code, attached.status_code) == (200, 201)
    return lambda q: _chat(client, q)["text"]


def test_every_kind_has_an_address():
    assert activity._link("image", 4, "Sunset") == "[**Sunset**](#/library/image/4)"  # noqa: SLF001
    assert activity._link("file", 5, "a.pdf") == "[**a.pdf**](#/library/file/5)"  # noqa: SLF001
    assert activity._link("recording", 6, "Standup") == "[**Standup**](#/library/recording/6)"  # noqa: SLF001


@pytest.mark.parametrize(("question", "link"), [
    ("which images do I have", "[**garden.png**](#/library/image/"),
    ("my images", "[**garden.png**](#/library/image/"),
    ("my files", "[**garden-list.txt**](#/library/file/"),
    ("show my files", "[**garden-list.txt**](#/library/file/"),
    ("list my code files", "[**garden.py**](#/docs/3)"),
    ("list my diagrams", "[**Garden flow**](#/docs/2)"),
    ("show my images about garden", "[**garden.png**](#/library/image/"),
    ("find my code files about garden", "[**garden.py**](#/docs/3)"),
])
def test_a_kind_asked_for_is_listed_with_links(chat, question, link):
    said = chat(question)
    assert link in said, said


def test_no_recordings_says_so(chat):
    assert "You have no recordings yet." in chat("my recordings")


@pytest.mark.parametrize(("question", "noun", "address"), [
    ("a random board", "board", "#/library/board/2"),
    ("give me a random mind map", "mind map", "#/library/board/3"),
    ("show me a random document", "document", "#/docs/1"),
    ("pick a random image", "image", "#/library/image/"),
    ("a random file", "file", "#/library/file/"),
    ("a random diagram", "diagram", "#/docs/2"),
])
def test_a_random_thing_of_a_kind_is_one_linked_pick(chat, question, noun, address):
    said = chat(question)
    assert ("picked at random" in said or "so it is the pick" in said) and noun in said and address in said, said
    assert said.count("](#/") == 1, said


def test_what_do_i_have_about_names_every_kind(chat):
    said = chat("what do I have about garden")
    for address in ("#/notes/1", "#/library/board/2", "#/library/board/3", "#/docs/1", "#/docs/2", "#/docs/3", "#/library/image/", "#/library/file/"):
        assert address in said, (address, said)
    assert said.startswith("About “garden” you have"), said

