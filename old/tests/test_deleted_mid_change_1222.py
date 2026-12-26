"""A row deleted by one request while another changes it is a 404, never a 500 (security review 2026-12-22)."""

from __future__ import annotations

from sqlalchemy import text

from tessellate.core.deps import get_db
from tessellate.repo import relation_types


def _delete_first(monkeypatch, module, name, table, column, key):
    """The named step of the change runs just after another connection deleted the row."""
    real = getattr(module, name)

    def gone_then(*args, **kwargs):
        with get_db().engine.begin() as other:
            other.execute(text(f"DELETE FROM {table} WHERE {column} = :key"), {"key": key})
        return real(*args, **kwargs)

    monkeypatch.setattr(module, name, gone_then)


def test_a_link_kind_deleted_while_it_is_renamed(client, monkeypatch):
    key = client.post("/relation-types", json={"name": "Feeds"}).json()["key"]
    _delete_first(monkeypatch, relation_types, "_clean", "relation_types", "key", key)
    answer = client.patch(f"/relation-types/{key}", json={"name": "Eats"})
    assert (answer.status_code, answer.json()["code"]) == (404, "not_found")
    monkeypatch.undo()
    assert key not in str(client.get("/relation-types").json())
