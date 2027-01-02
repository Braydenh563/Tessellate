"""Promises followed across notes: raised again, settled by a later note, gone quiet, and marked by hand."""

from __future__ import annotations

from datetime import datetime, timedelta, timezone

import pytest

from tessellate.ai import promises
from tessellate.ai import recognise as recognise_module
from tessellate.core.database import Entity, Entry, PromiseMark
from tests._clock import SUITE_NOW, pin_clock


@pytest.fixture(autouse=True)
def _clock(monkeypatch):
    pin_clock(monkeypatch, SUITE_NOW)


@pytest.fixture()
def write(session):
    def add(days_ago: float, content: str, **fields) -> int:
        entry = Entry(content=content, created_at=SUITE_NOW - timedelta(days=days_ago), **fields)
        session.add(entry)
        session.commit()
        return entry.id

    return add


def _read(session, state: str = "open") -> list[tuple[str, str, str, int]]:
    ledger = promises.Ledger(session)
    return [(p.side, ledger.people.name(p.person), p.what, p.notes) for p in ledger.of(state)]


def test_the_same_promise_in_a_later_note_is_one_promise_raised_again(session, write):
    write(31, "I told Lena I'd send her two case studies.")
    write(1, "Lena suggested the audit starts on 19 January. Asked for the case studies again.")
    assert _read(session) == [("mine", "Lena", "Send two case studies", 2)]


@pytest.mark.parametrize(
    ("first", "later", "open_now"),
    [
        #: Two amounts are two debts, and a deed of its own is not a word about a debt.
        ("I owe Sam 20 for the concert tickets.", "I owe Sam 45 for the concert tickets.", 2),
        ("I owe Jordan 55 for the train.", "I told Jordan I will call him back tomorrow.", 2),
        #: Still one: the same amount, no amount the second time, paying what is owed, a call and a call.
        ("I owe Sam 20 for the concert tickets.", "I still owe Sam 20 for the concert tickets.", 1),
        ("I owe Sam 20 for the concert tickets.", "I owe Sam for the concert tickets.", 1),
        ("I owe Sam 20 for the concert tickets.", "I told Sam I will pay him back tomorrow.", 1),
        ("I owe Mum a call.", "I told Mum I will call her tomorrow.", 1),
    ],
)
def test_what_a_second_sentence_to_one_person_is_about(session, write, first, later, open_now):
    write(5, first)
    write(1, later)
    assert len(_read(session)) == open_now


def test_two_things_promised_by_a_day_in_figures_are_two_promises_l10761(session, write):
    """The figures of "18/08/2026" were read as what was promised, so everything due that month was one promise."""
    write(3, "I'll send Lena the deck by 18/12/2026.")
    write(2, "I'll send Lena the invoice by 21/12/2026.")
    assert sorted(what for _side, _who, what, *_ in _read(session)) == ["Send the deck", "Send the invoice"]


def test_a_day_in_figures_is_read_again_when_the_order_of_dates_is_changed_l10761(session, write, monkeypatch):
    write(3, "I'll send Lena the deck by 1/2/2027.")
    due = lambda: [p.due.isoformat() for p in promises.ledger(session).promises]  # noqa: E731
    assert due() == ["2027-02-01"]
    monkeypatch.setitem(recognise_module._DATE_ORDER, "setting", "month")
    assert due() == ["2027-01-02"]


def test_a_later_sentence_settles_it_and_is_kept_as_the_evidence(session, write):
    write(20, "I promised Priya a written scope by the end of the week.")
    sent = write(17, "Sent Priya the scope. She liked the phased plan.")
    assert _read(session) == []
    (row,) = promises.listing(session, "settled")["mine"]
    assert row["settled"]["by"] == "note"
    assert row["settled"]["entry_id"] == sent
    assert row["settled"]["quote"] == "Sent Priya the scope."
    assert row["overdue"] is False


@pytest.mark.parametrize(
    ("promise", "later"),
    [
        ("I'll write the launch email for Priya.", "Sent Priya the launch dates."),  # one word in common, not the thing
        ("I promised Priya a written scope.", "Sent Tom the scope."),  # somebody else
        ("I promised Priya a written scope.", "Haven't sent Priya the scope."),
        ("Tom will send the invoice.", "Sent Tom the invoice."),  # the other way round
        #: The same thing, and something else done to it.
        ("I promised Priya a written scope.", "Read Priya's scope."),
        ("I'll send Sam the budget figures.", "Checked the budget figures with Sam."),
        ("I'll send Ruth the wedding photos.", "Booked the wedding photos with Ruth."),
        ("Omar will fix the kitchen tap.", "Omar ordered the kitchen tap."),
        ("Lena will approve the final layout.", "Lena sent the final layout."),
        ("Tom will send the invoice.", "Ask Lena if Tom sent the invoice."),
        ("Borrowed Dan's drill.", "Dan fixed the drill."),
    ],
)
def test_a_sentence_about_something_else_settles_nothing(session, write, promise, later):
    write(5, promise)
    write(2, later)
    assert len(_read(session)) == 1


