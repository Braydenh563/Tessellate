"""Saved live queries (GRAPH_PLAN KG7, INBOX 528).

One evaluator (`entry/query.py`, `GET /entries/query`) answers the
structural half of the notes filter: `type:`, `prop:`, `links:`, `rel:`,
`entity:`, `tag:`, words, and `-` before any of them. The list, the table and
the graph all take its ids, so the done-when (one query, the same ids in all
three) is the route answering once.
"""

from __future__ import annotations

from tessellate.entry.query import parse


def test_the_grammar():
    q = parse('type:meeting prop:status=open prop:effort>2 -tag:old links:[[Kiln plan]] rel:supports entity:"Sam Lee" fire')
    kinds = [(t.kind, t.key, t.op, t.value, t.negate) for t in q]
    assert ("type", None, "=", "meeting", False) in kinds
    assert ("prop", "status", "=", "open", False) in kinds
    assert ("prop", "effort", ">", "2", False) in kinds
    assert ("tag", None, "=", "old", True) in kinds
    assert ("links", None, "=", "Kiln plan", False) in kinds
    assert ("rel", None, "=", "supports", False) in kinds
    assert ("entity", None, "=", "Sam Lee", False) in kinds
    assert ("word", None, "=", "fire", False) in kinds


def _note(client, text, **extra):
    return client.post("/entries", json={"content": text, **extra}).json()


def _ids(client, q):
    response = client.get("/entries/query", params={"q": q})
    assert response.status_code == 200, response.text
    return response.json()["ids"]


def test_type_and_props_and_negation(client):
    a = _note(client, "---\ntype: Meeting\nstatus: open\neffort: 3\n---\n# Standup")
    b = _note(client, "---\ntype: Meeting\nstatus: done\neffort: 1\n---\n# Retro")
    c = _note(client, "---\nstatus: open\n---\n# Kiln plan")
    assert set(_ids(client, "type:meeting")) == {a["id"], b["id"]}
    assert _ids(client, "type:meeting prop:status=open") == [a["id"]]
    assert set(_ids(client, "prop:status=open")) == {a["id"], c["id"]}
    assert _ids(client, "prop:effort>2") == [a["id"]]
    assert _ids(client, "type:meeting -prop:status=open") == [b["id"]]
    assert set(_ids(client, "prop:effort")) == {a["id"], b["id"]}


def test_links_rel_entity_and_words(client, session):
    from tessellate.core.database import Entity, EntityMention

    target = _note(client, "# Kiln plan\n\nbody")
    holder = _note(client, "# Firing\n\nsee [[Kiln plan]] for the fire")
    other = _note(client, "# Glaze\n\nnothing to fire")
    client.post(f"/entries/{other['id']}/links", json={"target_id": holder["id"], "link_type": "supports"})
    sam = Entity(name="Sam Lee", aliases=["Sam"])
    session.add(sam)
    session.flush()
    session.add(EntityMention(entity_id=sam.id, entry_id=other["id"]))
    session.commit()
    assert _ids(client, "links:[[Kiln plan]]") == [holder["id"]]
    assert set(_ids(client, "rel:supports")) == {holder["id"], other["id"]}
    assert set(_ids(client, 'rel:"Supported by"')) == {holder["id"], other["id"]}
    assert _ids(client, 'entity:"Sam"') == [other["id"]]
    assert set(_ids(client, "fire")) == {holder["id"], other["id"]}
    assert _ids(client, "fire -entity:Sam") == [holder["id"]]
    assert target["id"] not in _ids(client, "fire")


def test_a_private_note_is_never_matched_by_its_words(client, session):
    from tessellate.core.database import Entry

    made = _note(client, "secret kiln words")
    session.get(Entry, made["id"]).is_private = True
    session.commit()
    assert _ids(client, "kiln") == []


def test_the_table_has_the_properties_as_columns(client):
    _note(client, "---\ntype: Meeting\nstatus: open\nowner: Priya\n---\n# Standup")
    _note(client, "---\ntype: Meeting\nstatus: done\n---\n# Retro")
    body = client.get("/entries/query", params={"q": "type:meeting"}).json()
    assert body["columns"][:2] == ["type", "status"]
    assert "owner" in body["columns"]
    rows = {r["title"]: r for r in body["rows"]}
    assert rows["Standup"]["properties"]["status"] == ["open"]
    assert [r["id"] for r in body["rows"]] == body["ids"]


def test_an_empty_or_plain_query_is_refused_politely(client):
    assert client.get("/entries/query", params={"q": ""}).json() == {"ids": [], "columns": [], "rows": [], "structural": False, "rollups": {}}


def test_a_value_with_spaces_is_quoted_after_the_operator():
    """The owner, 2026-10-10: "is it possible to add and customise the
    metadata a little more??". A property's value on a card and in the
    graph's panel is a press that finds the notes with it, and a value like
    "in progress" is written `prop:status="in progress"`; the token used to
    stop at the space, so the question was about `"in`."""
    q = parse('prop:status="in progress" -prop:owner!="Sam Lee" fire')
    kinds = [(t.kind, t.key, t.op, t.value, t.negate) for t in q]
    assert ("prop", "status", "=", "in progress", False) in kinds
    assert ("prop", "owner", "!=", "Sam Lee", True) in kinds
    assert ("word", None, "=", "fire", False) in kinds


def test_a_quoted_value_finds_its_notes(client):
    a = _note(client, "---\nstatus: in progress\n---\n# Glaze")
    _note(client, "---\nstatus: done\n---\n# Kiln")
    assert _ids(client, 'prop:status="in progress"') == [a["id"]]


def test_a_property_named_with_a_space_is_asked_for_in_quotes(client):
    ids = [client.post("/entries", json={"content": f'---\nraise with: "[[@{name}]]"\n---\n# {name}'}).json()["id"] for name in ("Sam Lee", "Kay")]

    def found(q):
        return client.get("/entries/query", params={"q": q}).json()["ids"]

    assert found('prop:"raise with"="@Sam Lee"') == [ids[0]]
    assert found('prop:"raise with"=@Kay') == [ids[1]]
    assert found('-prop:"raise with"="@Sam Lee"') == [ids[1]]
    assert sorted(found('prop:"raise with"')) == sorted(ids)
    assert [(t.kind, t.key, t.value) for t in parse('prop:"raise with"="@Sam Lee" lunch')] == [("prop", "raise with", "@Sam Lee"), ("word", None, "lunch")]
