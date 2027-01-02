"""Source text: the fade, lift, fold and column checks are a browser's layout, which these tests have none of.

The blind test of the rooms and of Ask's sources (2026-12-26): the rest is asked of the running server."""

from __future__ import annotations

from tests._app_js import frontend_text
from tests.test_rooms_1226 import DAY, _note


def _priya(client, session, *texts):
    for text in texts:
        _note(session, text, DAY)
    session.commit()
    return client.post("/entities", json={"name": "Priya", "kind": "person"}).json()


def _listed(client, entity_id):
    return next(e["notes"] for e in client.get("/entities").json() if e["id"] == entity_id)


def test_a_one_word_person_counts_wherever_it_is_written_as_a_name(client, session):
    made = _priya(client, session, "Priya will lend the cabinet.", "Seed swap with Priya and Tom.", "priya is not written as a name here.")
    later = _note(session, "Priya prefers the hall.", DAY)
    session.commit()
    page = client.get(f"/entities/{made['id']}").json()
    assert page["notes"] == 3 and later.id in {m["id"] for m in page["mentions"]}
    assert _listed(client, made["id"]) == 3 and page["shared"] is False
    chips = client.get(f"/entries/{later.id}/connections").json()["names"]
    assert [c["name"] for c in chips] == ["Priya"]


def test_two_people_with_the_word_leave_only_marked_and_full_names(client, session):
    made = _priya(client, session, "Priya will lend the cabinet.")
    client.post("/contacts", json={"name": "Priya Shah"})
    plain = _note(session, "Priya came over.", DAY)
    marked = _note(session, "[[@Priya]] brought the jam.", DAY)
    session.commit()
    page = client.get(f"/entities/{made['id']}").json()
    ids = {m["id"] for m in page["mentions"]}
    assert page["shared"] is True and page["mark"] == "[[@Priya]]"
    assert plain.id not in ids and marked.id in ids
    assert _listed(client, made["id"]) == page["notes"]


def test_a_private_note_and_a_private_contact_lend_no_word(client, session):
    made = _priya(client, session, "Priya will lend the cabinet.")
    hidden = _note(session, "Priya again.", DAY, private=True)
    session.commit()
    page = client.get(f"/entities/{made['id']}").json()
    assert hidden.id not in {m["id"] for m in page["mentions"]} and page["notes"] == _listed(client, made["id"]) == 1


def test_a_date_or_what_somebody_prefers_is_no_other_name(client, session):
    made = _priya(client, session, "Priya prefers Tuesdays.", "Priya goes by June.", "Everyone calls her Monday. Priya.", "Priya prefers Mornings.")
    assert client.get(f"/entities/{made['id']}").json()["offered_names"] == []


def test_an_undo_in_a_touch_sheet_is_never_faded_out():
    """Source text: the fade is a class a browser measures; on a phone the Undo after a tick was at opacity 0 and still took the tap."""
    body = frontend_text("status.js")
    body = body[body.index("function toastYield"):body.index('document.addEventListener("focusin", (e) => toastYield')]
    lifts = frontend_text("status-late.js").split("function toastLifts")[1]
    assert 'matchMedia("(hover: none)")' in lifts and 'if (lift) box.classList.add("is-above")' in lifts
    assert '}) && !globalThis.toastLifts?.(box, area));' in body


def test_a_dialog_opened_from_a_note_page_is_drawn_over_it():
    """A phone's Connections and History opened under the note's page: nothing seemed to happen."""
    assert "window.liftOpenedDialogs?.();" in frontend_text("navigation-scroll.js")
    assert "document.body.append(overlay)" in frontend_text("status-late.js").split("function liftOpenedDialogs")[1]
    #: A shut dialog keeps the sheet class, so "the top sheet" must skip it or Escape is swallowed.
    assert ".sheet-overlay:not(.sheet-leaving, .hidden, [data-panel-min])" in frontend_text("phone-shell.js")


