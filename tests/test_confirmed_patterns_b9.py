"""Confirmed patterns are managed (CHAT_PLAN B9, the owner 2026-11-05: "also
is there a way to edit or managed confirmed patterns??").

A Confirm writes a `derived_facts` row of kind "confirmed". Settings, What
it remembers lists them as their own group (the sentence, the day it was
confirmed, the notes behind it) with Edit (the wording or the subject, kept
as the person's own word and said by the composer), Remove (a soft delete
with Undo) and Not right (the dismiss path); the Patterns line's confirmed
rows carry the same three in their menu. Private notes and other spaces are
never listed or reached."""

from __future__ import annotations

from pathlib import Path

from sqlalchemy import select

from tessellate.ai import insights
from tessellate.core.database import DerivedFact, Entry
from tests._app_js import MOVED_OUT, frontend_text, with_pieces
from tests.test_composer_route_688 import _ask
from tests.test_insight_verdicts import _golf, _golf_notebook
from tests._guide import guide

ROOT = Path(__file__).resolve().parents[1]


def _confirmed(client, session) -> dict:
    _golf_notebook(session)
    done = client.post("/insights/confirm", json=_golf(client))
    assert done.status_code == 201
    items = client.get("/insights/confirmed").json()["items"]
    assert len(items) == 1
    return items[0]


def test_the_list_says_the_sentence_the_day_and_the_notes(client, session):
    item = _confirmed(client, session)
    assert item["sentence"] == "Golf is a hobby of yours"
    assert item["line"].startswith("Golf is a hobby of yours, as you told me on ")
    assert item["confirmed_on"] and item["subject"] == "golf" and item["rule"] == "recurrence"
    assert len(item["notes"]) == 4 and all(n["title"] for n in item["notes"])
    #: The Patterns line's confirmed row carries the id its menu acts on.
    assert _golf(client)["confirmed_id"] == item["id"]


def test_edit_the_wording_is_said_as_the_persons_word_from_the_next_turn(client, session):
    item = _confirmed(client, session)
    fid = item["id"]
    edited = client.patch(f"/insights/confirmed/{fid}", json={"sentence": "Golf is how I unwind after work."})
    assert edited.status_code == 200
    line = edited.json()["line"]
    #: Their words, the day it was first confirmed kept, one end mark.
    assert line.startswith("Golf is how I unwind after work, as you told me on ") and line.endswith(".")
    assert line.split(" on ")[-1] == item["line"].split(" on ")[-1]
    assert _golf(client)["text"] == line
    out = _ask(client, "tell me about golf", use_tools=False)
    assert out["text"].startswith(line), out["text"][:200]


def test_edit_the_subject_keeps_the_pattern_and_answers_the_new_word(client, session):
    item = _confirmed(client, session)
    fid = item["id"]
    edited = client.patch(f"/insights/confirmed/{fid}", json={"subject": "disc golf"})
    assert edited.status_code == 200 and edited.json()["subject"] == "disc golf"
    known = insights.memory(session)
    assert "disc golf" in known.subjects() and "golf" in known.subjects()
    #: The measured pattern is still the confirmed one, not shown again to confirm.
    assert _golf(client)["confirmed"]


def test_an_empty_or_subjectless_edit_is_refused(client, session):
    item = _confirmed(client, session)
    fid = item["id"]
    blank = client.patch(f"/insights/confirmed/{fid}", json={"sentence": "   "})
    nothing = client.patch(f"/insights/confirmed/{fid}", json={})
    assert blank.status_code == nothing.status_code == 422


def test_remove_is_a_soft_delete_and_undo_brings_it_back(client, session):
    item = _confirmed(client, session)
    fid = item["id"]
    removed = client.delete(f"/insights/confirmed/{fid}")
    assert removed.status_code == 200
    assert client.get("/insights/confirmed").json()["items"] == []
    row = session.get(DerivedFact, item["id"])
    session.refresh(row)
    assert row.deleted_at is not None
    #: Removed is not Not right: the pattern may be confirmed again.
    again = _golf(client)
    assert again and not again["confirmed"]
    back = client.post(f"/insights/confirmed/{fid}/restore")
    assert back.status_code == 200
    assert [i["id"] for i in client.get("/insights/confirmed").json()["items"]] == [item["id"]]
    assert _golf(client)["confirmed"]


