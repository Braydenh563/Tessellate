"""The learned stores are fed by what the person does and listed on Settings, Adapt to me (L-general-2321)."""

from __future__ import annotations

import json
from datetime import datetime

import pytest

from tessellate.ai import adapt, adapt_feeds, adapt_pacing, adapt_store, insights, learning, tensions
from tessellate.api import remarks_warm, routes_entries_relations, routes_insights
from tessellate.core.database import Entry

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
        assert adapt_feeds.pace("link", "less") is None
    finally:
        adapt.set_on(True)


def test_less_of_this_is_kept_and_shrinks_the_page(client, session):
    for _ in range(3):
        sent = client.post("/adapt/signal", json={"kind": "merge", "action": "less"})
        assert sent.json()["kept"] is True
    assert adapt_feeds.limit("merge", 20) < 20 == adapt_feeds.limit("link_type", 20)


# --- the other suggestion cards, pacing obeyed, quiet hours (L-general-2321) ------------

#: A fixed clock: two in the afternoon, the hour the quiet tests learn.
NOW = datetime(2026, 3, 4, 14, 30).astimezone()


@pytest.fixture
def clock(monkeypatch):
    monkeypatch.setattr(adapt_feeds, "_now", lambda: NOW)
    return NOW


def _events(kind):
    data = adapt_store.read(adapt_feeds._dir(), adapt_pacing.NAME, {"events": []})
    return [e["action"] for e in data["events"] if e["kind"] == kind]


def _note(client, content, **extra):
    made = client.post("/entries", json={"content": content, **extra})
    assert made.status_code in (200, 201), made.text
    return made.json()["id"]


def _offer(session, entry_id, *tags):
    row = session.get(Entry, entry_id)
    row.suggested_tags = json.dumps(list(tags))
    session.commit()


def _quiet_now():
    """Enough ignored suggestions at this hour to make it quiet, under a kind no test counts."""
    for _ in range(4):
        adapt_feeds.pace("other", "less")


def test_the_insight_buttons_pace_insights_and_done_is_not_a_no(client, session):
    learning.record(session, kind="confirm_insight", subject={"key": "a"})
    learning.record(session, kind="dismiss_insight", subject={"key": "b"})
    learning.record(session, kind="dismiss_insight", subject={"key": "c", "reason": "done"})
    learning.record(session, kind="dismiss_resurface", subject={"entry_id": 1})
    assert _events("insight") == ["accept", "dismiss"]
    assert _events("resurface") == ["dismiss"]


def test_a_tag_answer_paces_tags_but_a_typed_tag_does_not(client, session):
    entry = _note(client, "A walk by the river", tags=["walks"])
    _offer(session, entry, "river", "spring")

    def post(body):
        return client.post(f"/entries/{entry}/suggested-tags", json=body)

    assert post({"take": ["typed"]}).status_code == 200
    assert _events("tag") == []
    post({"take": ["river"]})
    post({"discard": ["spring"]})
    assert _events("tag") == ["accept", "dismiss"]
    post({"restore": ["spring"]})  # the Undo of the discard takes its event back
    assert _events("tag") == ["accept"]


def test_a_private_note_teaches_nothing_about_tags(client, session):
    entry = _note(client, "Kept to myself")
    _offer(session, entry, "secret")
    session.get(Entry, entry).is_private = True
    session.commit()
    client.post(f"/entries/{entry}/suggested-tags", json={"discard": ["secret"]})
    assert _events("tag") == []


def test_fewer_suggested_tags_after_less(client, session):
    entry = _note(client, "A walk by the river")
    _offer(session, entry, "river", "spring", "walks")
    assert len(client.get(f"/entries/{entry}").json()["suggested_tags"]) == 3
    for _ in range(3):
        adapt_feeds.pace("tag", "less")
    assert client.get(f"/entries/{entry}").json()["suggested_tags"] == ["river"]


def test_fewer_resurfaced_notes_after_less(client):
    for i in range(14):
        _note(client, f"Old thought number {i} about gardens")
    assert len(client.get("/resurface?limit=3").json()["items"]) == 3
    for _ in range(3):
        adapt_feeds.pace("resurface", "less")
    assert len(client.get("/resurface?limit=3").json()["items"]) == 1


def _tensions(client, session, pairs=3):
    ids = [_note(client, f"Claim {i} about the garden wall") for i in range(pairs * 2)]
    for a, b in zip(ids[::2], ids[1::2], strict=True):
        tensions.record_event(session, tensions.FOUND, a, b, reason="They disagree.", model="local")
    session.commit()


def test_tensions_are_paced_like_the_rest(client, session):
    _tensions(client, session)
    assert len(client.get("/entries/tensions/known?limit=3").json()["tensions"]) == 3
    for _ in range(3):
        adapt_feeds.pace("tension", "less")
    assert len(client.get("/entries/tensions/known?limit=3").json()["tensions"]) == 1
    everything = client.get("/entries/tensions/known?status=all&limit=3").json()["tensions"]
    assert len(everything) == 3  # history asked for by name, not a suggestion


def test_link_suggestions_and_patterns_are_paced(client, monkeypatch):
    monkeypatch.setattr(routes_entries_relations, "_link_suggestions", lambda _s: [{"n": i} for i in range(12)])
    routes_entries_relations._link_cache["key"] = None
    monkeypatch.setattr(insights, "from_session", lambda *a, **k: list(range(4)))
    monkeypatch.setattr(insights, "as_row", lambda i, _known: {"short": str(i)})
    assert len(client.get("/entries/link-suggestions").json()) == 12
    assert len(client.get("/insights/patterns").json()["patterns"]) == 4
    for _ in range(3):
        adapt_feeds.pace("link", "less")
        adapt_feeds.pace("insight", "less")
    assert len(client.get("/entries/link-suggestions").json()) == 3
    assert len(client.get("/insights/patterns").json()["patterns"]) == 1
    routes_entries_relations._link_cache["key"] = None


