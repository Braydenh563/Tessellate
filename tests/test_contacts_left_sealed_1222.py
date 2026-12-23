"""A contact an older version left sealed and marked ordinary, its private space gone, is private again (L-general-3460)."""

from __future__ import annotations

from sqlalchemy import text

from tessellate.core import crypto, vault
from tessellate.core.database import Contact, Space
from tessellate.entry import private_files


def test_a_sealed_contact_marked_ordinary_is_private_before_its_next_edit(session):
    key = crypto.new_dek()
    vault.set_key(key)
    session.add(Space(id="shut", name="Shut", is_private=True))
    rows = {name: Contact(name=name, workspace_id=space) for name, space in (("Left", "default"), ("Open", "default"), ("Inside", "shut"))}
    session.add_all(rows.values())
    session.commit()
    ids = {name: row.id for name, row in rows.items()}
    for name in ("Left", "Inside"):
        session.execute(text("UPDATE contacts SET name = :n, is_private = 0 WHERE id = :i"), {"n": crypto.encrypt(key, name), "i": ids[name]})
    session.commit()
    session.expire_all()
    assert private_files.mark_sealed_contacts(session) == 1
    session.expire_all()
    assert {name: session.get(Contact, i).is_private for name, i in ids.items()} == {"Left": True, "Open": False, "Inside": False}
    session.get(Contact, ids["Left"]).description = "lives at 4417"
    session.commit()
    stored = session.execute(text("SELECT name, description FROM contacts WHERE id = :i"), {"i": ids["Left"]}).one()
    assert all(crypto.is_encrypted(value) for value in stored)
    assert private_files.mark_sealed_contacts(session) == 0
    vault.close()