def test_not_right_retires_it_and_keeps_the_pattern_away_with_undo(client, session):
    item = _confirmed(client, session)
    fid = item["id"]
    said = client.post(f"/insights/confirmed/{fid}/dismiss")
    assert said.status_code == 201
    assert client.get("/insights/confirmed").json()["items"] == []
    assert _golf(client) is None
    out = _ask(client, "tell me about golf", use_tools=False)
    assert not out["text"].startswith(item["line"])
    #: Undo: the fact is back and the dismissal taken out.
    back = client.post(f"/insights/confirmed/{fid}/restore")
    assert back.status_code == 200
    taken = [client.delete(f"/learned/corrections/{cid}").status_code for cid in said.json()["correction_ids"]]
    assert taken == [200]
    assert _golf(client)["confirmed"]


def test_a_private_note_hides_its_confirmed_pattern(client, session):
    item = _confirmed(client, session)
    fid = item["id"]
    for note in item["notes"]:
        session.get(Entry, note["id"]).is_private = True
    session.commit()
    assert client.get("/insights/confirmed").json()["items"] == []
    edited = client.patch(f"/insights/confirmed/{fid}", json={"sentence": "x y z"})
    removed = client.delete(f"/insights/confirmed/{fid}")
    assert edited.status_code == removed.status_code == 404
    assert not insights.memory(session).confirmed


def test_binning_or_hiding_one_note_keeps_the_confirmation(client, session):
    """Review of B9: a confirmation rests on all its notes, not the newest
    one, so binning (or making private) one of four keeps it and offers no
    second Confirm. Only when none of them can be opened is it hidden."""
    item = _confirmed(client, session)
    fid = item["id"]
    newest = max(note["id"] for note in item["notes"])
    session.get(Entry, newest).is_deleted = True
    session.commit()
    items = client.get("/insights/confirmed").json()["items"]
    assert [i["id"] for i in items] == [item["id"]] and len(items[0]["notes"]) == 3
    assert _golf(client)["confirmed"] and _golf(client)["confirmed_id"] == item["id"]
    session.get(Entry, newest).is_deleted = False
    session.get(Entry, newest).is_private = True
    session.commit()
    listed = client.get("/insights/confirmed").json()["items"]
    edited = client.patch(f"/insights/confirmed/{fid}", json={"sentence": "Golf is mine"})
    assert [i["id"] for i in listed] == [item["id"]] and edited.status_code == 200


def test_confirm_again_writes_no_second_row(client, session):
    item = _confirmed(client, session)
    again = client.post("/insights/confirm", json={**_golf(client), "confirmed": False})
    assert again.status_code == 201 and again.json()["id"] == item["id"]
    assert len(session.scalars(select(DerivedFact).where(DerivedFact.kind == "confirmed")).all()) == 1


def test_undo_of_remove_after_a_new_confirm_leaves_one_row(client, session):
    """Remove, Confirm again from Tidy, then Ctrl+Z on the Remove: the old
    row (with its own wording) is back and the newer one goes, so one row."""
    item = _confirmed(client, session)
    fid = item["id"]
    client.patch(f"/insights/confirmed/{fid}", json={"sentence": "Golf is how I unwind"})
    removed = client.delete(f"/insights/confirmed/{fid}")
    assert removed.status_code == 200
    newer = client.post("/insights/confirm", json=_golf(client)).json()["id"]
    assert newer != item["id"]
    back = client.post(f"/insights/confirmed/{fid}/restore")
    listed = client.get("/insights/confirmed").json()["items"]
    assert back.status_code == 200 and back.json()["sentence"] == "Golf is how I unwind"
    assert [i["id"] for i in listed] == [item["id"]]
    assert _golf(client)["confirmed_id"] == item["id"]


