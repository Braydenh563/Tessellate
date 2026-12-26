"""Two tabs that idle out in one moment both seal their typed words on the server, and neither set is lost.

Driven in the app before the fix: "kestrel" in Capture in one tab, "merlin" in the other, both locked at once; after the
unlock both showed "merlin" and "kestrel" was nowhere.
"""

from __future__ import annotations

import pytest
from tests.test_lock_elsewhere_3171 import _tab


@pytest.fixture
def key():
    from tessellate.core import crypto, vault

    vault.set_key(crypto.new_dek())
    yield
    vault.set_key(None)


def _lock(client, **fields) -> dict:
    return client.put("/kept-words", json={"fields": fields, "add": True})


def test_a_second_lock_keeps_the_first_ones_words(client, key):
    _lock(client, **{"entry-content": "kestrel"})
    _lock(client, **{"entry-content": "merlin", "chat-input": "asked"})
    kept = client.get("/kept-words").json()
    assert kept["fields"] == {"entry-content": "merlin", "chat-input": "asked"}
    assert kept["more"] == [{"entry-content": "kestrel"}]


def test_a_held_draft_saved_between_locks_leaves_every_set(client, key):
    _lock(client, **{"entry-content": "kestrel"})
    _lock(client, **{"entry-content": "merlin"})
    client.put("/kept-words", json={"held": {"note:4": "a draft"}})
    kept = client.get("/kept-words").json()
    assert [kept["fields"], *kept["more"]] == [{"entry-content": "merlin"}, {"entry-content": "kestrel"}]


def test_the_same_words_are_kept_once_and_the_unlock_clears_every_set(client, key):
    for words in ("kestrel", "merlin", "kestrel"):
        _lock(client, **{"entry-content": words})
    assert client.get("/kept-words").json()["more"] == [{"entry-content": "merlin"}]
    client.put("/kept-words", json={"fields": {"entry-content": "merlin"}})
    assert client.get("/kept-words").json()["more"] == [], "what the page hands back is all that waits"
    client.delete("/kept-words")
    kept = client.get("/kept-words").json()
    assert kept["fields"] == {} and kept["more"] == []


def test_the_cap_counts_every_set(client, key):
    """Refused, so the page keeps its words: never a set dropped to make room."""
    assert _lock(client, **{"entry-content": "k" * 300_000}).status_code == 200
    assert _lock(client, **{"entry-content": "m" * 300_000}).status_code == 413
    assert client.get("/kept-words").json()["fields"]["entry-content"][0] == "k"


TWO = """
const both = [{ "entry-content": "merlin" }, { "entry-content": "kestrel" }];
api = async (path, o = {}) => { if (o.method === "DELETE") both.length = 0; if (o.method === "PUT") both.splice(0, 9, ...[JSON.parse(o.body)].flatMap((b) => [b.fields, ...(b.more || [])])); };
apiJson = async (path, o) => (o.method ? api(path, o) : { fields: both[0] || {}, more: both.slice(1), held: {} });
await typedWords("restore");
out.sealed = sealedNow().map((one) => one[1]); out.there = both;
"""


def _two(**how) -> dict:
    return _tab(TWO, **how)


def test_the_page_puts_the_newest_back_and_the_other_waits_sealed():
    got = _two()
    assert got["page"]["entry-content"] == "merlin"
    assert got["sealed"] == [{"entry-content": "kestrel"}] and got["there"] == []


def test_with_no_key_the_other_set_waits_on_the_server():
    got = _two(key=False)
    assert got["page"]["entry-content"] == "merlin" and got["there"] == [{"entry-content": "kestrel"}]


def test_a_lock_adds_its_set():
    got = _tab('page["entry-content"].value = "kestrel"; await typedWords("keep");')
    assert got["puts"][0]["add"] is True
