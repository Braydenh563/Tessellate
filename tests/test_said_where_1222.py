"""What chat says when the thing is not chat's to do: the bin's own questions, and where the button is
(2026-12-22 audits, a1 "Bin and count questions", b1 "does not say where")."""

from __future__ import annotations

import pytest

from tests._chat_acts import ask, events, note, remind, run, said


def _offer(turn):
    return next((e["offer"] for e in turn if e["type"] == "offer"), None)


def _bin(client, entry_id):
    answered = client.delete(f"/entries/{entry_id}")
    assert answered.status_code < 300


@pytest.mark.parametrize("sentence", ["empty the bin", "empty my trash", "please empty the recycle bin", "clear the bin", "delete the bin", "delete everything in the bin", "clean out the trash"])
def test_emptying_the_bin_is_left_to_the_bin(client, sentence):
    note(client, "Bin day is Thursday")
    turn = events(client, sentence)
    assert not any(e["type"] == "act" for e in turn)
    assert "cannot be undone" in said(turn) and "Bin day" not in said(turn)
    assert _offer(turn)["surface"] == "reveal:library-bin"


def test_the_bin_day_note_can_still_be_deleted(client):
    note(client, "Bin day is Thursday")
    line, card = ask(client, "delete the bin day note")
    assert card, line


@pytest.mark.parametrize("sentence", ["how many notes have I deleted", "how many notes are in the bin?", "how many deleted notes do I have", "how many things did I delete"])
def test_deleted_notes_are_counted_in_the_bin(client, sentence):
    note(client, "Dentist at four")
    assert "bin is empty" in said(events(client, sentence)).lower()
    for text in ("Old list", "Older list"):
        _bin(client, note(client, text))
    assert said(events(client, sentence)).startswith("You have 2 notes in the bin.")


def test_did_i_delete_reads_the_bin_and_the_notes(client):
    kept, gone = note(client, "# Dentist note\nTeeth on Friday"), note(client, "# Boiler service\nBook the engineer")
    _bin(client, gone)
    assert said(events(client, "did I delete the dentist note?")).startswith("No. “Dentist note” is still in your notes")
    line = said(events(client, "did I delete the boiler note?"))
    assert line.startswith("Yes. “Boiler service” is in the bin") and "restore" in line
    assert "found no note about “passport”" in said(events(client, "did I delete my passport note"))
    assert kept


def test_a_sealed_note_in_the_bin_is_not_named(client):
    client.headers.update({"X-Auth-Token": client.post("/auth/setup", json={"password": "correct horse 9"}).json()["token"]})
    hidden = note(client, "# Harbour surprise\nThe party")
    answered = client.post(f"/entries/{hidden}/privacy", json={"private": True})
    assert answered.status_code < 300
    _bin(client, hidden)
    assert "Harbour" not in said(events(client, "did I delete the surprise note?"))


@pytest.mark.parametrize("sentence", ["make the passport note private", "lock the passport note", "make my passport note private please", "hide the passport note"])
def test_a_private_note_is_made_from_its_own_menu(client, sentence):
    note(client, "# Passport\nRenew it")
    turn = events(client, sentence)
    assert "Make private" in said(turn) and "menu" in said(turn), said(turn)
    assert "Passport" in said(turn)


@pytest.mark.parametrize("sentence", ["which model are you using?", "which model are you using", "what model is this?", "is a model connected?"])
def test_the_model_question_may_end_in_a_question_mark(client, sentence):
    line = said(events(client, sentence))
    assert "model" in line and "Settings, Models" in line, line


def test_put_it_back_with_nothing_deleted_says_so(client):
    line, card = ask(client, "put it back")
    assert card is None and "“”" not in line and "bin has no notes" in line, line


def test_put_it_back_offers_the_note_just_binned(client):
    _bin(client, note(client, "# Boiler service\nBook the engineer"))
    line, card = ask(client, "put it back")
    assert card and "Boiler service" in card["label"], line


def test_the_words_of_the_bin_in_a_note_stay_the_notes(client):
    note(client, "Private school fees are due")
    remind(client, "remind me to pay the fees on Friday at 9")
    assert "Make private" not in said(events(client, "what did I write about private school fees"))
    line, card = ask(client, "delete the private school fees note")
    assert card, line
    run(client, card["steps"])
    line, card = ask(client, "restore the private school fees note")
    assert card, line