@pytest.mark.parametrize(
    ("promise", "later"),
    [
        ("I'll write the launch email for Priya.", "Sent Priya the launch email."),  # what is sent is written
        ("I'll send Lena the photos.", "Emailed Lena the photos."),
        ("I'll get back to Priya with an estimate.", "Gave Priya the estimate."),
        ("Omar will fix the kitchen tap.", "Omar repaired the kitchen tap."),
        ("Omar will fix the kitchen tap.", "The kitchen tap is sorted."),
        ("Still waiting on Tom for the SMS budget.", "Tom confirmed the SMS budget."),
        ("Lena will send the dates.", "Got the dates from Lena."),
        ("Tom will send the signed contract.", "The signed contract arrived."),
        ("I'll send Priya the scope.", "Called Priya and sent the scope."),
        ("Lent Marcus the lamp.", "Marcus brought the lamp back."),
        ("I owe Mum a call.", "Called Mum."),
        ("Tom owes me 25 for dinner.", "Tom paid me the 25 for dinner."),
        ("Still no word from Elena about the contract.", "Elena got back to me about the contract."),
        ("I've got Ben's ladder, must return it.", "Returned Ben's ladder."),
    ],
)
def test_it_is_settled_by_the_deed_in_other_words(session, write, promise, later):
    write(5, promise)
    write(2, later)
    assert _read(session) == []


def test_one_sentence_can_settle_it_among_other_things(session, write):
    write(5, "I promised Priya a written scope.")
    write(2, "Sent Priya the wireframes, the rota and the scope.")
    assert _read(session) == []


def test_what_was_written_before_a_promise_does_not_settle_it(session, write):
    write(5, "Sent Priya the scope.")
    write(2, "I promised Priya a written scope.")
    assert _read(session) == [("mine", "Priya", "Send a written scope", 1)]


def test_a_promise_made_again_after_it_was_kept_is_a_new_one(session, write):
    write(9, "I promised Tom the figures.")
    write(8, "Sent Tom the figures.")
    write(2, "I promised Tom the figures.")
    assert (len(_read(session)), len(_read(session, "settled"))) == (1, 1)


def test_called_mum_settles_call_mum(session, write):
    write(9, "I told Mum I'd call her.")
    write(2, "Called Mum.")
    assert (len(_read(session)), len(_read(session, "settled"))) == (0, 1)


def test_a_ticked_box_is_settled(session, write):
    write(3, "Actions\n- [x] Tom to confirm the SMS budget\n- [ ] Priya to share the list of services")
    assert _read(session) == [("theirs", "Priya", "Share the list of services", 1)]
    assert promises.listing(session, "settled")["theirs"][0]["settled"]["by"] == "tick"


def test_a_borrowed_thing_its_owner_collected_is_given_back(session, write):
    write(9, "Borrowed Dan's drill for the shelves.")
    write(1, "Dan collected the drill.")
    assert _read(session) == []


def test_a_full_name_and_a_first_name_are_one_person(session, write):
    write(9, "Kickoff with Harbor Lane. Priya Nair runs operations. I promised Priya a written scope.")
    write(4, "Priya Nair will share the list of services.")
    ledger = promises.Ledger(session)
    assert {p.person for p in ledger.promises} == {"priya nair"}


def test_what_nobody_has_mentioned_for_two_months_has_gone_quiet(session, write):
    write(promises.QUIET_DAYS + 1, "Tom will send over last year's booking numbers.")
    write(promises.QUIET_DAYS - 1, "Lena will send the dates.")
    assert [row[1] for row in _read(session)] == ["Lena"]
    assert [row[1] for row in _read(session, "quiet")] == ["Tom"]


def test_the_overdue_come_first_then_what_came_up_again_then_the_oldest(session, write):
    write(30, "Aisha will send the address.")
    write(20, "I owe Tom the figures.")
    write(10, "Still waiting on Marcus for the photos.")
    write(9, "Marcus hasn't sent the photos.")
    write(5, "I'll send Priya the plan by Thursday.")
    assert [row[1] for row in _read(session)] == ["Priya", "Marcus", "Aisha", "Tom"]
    assert promises.listing(session)["mine"][0]["overdue"] is True


@pytest.mark.parametrize("hidden", [{"is_deleted": True}, {"is_private": True}, {"is_board": True}, {"is_draft": True}])
def test_a_note_that_is_out_of_reach_says_nothing(session, write, hidden):
    write(3, "I promised Priya a written scope.", **hidden)
    assert promises.Ledger(session).promises == []


