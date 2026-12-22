"""The learned stores are fed by what the person does and listed on Settings, Adapt to me (L-general-2321)."""

from __future__ import annotations

from tessellate.ai import adapt, adapt_feeds, learning


def _source(session, source_id):
    return next(s for s in adapt.overview(session)["sources"] if s["id"] == source_id)


def test_a_dismissal_paces_that_kind(client, session):
    learning.record(session, kind="dismiss_tension", subject={"a": 1, "b": 2})
    assert [i["id"] for i in _source(session, "pacing")["items"]] == ["tension"]


def test_removing_a_learned_row_can_be_undone(client, session):
    learning.record(session, kind="dismiss_tension", subject={"a": 1, "b": 2})
    token = adapt.remove(session, "pacing", "tension")
    assert _source(session, "pacing")["items"] == []
    adapt.undo(session, token)
    assert _source(session, "pacing")["items"]


def test_the_switch_stops_the_store(client, session):
    adapt.set_on(False)
    try:
        assert adapt_feeds.pace("link", "less") is False
    finally:
        adapt.set_on(True)


def test_less_of_this_is_kept_and_shrinks_the_page(client, session):
    for _ in range(3):
        sent = client.post("/adapt/signal", json={"kind": "merge", "action": "less"})
        assert sent.json() == {"kept": True}
    assert adapt_feeds.limit("merge", 20) < 20 == adapt_feeds.limit("link_type", 20)