def test_a_new_subject_replaces_the_one_before(client, session):
    """Change what it is about names it anew: the word before stops
    answering; the tag it was found under still does (its Patterns line)."""
    item = _confirmed(client, session)
    fid = item["id"]
    for word in ("disc golf", "frisbee"):
        renamed = client.patch(f"/insights/confirmed/{fid}", json={"subject": word})
        assert renamed.status_code == 200
    subjects = insights.memory(session).subjects()
    assert "frisbee" in subjects and "golf" in subjects and "disc golf" not in subjects
    #: Back to the tag's own word: nothing extra answers.
    client.patch(f"/insights/confirmed/{fid}", json={"subject": "golf"})
    assert set(insights.memory(session).subjects()) == {"golf"}


def test_another_space_neither_lists_nor_reaches_it(client, session):
    item = _confirmed(client, session)
    fid = item["id"]
    space = client.post("/spaces", json={"name": "Uni"})
    assert space.json()["id"] == "uni"
    other = {"X-Workspace-ID": "uni"}
    assert client.get("/insights/confirmed", headers=other).json()["items"] == []
    edited = client.patch(f"/insights/confirmed/{fid}", json={"sentence": "x y z"}, headers=other)
    dismissed = client.post(f"/insights/confirmed/{fid}/dismiss", headers=other)
    assert edited.status_code == dismissed.status_code == 404
    assert session.scalars(select(DerivedFact).where(DerivedFact.deleted_at.is_(None))).one()


# --- the page ------------------------------------------------------------------------------


def test_settings_lists_them_as_their_own_group_with_the_three_actions():
    # Intent moved (2026-11-07, the boot element cap in tests/test_boot_diet3.py): the group is
    # built on first draw in What it remembers, not shipped in index.html; its help stays there.
    html = (ROOT / "frontend" / "index.html").read_text(encoding="utf-8")
    section = html[html.index('id="settings-memory"') :][:6000]
    assert "lists every confirmed pattern" in guide("patterns") and 'data-help-for="memory-help"' in section
    js = with_pieces("settings-controls.js")
    built = js[js.index("function confirmedHost() {") :][:1200]
    # Intent moved (L-ui-modernisation-2868): a subhead inside What it remembers, on the page that also holds what it learned.
    assert '$("memory-list")?.closest(".settings-group")' in built and '"Confirmed patterns"' in built
    assert 'host.id = "memory-confirmed-list"' in built and "const host = confirmedHost();" in js
    body = js[js.index("async function drawConfirmed() {") :][:2600]
    # Intent moved (PR 216 review): the list is read page by page to its end (`confirmedPages`), not
    # as the first 200 rows; the route and the draw are the same.
    assert "confirmedPages()" in body and "/insights/confirmed?limit=200&offset=" in js
    assert "rowActions(confirmedPatternItems(" in body


def test_one_set_of_actions_for_settings_tidy_and_the_dashboard():
    #: Its own lazy file, not a piece moved out of status.js.
    assert "confirmed-patterns.js" not in MOVED_OUT["status.js"]
    status = frontend_text("confirmed-patterns.js")
    items = status[status.index("function confirmedPatternItems(") :][:3600]
    #: Not right is the pair's own item (one wording, `insightVerdictItems`).
    for label in ("ph:pencil-simple Edit", 'item.verdict === "dismiss").label', "ph:trash Remove"):
        assert label in items, label
    #: Remove and Not right each go on the undo stack (the history menu).
    assert items.count("offerUndo(") >= 2
    #: A subject change goes on the undo stack too, and every change redraws
    #: the dashboard's Patterns line wherever it was made.
    assert 'field === "sentence" &&' not in items and "pushRequestUndo(" in items
    assert "renderDashSubmessage()" in items
    tidy = with_pieces("tidy.js")
    #: A confirmed plan's Done is in the same menu, not a button beside it.
    patterns = tidy[tidy.index("async function tidyPatterns(") :][:2400]
    assert "kebabMenu([...done, ...confirmedPatternItems(" in patterns
    assert 'pattern.rule !== "drift"' not in patterns
    day = with_pieces("dash-day.js")
    assert "confirmedPatternItems(" in day[day.index("function dashPatternBit(") : day.index("function dashPatternSettled(")]
    #: Lazy (the boot gzip budget): each caller loads it before drawing one.
    for caller in ("settings-controls.js", "tidy.js", "dash-day.js"):
        text = with_pieces(caller)
        assert 'lazyScript("/js/confirmed-patterns.js")' in text, caller