def test_an_archived_note_asks_for_nothing_and_still_settles(session, write):
    archived = {"archived_at": datetime(2026, 7, 31, tzinfo=timezone.utc)}
    write(9, "I owe Tom the figures.", **archived)
    write(8, "I promised Priya a written scope.")
    write(7, "Sent Priya the scope.", **archived)
    assert _read(session) == []
    assert [row[1] for row in _read(session, "settled")] == ["Priya"]


# -- the person's word ----------------------------------------------------------


def _only(client, state: str = "open") -> dict:
    listed = client.get(f"/promises?state={state}").json()
    (row,) = listed["mine"] + listed["theirs"]
    return row


def test_marked_done_it_is_settled_by_you_and_can_be_taken_back(client, session, write):
    write(5, "I owe Tom the figures.")
    promise = _only(client)
    done = client.post(f"/promises/{promise['id']}", json={"state": "done"}).json()
    assert (done["state"], done["settled"]["by"]) == ("settled", "you")
    counts = client.get("/promises").json()["counts"]
    assert counts == {"open": 0, "quiet": 0, "settled": 1, "dropped": 0}
    client.post(f"/promises/{promise['id']}", json={"state": "clear"})
    assert _only(client)["mark"] is None
    assert session.query(PromiseMark).count() == 0


def test_set_aside_it_stays_aside_until_a_later_note_raises_it(client, write):
    write(5, "I owe Tom the figures.")
    client.post(f"/promises/{_only(client)['id']}", json={"state": "dropped"})
    assert _only(client, "dropped")["person"]["name"] == "Tom"
    write(-1, "I still owe Tom the figures.")
    assert _only(client)["times"] == 1


def test_opened_again_the_sentence_that_settled_it_no_longer_does(client, write):
    write(9, "I promised Priya a written scope.")
    write(5, "Sent Priya the scope.")
    promise = _only(client, "settled")
    opened = client.post(f"/promises/{promise['id']}", json={"state": "open"}).json()
    assert opened["state"] == "open"
    write(-1, "Sent Priya the scope, all of it.")
    assert _only(client, "settled")["settled"]["quote"] == "Sent Priya the scope, all of it."


def test_a_promise_that_is_a_box_is_ticked_in_its_note(client, session, write):
    note = write(5, "Actions\n\n- [ ] Tom to approve the second invoice")
    promise = _only(client)
    client.post(f"/promises/{promise['id']}", json={"state": "done"})
    assert "- [x] Tom to approve the second invoice" in client.get(f"/entries/{note}").json()["content"]
    opened = client.post(f"/promises/{promise['id']}", json={"state": "open"}).json()
    assert opened["state"] == "open"
    assert "- [ ] Tom to approve the second invoice" in client.get(f"/entries/{note}").json()["content"]


def test_a_box_is_found_whichever_of_a_jobs_wordings_is_tried_first(session, write):
    """The wordings come from a set, so their order is any: the second one was matched against nothing."""
    from tessellate.entry import task_ticks

    said = "Tom to approve the second invoice"
    for wordings in (["Approve the second invoice", said], [said, "Approve the second invoice"]):
        assert task_ticks.tick_task(session, write(5, f"Actions\n\n- [ ] {said}"), wordings, True, lambda a, b: False)


def test_a_mark_goes_with_its_note_and_holds_none_of_its_words(client, session, write):
    note = write(5, "I owe Tom the figures.")
    client.post(f"/promises/{_only(client)['id']}", json={"state": "done"})
    row = session.query(PromiseMark).one()
    assert "figure" not in f"{row.key}{row.state}"
    client.delete(f"/entries/{note}")
    client.delete(f"/entries/{note}/purge")
    session.expire_all()
    assert session.query(PromiseMark).count() == 0


def test_a_promise_that_left_the_notes_is_not_found(client):
    answer = client.post("/promises/1-0000", json={"state": "done"})
    assert answer.status_code == 404


def test_a_large_notebook_is_read_quickly_the_second_time(session, monkeypatch):
    for n in range(400):
        session.add(Entry(content=f"Note {n}. I promised Tom the figures for week {n}.", created_at=SUITE_NOW - timedelta(days=1)))
    session.commit()
    promises.Ledger(session)
    heard = _notes_read(monkeypatch)
    promises.Ledger(session)
    assert heard == []


# -- a big notebook ------------------------------------------------------------


def test_a_deed_is_held_against_the_promises_it_could_be_about_and_no_others(session, monkeypatch):
    """Each deed was held against every open promise: 2 s and more at 4,000 of them. Counted, not timed."""
    for i in range(300):
        session.add(Entry(content=f"I'll send Priya the blue{i}x draft{i}x.", created_at=SUITE_NOW - timedelta(hours=700 - i)))
        session.add(Entry(content=f"Sent Priya the red{i}x plan{i}x.", created_at=SUITE_NOW - timedelta(hours=699 - i, minutes=30)))
    session.commit()
    asked = []
    real = promises._kept
    monkeypatch.setattr(promises, "_kept", lambda *a: asked.append(1) or real(*a))
    assert len(promises.Ledger(session).promises) == 300
    assert len(asked) < 600


