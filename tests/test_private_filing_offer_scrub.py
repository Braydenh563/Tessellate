"""A note made private leaves no word of it in a filing offer (audit 2026-12-21, B1).

`filing_offer` on another note held the sealed note's first line as a link
`name`, and the sealed note's own offer held a title drawn from its text; both
stayed readable in the database file and in every backup.
"""

from __future__ import annotations

import json

import pytest

from tessellate.core import deps, vault
from tessellate.core.database import Entry
from tessellate.entry import manager_private


@pytest.fixture(autouse=True)
def open_vault(session):
    vault.close()
    vault.create(session, "test-passphrase")
    session.commit()
    yield
    vault.close()


def test_sealing_a_note_clears_its_offer_and_links_to_it(client):
    a = client.post("/entries", json={"content": "# Ocelot survey\n\nCounts of Ocelot."}).json()["id"]
    b = client.post("/entries", json={"content": "# Other\n\nSomething else."}).json()["id"]
    c = client.post("/entries", json={"content": "# Third\n\nAnother."}).json()["id"]
    with deps.get_db().session() as s:
        link_a = {"id": a, "name": "Ocelot survey secretname", "type": "related", "why": "both name Ocelot"}
        link_c = {"id": c, "name": "Third", "type": "related", "why": "x"}
        s.get(Entry, b).filing_offer = json.dumps({"title": "", "links": [link_a, link_c], "dropped": [a], "title_dropped": False})
        s.get(Entry, a).filing_offer = json.dumps({"title": "Ocelot survey secretname", "links": [link_c], "dropped": [], "title_dropped": False})
        s.commit()
        manager_private.set_private(s, s.get(Entry, a), True)
        s.commit()
        raw_b = s.get(Entry, b).filing_offer
        assert "secretname" not in raw_b
        kept = json.loads(raw_b)
        assert [link["id"] for link in kept["links"]] == [c]
        assert a not in kept["dropped"]
        assert (s.get(Entry, a).filing_offer or "") == ""
