"""POST /library/meta/restore validates its items: a missing or non-numeric id is a 422, not a KeyError or ValueError 500."""

from __future__ import annotations

import pytest

from tessellate.core import deps
from tessellate.core.database import Document


@pytest.fixture()
def doc_id(app_state):
    s = deps.get_db().session()
    d = Document(title="One", content="a")
    s.add(d)
    s.commit()
    i = d.id
    s.close()
    return i


@pytest.mark.parametrize("item", [{}, {"tags": ["a"]}, {"id": "abc"}, {"id": None}, {"id": [1]}, {"id": 2**70}])
def test_a_bad_id_is_a_422(client, item):
    reply = client.post("/library/meta/restore", json={"kind": "document", "items": [item]})
    assert reply.status_code == 422


def test_undo_of_a_bulk_edit_still_restores(client, doc_id):
    out = client.post("/library/meta/bulk", json={"kind": "document", "ids": [doc_id], "add": ["x"], "category": "C"}).json()
    undone = client.post("/library/meta/restore", json={"kind": "document", "items": out["before"]})
    assert undone.status_code == 200
    (row,) = client.get("/library/meta", params={"kind": "document", "ids": str(doc_id)}).json()["items"]
    assert row["tags"] == [] and row["category"] is None