# --- review fixes ------------------------------------------------------------------------------


def test_a_new_subject_replaces_the_last_one_and_not_right_names_only_the_live_ones(client, session):
    """Measured on the review: disc golf, frisbee, then golf left both old
    words answering with the golf line, and Not right hid them for good."""
    item = _confirmed(client, session)
    fid = item["id"]
    for word in ("disc golf", "frisbee"):
        renamed = client.patch(f"/insights/confirmed/{fid}", json={"subject": word})
        assert renamed.status_code == 200
    subjects = insights.memory(session).subjects()
    assert "frisbee" in subjects and "golf" in subjects and "disc golf" not in subjects
    back = client.patch(f"/insights/confirmed/{fid}", json={"subject": "golf"})
    assert back.json()["subject"] == "golf"
    assert set(insights.memory(session).subjects()) == {"golf"}
    said = client.post(f"/insights/confirmed/{fid}/dismiss")
    assert len(said.json()["correction_ids"]) == 1
    assert insights.memory(session).dismissed == {"recurrence:golf"}


def test_typing_the_date_tail_into_edit_says_it_once(client, session):
    item = _confirmed(client, session)
    fid = item["id"]
    on = item["line"].rsplit(" on ", 1)[-1]
    edited = client.patch(f"/insights/confirmed/{fid}", json={"sentence": "Golf, as you told me on 1 May"})
    assert edited.json()["line"] == f"Golf, as you told me on {on}"
    again = client.patch(f"/insights/confirmed/{fid}", json={"sentence": "Golf. As you told me on 1 May."})
    assert again.json()["line"].count("as you told me") == 1
    #: Only the tail: nothing else left to say is refused, not saved blank.
    tail_only = client.patch(f"/insights/confirmed/{fid}", json={"sentence": ", as you told me on 1 May"})
    assert tail_only.status_code == 422


def test_it_stays_while_any_of_its_notes_can_be_opened(client, session):
    item = _confirmed(client, session)
    fid = item["id"]
    newest = max(n["id"] for n in item["notes"])
    session.get(Entry, newest).is_deleted = True
    session.commit()
    listed = client.get("/insights/confirmed").json()["items"]
    assert [i["id"] for i in listed] == [item["id"]] and len(listed[0]["notes"]) == 3
    assert "golf" in insights.memory(session).subjects()
    edited = client.patch(f"/insights/confirmed/{fid}", json={"sentence": "Golf, still"})
    assert edited.status_code == 200


def test_the_page_says_a_failed_load_and_every_change_can_be_undone():
    js = with_pieces("settings-controls.js")
    body = js[js.index("async function drawConfirmed() {") :][:2600]
    #: A failed list or menu says so; it is never "None yet".
    #: Now the shared "Couldn't load ..." state, which has a Try again.
    assert 'listFailed(host, "your confirmed patterns", drawConfirmed);' in body
    items = frontend_text("confirmed-patterns.js")
    items = items[items.index("function confirmedPatternItems(") :][:3200]
    #: The wording and the subject both go on the undo stack.
    assert 'field === "sentence" &&' not in items and "pushRequestUndo(" in items
    #: `lazyScript` answers false on a failed load: each caller checks it
    #: before naming `confirmedPatternItems`.
    tidy = with_pieces("tidy.js")
    assert 'const managed = body?.patterns.some((p) => p.confirmed_id) && (await lazyScript("/js/confirmed-patterns.js"));' in tidy
    assert "if (pattern.confirmed_id && managed)" in tidy
    day = with_pieces("dash-day.js")
    assert ".then((ready) =>" in day[day.index("function dashPatternBit(") : day.index("function dashPatternSettled(")]


def test_confirming_the_same_habit_under_a_second_tag_is_the_first_confirmation(client, session):
    """L-ui-modernisation-306: Gym on the notes Exercise already rests on made a second card.
    It now answers under the first card's row, and the second tag is its alias."""
    _golf_notebook(session)
    first = client.post("/insights/confirm", json=_golf(client)).json()
    body = dict(_golf(client))
    body.update(key="recurrence:disc golf", slots={**body["slots"], "subject": "disc golf"})
    again = client.post("/insights/confirm", json=body)
    assert again.status_code == 201 and again.json()["id"] == first["id"]
    assert len(client.get("/insights/confirmed").json()["items"]) == 1


