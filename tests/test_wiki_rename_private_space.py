"""A rename inside an open private space: its own links follow, everything stays sealed, and nothing leaves it."""

from __future__ import annotations

import pytest

from tessellate.core import deps
from tests.test_wiki_rename_safety import (  # noqa: F401  # `signed_in` is its fixture
    PASSWORD,
    _ask,
    _content,
    _document,
    _edit,
    _note,
    _ok,
    _retitle,
    signed_in,
)

OLD, NEW = "Vermilion heron plan", "Cobalt ibis plan"


@pytest.fixture
def vault_space(client):
    space = _ok(client.post("/spaces", json={"name": "Vault", "is_private": True}))["id"]
    _ok(client.post("/private-spaces/unlock", json={"secret": PASSWORD}))
    return {"X-Workspace-ID": space}


def _on_disk() -> bytes:
    """Every byte the database holds, the write-ahead log included."""
    root = deps.get_config().data_dir
    return b"".join(path.read_bytes().lower() for path in root.glob("*.db*"))


def _nothing_readable_on_disk():
    disk = _on_disk()
    for word in (b"vermilion", b"cobalt", b"heron", b"ibis"):
        assert word not in disk, word


def _read(client, kind, item_id, inside):
    return _ok(client.get(f"/{kind}/{item_id}", headers=inside))["content"]


@pytest.mark.parametrize("asked_from", ["inside", "all"])
def test_a_note_renamed_in_a_private_space_takes_that_spaces_links(client, vault_space, asked_from):
    view = vault_space if asked_from == "inside" else {"X-Workspace-ID": "all"}
    target = _note(client, OLD, **vault_space)
    full = _note(client, f"See [[{OLD}]]", **vault_space)
    short = _note(client, "And [[Vermilion heron|that]]", **vault_space)
    doc = _document(client, "Index", f"[[{OLD}]]", **vault_space)

    offer = _ok(client.put(f"/entries/{target['id']}", json={"content": NEW}, headers=view))["wiki_rename"]
    assert (offer["notes"], offer["documents"]) == (2, 1)
    assert "blocked" not in offer and "private" not in offer and "locked" not in offer

    done = _ok(_ask(client, "entries", target["id"], offer["old"], **view))
    assert done["rewritten"] == 3
    assert _read(client, "entries", full["id"], vault_space) == f"See [[{NEW}]]"
    assert _read(client, "entries", short["id"], vault_space) == f"And [[{NEW}|that]]"
    assert _read(client, "documents", doc["id"], vault_space) == f"[[{NEW}]]"
    _nothing_readable_on_disk()

    back = _ok(client.post("/entries/wiki/undo", json={"notes": done["notes"], "documents": done["documents"]}, headers=view))
    assert back["restored"] == 3
    assert _read(client, "entries", full["id"], vault_space) == f"See [[{OLD}]]"
    assert _read(client, "documents", doc["id"], vault_space) == f"[[{OLD}]]"
    _nothing_readable_on_disk()


def test_a_document_renamed_in_a_private_space_takes_that_spaces_links_only(client, vault_space):
    outside = _note(client, f"Out here [[{OLD}]]")
    document = _document(client, OLD, **vault_space)
    inside = _note(client, f"See [[{OLD}]]", **vault_space)
    _retitle(client, document["id"], NEW, **vault_space)

    every = {"X-Workspace-ID": "all"}
    offer = _ok(_ask(client, "documents", document["id"], OLD, preview=True, **every))
    assert offer["notes"] == 1 and "documents" not in offer and "blocked" not in offer
    assert _ok(_ask(client, "documents", document["id"], OLD, **every))["rewritten"] == 1
    assert _read(client, "entries", inside["id"], vault_space) == f"See [[{NEW}]]"
    assert _content(client, "entries", outside["id"]) == f"Out here [[{OLD}]]"
    assert b"cobalt" not in _on_disk()


def test_a_locked_private_space_tells_and_changes_nothing(client, vault_space):
    target = _note(client, OLD, **vault_space)
    _note(client, f"See [[{OLD}]]", **vault_space)
    _edit_in = client.put(f"/entries/{target['id']}", json={"content": NEW}, headers=vault_space)
    offer = _ok(_edit_in)["wiki_rename"]
    done = _ok(_ask(client, "entries", target["id"], offer["old"], **vault_space))
    client.post("/private-spaces/lock")

    for headers in (vault_space, {"X-Workspace-ID": "all"}):
        asked = _ask(client, "entries", target["id"], OLD, preview=True, **headers)
        assert asked.status_code >= 400 and "heron" not in asked.text.lower(), asked.text
        back = client.post("/entries/wiki/undo", json={"notes": done["notes"], "documents": []}, headers=headers)
        assert back.status_code >= 400 or back.json()["restored"] == 0, back.text
    _nothing_readable_on_disk()
