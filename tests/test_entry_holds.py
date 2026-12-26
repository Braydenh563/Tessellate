"""L-ui-modernisation-8504: a small preview reads a note's words only, so a note that holds only a sketch, a
picture, a file, a recording, a table or an embed read as empty. One sentence, `holds`, says what else it holds."""

from __future__ import annotations

from types import SimpleNamespace

import pytest

from tessellate.entry.holds import holds

PNG = b"\x89PNG\r\n\x1a\n" + b"\x00" * 64


def _att(name: str, mime: str):
    return SimpleNamespace(filename=name, mime=mime)


@pytest.mark.parametrize(
    "content, attachments, sketches, said",
    [
        ("", [], (), ""),
        ("Just words, `![x](/media/a.png)` in code.", [], (), ""),
        ("```\n| a | b |\n|---|---|\n![[x.pdf]]\n```", [], (), ""),
        ("Cat\n\n![Cat](/media/a.png)", [], ("a.png",), "A sketch"),
        ("![](/media/a.png)\n![](/media/b.png)", [], ("a.png", "b.png"), "2 sketches"),
        ("![](/media/a.png)", [], (), "1 picture"),
        ("![a](/media/a.png) ![again](/media/a.png)", [], (), "1 picture"),
        ("![[harbour.png|360|left]] Harbour walk", [], (), "1 picture"),
        ("![](/media/a.png)", [_att("b.jpg", "image/jpeg"), _att("c.pdf", "application/pdf")], (), "2 pictures, 1 file"),
        ("", [_att("take.m4a", "audio/mp4")], (), "1 recording"),
        ("![[take.webm]]", [], (), "1 recording"),
        ("![[plan.pdf]]", [_att("plan.pdf", "application/pdf")], (), "1 file"),
        ("![[plan]]", [_att("plan.pdf", "application/pdf")], (), "1 file"),
        ("![[Standup]]", [], (), "1 embed"),
        ("![[board:12|House jobs]]", [], (), "A board"),
        ("![[map:3]]", [], (), "A mind map"),
        ("| a | b |\n|---|---|\n| 1 | 2 |", [], (), "A table"),
        ("a | b\n--|--\n1 | 2\n\n| c |\n| - |\n| 3 |", [], (), "2 tables"),
        ("Above\n---\nBelow | not a table", [], (), ""),
        ("```mermaid\ngraph TD; A-->B\n```", [], (), "A diagram"),
        ("![](/media/a.png)\n\n| a |\n|---|", [], (), "1 picture, a table"),
        ("---\ncover: ![[x.png]]\n---\n", [], (), ""),
    ],
)
def test_holds_says_what_a_note_holds_besides_words(content, attachments, sketches, said):
    assert holds(content, attachments, frozenset(sketches)) == said


def _sketch(client) -> str:
    made = client.post("/media/upload", files={"file": ("sketch-2026-12-26-10-00-00.png", PNG, "image/png")})
    assert made.status_code == 200, made.text
    return made.json()["url"]


def _note(client, content: str, **more) -> dict:
    made = client.post("/entries", json={"content": content, **more})
    assert made.status_code == 201, made.text
    return made.json()


def test_the_note_and_the_lists_say_it_from_the_whole_text(client):
    url = _sketch(client)
    sketch = _note(client, f"Cat\n\n![Cat]({url})")
    long = _note(client, "Long\n\n" + "word " * 200 + "\n\n| a |\n|---|\n| 1 |")
    plain = _note(client, "Only words")
    assert sketch["holds"] == "A sketch"
    one = client.get(f"/entries/{sketch['id']}").json()
    assert one["holds"] == "A sketch"
    rows = {row["id"]: row for row in client.get("/entries?preview=300").json()}
    assert rows[sketch["id"]]["holds"] == "A sketch"
    assert rows[long["id"]]["content_truncated"] and rows[long["id"]]["holds"] == "A table"
    #: Left out when there is nothing to say: the list's bytes are budgeted.
    assert "holds" not in rows[plain["id"]] and "holds" not in plain


def test_an_attached_file_is_said(client):
    note = _note(client, "Receipts")
    sent = client.post(f"/entries/{note['id']}/files", files={"file": ("scan.pdf", b"%PDF-1.4 x", "application/pdf")})
    assert sent.status_code in (200, 201), sent.text
    one = client.get(f"/entries/{note['id']}").json()
    assert one["holds"] == "1 file"
    feed = client.get("/timeline").json()["rows"]
    row = next(r for r in feed if r["id"] == note["id"] and r["kind"] == "note")
    assert row["holds"] == "1 file"


def test_timeline_rows_say_it(client):
    url = _sketch(client)
    sketch = _note(client, f"![]({url})")
    plain = _note(client, "Only words")
    rows = {row["id"]: row for row in client.get("/timeline").json()["rows"] if row["kind"] == "note"}
    assert rows[sketch["id"]]["holds"] == "A sketch"
    assert "holds" not in rows[plain["id"]]


@pytest.mark.usefixtures("open_vault")
def test_a_private_note_says_nothing(client):
    note = _note(client, "Secret\n\n![x](/media/x.png)")
    #: Attached first: a private note refuses nothing already on it.
    attached = client.post(f"/entries/{note['id']}/files", files={"file": ("a.pdf", b"%PDF-1.4 x", "application/pdf")})
    sealed = client.post(f"/entries/{note['id']}/privacy", json={"private": True})
    assert (attached.status_code, sealed.status_code) == (201, 200)
    one = client.get(f"/entries/{note['id']}").json()
    feed = client.get("/timeline").json()["rows"]
    assert "holds" not in one
    for row in feed:
        assert "holds" not in row