def test_a_confirmed_card_has_no_empty_head_column():
    """L-ui-modernisation-306: `.learned-row` reserves 10rem for a kind chip the confirmed rows do not
    have, so their text started ~160px in and Edit sat at the card's top left (1280x752: text at 421 of a
    card from 407, actions at the right edge after the fix)."""
    js = frontend_text("settings-controls-lan.js")
    assert 'li.className = "entry-item learned-row learned-row-solo"' in js
    assert 'acts.classList.add("learned-acts")' in js
    css = (ROOT / "frontend" / "css" / "settings-controls-lazy.css").read_text(encoding="utf-8")
    solo = css[css.index(".learned-row-solo {") :][:200]
    assert "grid-template-columns: minmax(0, 1fr) auto" in solo and "head" not in solo


def _doubled(client, session) -> tuple[dict, dict]:
    """Exercise and Gym on the same four notes, as confirmed before the same-habit fix: two rows."""
    import json

    first = _confirmed(client, session)
    keep = session.get(DerivedFact, first["id"])
    payload = json.loads(keep.payload)
    twin = DerivedFact(
        entry_id=keep.entry_id, kind="confirmed", text="Gym is a hobby of yours, as you told me on 1 November.", model="you",
        confidence=1.0, payload=json.dumps({**payload, "key": "recurrence:gym", "subject": "gym", "aliases": []}),
    )
    session.add(twin)
    session.commit()
    items = {i["id"]: i for i in client.get("/insights/confirmed").json()["items"]}
    return items[keep.id], items[twin.id]


def test_a_card_names_the_cards_that_rest_on_the_same_notes(client, session):
    """L-ui-modernisation-311: the list says which other cards share three quarters of its notes."""
    one, two = _doubled(client, session)
    assert [t["id"] for t in one["twins"]] == [two["id"]] and one["twins"][0]["sentence"] == "Gym is a hobby of yours"
    assert [t["id"] for t in two["twins"]] == [one["id"]]


def test_a_card_on_other_notes_has_no_twins(client, session):
    item = _confirmed(client, session)
    assert item["twins"] == []


def test_merge_folds_the_twin_into_the_card_and_unmerge_gives_it_back(client, session):
    one, two = _doubled(client, session)
    fid = one["id"]
    done = client.post(f"/insights/confirmed/{fid}/merge", json={"from_id": two["id"]})
    assert done.status_code == 200
    items = client.get("/insights/confirmed").json()["items"]
    assert [i["id"] for i in items] == [one["id"]] and items[0]["twins"] == []
    #: The twin's tag still reaches the card that took it.
    assert "gym" in insights.memory(session).subjects()
    back = client.post(f"/insights/confirmed/{fid}/unmerge", json={"from_id": two["id"]})
    assert back.status_code == 200
    assert {i["id"] for i in client.get("/insights/confirmed").json()["items"]} == {one["id"], two["id"]}
    assert insights.memory(session).confirmed["recurrence:gym"]["id"] == two["id"]


def test_merge_refuses_a_card_that_is_not_a_twin(client, session):
    item = _confirmed(client, session)
    said = client.post(f"/insights/confirmed/{item['id']}/merge", json={"from_id": item["id"]})
    assert said.status_code == 422
    said = client.post(f"/insights/confirmed/{item['id']}/merge", json={"from_id": 99999})
    assert said.status_code == 404


def test_the_merge_item_is_in_the_menu_and_the_guide_says_it():
    from tessellate.ai import help_chat

    menu = (ROOT / "frontend" / "js" / "confirmed-patterns.js").read_text(encoding="utf-8")
    assert "about.twins" in menu and "/merge" in menu and "/unmerge" in menu
    patterns = next(t["body"] for t in help_chat.HELP_TOPICS if t["id"] == "patterns")
    assert "Merge" in patterns and "same notes" in patterns