def test_what_the_note_page_menu_shows_elsewhere_closes_the_page_first():
    #: A change of tab: test_rooms_blind2_1226.py, `test_a_phones_note_page_goes_with_the_tab_it_stands_over`.
    assert "notePageClose?.();" in frontend_text("note-panels.js")
    assert "function toggleInline" in frontend_text("entry-menu.js")


def test_a_reopened_answer_made_with_no_model_never_blames_a_model(client, session):
    """Ask keeps each turn; one with no grounding was recounted as a model's and said "the model's own writing"."""
    _note(session, "Priya will lend the cabinet.", DAY)
    session.commit()
    for question in ("Who lends the cabinet?", "What is the capital of France?"):
        client.post("/chat/stream", json={"question": question, "notes_only": True}).read()
    turns = client.get("/ask-history").json()
    turns = turns["turns"]
    assert turns
    for turn in turns:
        support = client.get(f"/ask-history/{turn['id']}").json()["support"]
        assert support.get("by_model") is False and not support["low"], (turn["question"], support)


def test_a_sentence_in_a_row_is_one_box_so_its_mark_keeps_its_colon():
    page = frontend_text("entity-page.js")
    assert "words.append(...context.childNodes);" in page and "open.append(words);" in page


def test_what_was_done_lately_stays_on_the_page(client, session):
    """A ticked item vanished, with no way back once the toast had gone."""
    from datetime import timedelta

    from tessellate.core import clock
    from tessellate.core.database import Reminder

    note = _note(session, "Priya day\n\n- [x] Ask Priya about the shelf\n- [ ] Order Priya's envelopes\n- [x] Sweep the hall", DAY)
    note.updated_at = clock.utc()
    old = _note(session, "Priya before\n\n- [x] Thank Priya", DAY)
    old.updated_at = clock.utc() - timedelta(days=40)
    session.add(Reminder(text="Ring Priya", due_at=clock.utc(), done=True, entry_id=note.id))
    session.add(Reminder(text="Call Priya back", due_at=clock.utc(), done=True))
    session.commit()
    made = client.post("/entities", json={"name": "Priya", "kind": "person"}).json()
    page = client.get(f"/entities/{made['id']}").json()
    assert {(row["kind"], row["text"]) for row in page["done_lately"]} == {
        ("task", "Ask Priya about the shelf"), ("reminder", "Ring Priya"), ("reminder", "Call Priya back")
    }
    assert [row["text"] for row in page["open_items"] if row["kind"] == "task"] == ["Order Priya's envelopes"]


def test_the_page_says_today_folds_what_was_done_and_never_repeats_no_model():
    page = frontend_text("entity-page.js")
    assert '"New today"' in page and "Done lately ${" in page and "entityDoneRow" in page
    assert 'claim.model && claim.model !== "local"' in page


def test_a_promise_the_person_ticked_is_done_lately_and_can_be_opened_again(client, session):
    made = _priya(client, session, "I told Priya I'd send her the seed labels.")
    promise = client.get(f"/entities/{made['id']}").json()["parts"]["promises"]["items"][0]
    client.post(f"/promises/{promise['id']}", json={"state": "done"})
    rows = client.get(f"/entities/{made['id']}").json()["done_lately"]
    assert [(row["kind"], row["id"]) for row in rows] == [("promise", promise["id"])]


def test_ask_is_two_columns_only_where_its_own_pane_holds_them():
    """A note open beside left 251px a half, and the answer's buttons lay over the first source."""
    from tests._css_paths import CSS_DIR

    assert "repeat(auto-fit, minmax(min(100%, 20.5rem), 1fr))" in (CSS_DIR / "01-forms-settings.css").read_text()
    assert '(scope.matches(".msg") ? scope.parentElement : $("chat-results"))?.clientWidth >= SOURCES_ROOM' in frontend_text("answer-sources.js")
