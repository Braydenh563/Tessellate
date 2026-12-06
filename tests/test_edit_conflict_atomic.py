"""L-general-119: the stale-edit check and the write are one step.

Two PUTs carrying one `base_hash` both passed the check (each read the text
before either wrote) and the later silently overwrote the earlier: 200 and 200
in 20 of 25 rounds. The check and the write now run under one lock per note,
document and file, so exactly one of two such saves wins and the other gets the
409 with the text that is there. A pause inside the write makes the overlap
certain rather than likely.
"""

from __future__ import annotations

import io
import threading
import time

import pytest

from tessellate.api import routes_documents, routes_entries, routes_files
from tessellate.core import docview
from tessellate.entry import editing

ROUNDS = 6


def _race(send, bodies):
    """Fire one request per body at once; the status codes."""
    gate = threading.Barrier(len(bodies))
    codes: list[int] = [0] * len(bodies)

    def go(i):
        gate.wait()
        codes[i] = send(bodies[i]).status_code

    threads = [threading.Thread(target=go, args=(i,)) for i in range(len(bodies))]
    for t in threads:
        t.start()
    for t in threads:
        t.join()
    return codes


@pytest.fixture()
def slow_writes(monkeypatch):
    """A pause between the check and the write, wide enough that an unlocked pair overlaps."""
    real_update = editing.update
    monkeypatch.setattr(routes_entries.editing, "update", lambda *a, **k: (time.sleep(0.15), real_update(*a, **k))[1])
    real_record = routes_documents._record_document_revision

    def slow(*a, **k):
        time.sleep(0.15)
        return real_record(*a, **k)

    monkeypatch.setattr(routes_documents, "_record_document_revision", slow)
    real_write = docview.write_text_file
    monkeypatch.setattr(routes_files.docview, "write_text_file", lambda *a, **k: (time.sleep(0.15), real_write(*a, **k))[1])


def test_two_saves_of_one_note_from_one_base_do_not_both_win(client, slow_writes):
    for _ in range(ROUNDS):
        note = client.post("/entries", json={"content": "the base text"}).json()
        codes = _race(
            lambda b: client.put(f"/entries/{note['id']}", json=b),
            [{"content": "window one", "base_hash": note["content_hash"]}, {"content": "window two", "base_hash": note["content_hash"]}],
        )
        assert sorted(codes) == [200, 409], codes
        kept = client.get(f"/entries/{note['id']}").json()["content"]
        assert kept in ("window one", "window two")


def test_two_saves_of_one_document_from_one_base_do_not_both_win(client, slow_writes):
    for _ in range(ROUNDS):
        doc = client.post("/documents", json={"title": "d", "content": "the base text"}).json()
        full = client.get(f"/documents/{doc['id']}").json()
        codes = _race(
            lambda b: client.put(f"/documents/{doc['id']}", json=b),
            [{"content": "window one", "base_hash": full["content_hash"]}, {"content": "window two", "base_hash": full["content_hash"]}],
        )
        assert sorted(codes) == [200, 409], codes


def test_two_saves_of_one_file_from_one_base_do_not_both_win(client, slow_writes):
    entry = client.post("/entries", json={"content": "a note with a file"}).json()
    up = client.post(f"/entries/{entry['id']}/files", files={"file": ("a.md", io.BytesIO(b"base\n"), "text/markdown")})
    assert up.status_code == 201, up.text
    attachment_id = up.json()["attachments"][-1]["id"]
    for _ in range(ROUNDS):
        read = client.get(f"/files/{attachment_id}/text").json()
        codes = _race(
            lambda b: client.put(f"/files/{attachment_id}/text", json=b),
            [{"text": f"one {time.time()}\n", "base_hash": read["content_hash"]}, {"text": f"two {time.time()}\n", "base_hash": read["content_hash"]}],
        )
        assert sorted(codes) == [200, 409], codes


def test_saves_of_different_notes_do_not_wait_on_each_other(client, monkeypatch):
    """Both writes must be inside `update` at once: each waits at a two-party
    barrier there, so a lock shared across notes would leave the first waiting
    alone until the barrier times out and its save fails. No clock is read."""
    first = client.post("/entries", json={"content": "first"}).json()
    second = client.post("/entries", json={"content": "second"}).json()
    both_inside = threading.Barrier(2, timeout=5)
    real_update = editing.update
    monkeypatch.setattr(routes_entries.editing, "update", lambda *a, **k: (both_inside.wait(), real_update(*a, **k))[1])
    codes = _race(
        lambda b: client.put(f"/entries/{b['id']}", json={"content": b["text"], "base_hash": b["hash"]}),
        [{"id": first["id"], "text": "a", "hash": first["content_hash"]}, {"id": second["id"], "text": "b", "hash": second["content_hash"]}],
    )
    assert codes == [200, 200]
    assert not both_inside.broken