def test_the_ledger_is_worked_out_once_until_something_changes(client, session, write, monkeypatch):
    built = []
    real = promises.Ledger.__init__
    monkeypatch.setattr(promises.Ledger, "__init__", lambda self, *a, **k: built.append(1) or real(self, *a, **k))
    write(3, "I'll send Priya the scope.")
    first = _only(client)
    client.get("/promises?state=quiet")
    assert len(built) == 1
    done = client.post(f"/promises/{first['id']}", json={"state": "done"}).json()
    assert done["state"] == "settled"
    assert client.get("/promises").json()["mine"] == []
    assert len(built) == 2
    write(1, "Tom will send the budget.")
    assert _only(client)["person"]["name"] == "Tom"


def test_a_remembered_ledger_is_never_shown_to_a_space_that_cannot_see_it(session, write):
    write(3, "I'll send Priya the scope.", workspace_id="work")
    seen = {}
    for space in ("all", "home", "work"):
        session.info["workspace_id"] = space
        seen[space] = len(promises.ledger(session).promises)
    session.info["workspace_id"] = "all"
    session.info["hidden_workspaces"] = {"work"}
    seen["hidden"] = len(promises.ledger(session).promises)
    session.info["hidden_workspaces"] = set()
    session.info["sealed_workspaces"] = {"work"}
    seen["sealed"] = len(promises.ledger(session).promises)
    assert seen == {"all": 1, "home": 0, "work": 1, "hidden": 0, "sealed": 0}


def test_the_list_comes_a_page_at_a_time_with_everybody_in_the_menu(client, write):
    for i in range(7):
        write(20 - i, f"I'll send {'Priya' if i % 2 else 'Omar'} the draft{i}x.")
    page = client.get("/promises?limit=3").json()
    assert len(page["mine"]) == 3 and page["totals"] == {"mine": 7, "theirs": 0}
    assert page["people"] == [{"key": "omar", "name": "Omar", "count": 4}, {"key": "priya", "name": "Priya", "count": 3}]
    rest = client.get("/promises?limit=10&offset=3").json()["mine"]
    assert len({p["id"] for p in page["mine"] + rest}) == 7
    hers = client.get("/promises?person=priya&limit=2").json()
    assert {p["person"]["name"] for p in hers["mine"]} == {"Priya"} and hers["totals"]["mine"] == 3
    assert len(hers["people"]) == 2 and hers["counts"]["open"] == 7


def _notes_read(monkeypatch) -> list[str]:
    """The notes `read_note` is asked for from here on."""
    heard: list[str] = []
    real = promises.read.read_note
    monkeypatch.setattr(promises.read, "read_note", lambda content, *rest: heard.append(content) or real(content, *rest))
    return heard


def test_somebody_new_has_only_the_notes_that_could_name_them_read_again(session, write, monkeypatch):
    """L-general-6751: one new name read a whole notebook again, over two seconds at 2,000 notes."""
    write(9, "I told Lena I'd send her the scope.")
    write(8, "I told zeph I'd send him the map.")
    write(7, "Walked by the river.")
    write(6, "**Zep**h and the hall.")
    promises.Ledger(session)
    heard = _notes_read(monkeypatch)
    session.add(Entity(name="Zeph", kind="person"))
    session.commit()
    ledger = promises.Ledger(session)
    assert heard == ["I told zeph I'd send him the map.", "**Zep**h and the hall."]
    assert [(p.side, p.person) for p in ledger.promises] == [("mine", "lena"), ("mine", "zeph")]
    promises.Ledger(session)
    assert len(heard) == 2, "a third look reads nothing"


@pytest.mark.parametrize(("name", "text"), [("Mum", "buy mom a present"), ("O’Neil", "I told O'Neil I'd send him the plan."), ("Anne-Marie Roe", "i owe anne-marie 20"), ("the landlord", "Ring My Landlord")])
def test_a_known_name_is_found_however_it_is_written(name, text):
    known, first = promises._by_first_word(frozenset({promises.who_key(name)}))
    assert promises._named_here(text, first) == known


def test_a_note_made_private_leaves_no_promise_in_memory(session, write):
    """The ledger and the reading behind it are the note's own words: `core/text_memo.py` empties them with the rest."""
    promises.ledger(session)
    kept = write(3, "I told Lena I'd send her the scope.")
    assert promises.ledger(session).promises and len(promises._READ) and len(promises._LEDGERS)
    session.get(Entry, kept).is_private = True
    session.commit()
    assert (len(promises._READ), len(promises._LEDGERS)) == (0, 0)