def test_more_of_this_shows_more(client, clock):
    for _ in range(2):
        adapt_feeds.pace("merge", "more")
    assert adapt_feeds.limit("merge", 20) == 30


def test_a_quiet_hour_offers_nothing_unprompted(client, session, clock, monkeypatch):
    for i in range(14):
        _note(client, f"Old thought number {i} about gardens")
    _tensions(client, session, pairs=1)
    monkeypatch.setattr(insights, "from_session", lambda *a, **k: [1])
    monkeypatch.setattr(insights, "as_row", lambda i, _known: {"short": str(i)})
    assert client.get("/adapt/quiet").json() == {"quiet": False}
    assert client.get("/resurface?limit=3&unprompted=1").json()["items"]
    assert "quiet" not in client.get("/tidy").json()

    _quiet_now()

    assert client.get("/adapt/quiet").json() == {"quiet": True}
    assert client.get("/resurface?limit=3&unprompted=1").json() == {"items": [], "quiet": True}
    assert client.get("/resurface/connection?unprompted=1").json() == {"pair": None}
    assert client.get("/insights/patterns?unprompted=1").json() == {"patterns": []}
    assert client.get("/entries/tensions/known?limit=3&unprompted=1").json()["tensions"] == []
    assert client.get("/tidy").json()["quiet"] is True
    got = client.post("/usage/offer", json={"known": ["tab:graph"]})
    assert got.json() == {"name": ""}
    got = client.get("/usage/offer")
    assert got.json() == {"due": False}
    # Asked for on purpose: still there.
    assert client.get("/resurface?limit=3").json()["items"]
    assert client.get("/insights/patterns").json()["patterns"]
    assert client.get("/entries/tensions/known?limit=3").json()["tensions"]


def test_a_quiet_hour_keeps_only_the_reminders_the_companion_says(client, clock, monkeypatch):
    found = [{"text": "Due", "key": "1", "kind": "due", "sources": [], "fact": "f", "ttl_days": 1},
             {"text": "A year ago", "key": "2", "kind": "on_this_day", "sources": [], "fact": "g", "ttl_days": 1}]
    monkeypatch.setattr(routes_insights, "_personal", lambda _c: True)
    monkeypatch.setattr(remarks_warm, "found_for", lambda *a: found)
    _quiet_now()

    def said(query):
        return [r["key"] for r in client.get(f"/insights/remarks{query}").json()["remarks"]]

    assert said("") == ["1", "2"]
    assert said("?unprompted=1") == ["1"]


# --- quiet hours on Settings, Adapt to me --------------------------------------------


def _quiet_row(session):
    return next((i for i in _source(session, "pacing")["items"] if i["id"] == "quiet-hours"), None)


def test_quiet_hours_are_edited_as_hours_and_undone(client, session, clock):
    _quiet_now()
    assert _quiet_row(session)["text"] == "Quiet hours: 14:00"
    before = _events("quiet-hours")
    token = adapt.edit(session, "pacing", "quiet-hours", "Quiet hours: 22:00, 23")
    assert adapt_pacing.quiet_hours(adapt_feeds._dir(), NOW) == [22, 23]
    assert _events("quiet-hours") == before == []
    assert _quiet_row(session)["text"] == "Quiet hours: 22:00, 23:00"
    adapt.undo(session, token)
    assert adapt_pacing.quiet_hours(adapt_feeds._dir(), NOW) == [14]
    adapt.edit(session, "pacing", "quiet-hours", "none")
    assert adapt_pacing.quiet_hours(adapt_feeds._dir(), NOW) == []
    assert _quiet_row(session)["text"] == "Quiet hours: none"


def test_quiet_hours_refuse_what_is_not_an_hour(client, clock):
    _quiet_now()
    for text in ("25", "tonight"):
        answer = client.patch("/adapt/pacing/quiet-hours", json={"text": text})
        assert answer.status_code == 422


def test_removing_quiet_hours_keeps_the_pace(client, session, clock):
    _quiet_now()
    adapt.remove(session, "pacing", "quiet-hours")
    assert _quiet_row(session) is None
    assert adapt_feeds.limit("other", 20) < 20


def test_a_pinned_pace_is_not_a_quiet_hour(client, session, clock):
    adapt_feeds.pace("merge", "less")
    adapt.edit(session, "pacing", "merge", "0.2")
    assert adapt_pacing.quiet_hours(adapt_feeds._dir(), NOW) == []


# --- the page --------------------------------------------------------------------------


def test_undoing_a_dismissal_takes_its_pacing_back(client):
    said = {"kind": "dismiss_resurface", "subject": {"entry_id": 1}}
    made = client.post("/learned/corrections", json=said).json()
    assert _events("resurface") == ["dismiss"]
    client.delete(f"/learned/corrections/{made['id']}")
    assert _events("resurface") == []


def test_undoing_a_private_dismissal_takes_no_other_event_back(client, session):
    """A private note's dismissal taught nothing, so its Undo must leave the public one's event."""
    public, private = _note(client, "Open thought about the garden"), _note(client, "Sealed thought about the garden")
    session.get(Entry, private).is_private = True
    session.commit()

    def dismiss(entry_id):
        said = {"kind": "dismiss_resurface", "subject": {"entry_id": entry_id}}
        return client.post("/learned/corrections", json=said).json()["id"]

    dismiss(public)
    made = dismiss(private)
    assert _events("resurface") == ["dismiss"]
    client.delete(f"/learned/corrections/{made}")
    assert _events("resurface") == ["dismiss"]
