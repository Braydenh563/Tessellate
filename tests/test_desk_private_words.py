"""The writing desk's words: the server alone says whose they are (`entry/private_words`), keeps the draft sealed
(`PUT /kept-words`, "desk:draft") without writing over another window's, and says nothing about a shut private space."""

from __future__ import annotations

import json

import pytest

from tessellate.core import spacelock, vault
from tessellate.core.database import Entry
from tessellate.entry import private_words

PASSWORD = "correct horse battery"
NOTE = "Call the vet Friday about Quillfeather"
PARA = (
    "My therapist said the panic attacks started after the Bracknell redundancy. "
    "I have not told Sam about the second diagnosis or the debts."
)


@pytest.fixture()
def signed_in(client):
    spacelock.close_all()
    token = client.post("/auth/setup", json={"password": PASSWORD}).json()["token"]
    client.headers.update({"X-Auth-Token": token})
    yield client
    spacelock.close_all()


def _make(client, content=NOTE, private=True, space="default"):
    here = {"X-Workspace-ID": space}
    made = client.post("/entries", json={"content": content, "private": private}, headers=here)
    assert made.status_code in (200, 201), made.text
    return made.json()["id"]


def _space(client, private=False, name="Quiet"):
    made = client.post("/spaces", json={"name": name, "is_private": private})
    assert made.status_code == 200, made.text
    return made.json()["id"]


def _unlock(client):
    opened = client.post("/private-spaces/unlock", json={"secret": PASSWORD})
    assert opened.status_code == 200, opened.text


def _keep(client, **desk):
    done = client.put("/kept-words", json={"held": {"desk:draft": json.dumps(desk)}})
    assert done.status_code == 200, done.text
    return done.json()["desk"]


def _held(client):
    held = client.get("/kept-words").json()["held"]
    return sorted((json.loads(v) for k, v in held.items() if k.startswith("desk:")), key=lambda d: d["at"])


def _save(client, content=NOTE, space="default", **where):
    body = {"content": content, "from_desk": True, **where}
    made = client.post("/entries", json=body, headers={"X-Workspace-ID": space})
    assert made.status_code in (200, 201), made.text
    return made.json()["is_private"]


@pytest.mark.parametrize(
    ("note", "words"),
    [
        (PARA, "I have not told Sam about the second diagnosis or the debts."),
        (PARA, PARA.replace("said", "says")),
        ("PIN 4821", "PIN 4821"),
        ("pin 093", "the code\npin 093"),
        ("- call Dr Amara about results\n- ask about leave", "call Dr Amara about results\nask about leave"),
        ("Bank things\nring the bank\npay the vet", "ring the bank\nsomething of mine\npay the vet"),
        (NOTE, f"Draft in progress.\n{NOTE}\nAnd more."),
    ],
)
def test_words_of_a_private_note_save_as_a_private_note(signed_in, note, words):
    _make(signed_in, note)
    assert _save(signed_in, words) is True


@pytest.mark.parametrize(
    "words",
    ["## Meeting notes\nmy own words about the garden", "Readable words only, nothing of anyone's", "I wrote: ring the bank before noon"],
)
def test_one_shared_heading_or_short_line_stays_readable(signed_in, words):
    _make(signed_in, "## Meeting notes\nWhat the consultant said about the scan\nring the bank\nthe third line here")
    assert _save(signed_in, words) is False


def test_an_open_private_spaces_documents_and_a_private_notes_old_version_count(signed_in):
    vault_space = _space(signed_in, private=True)
    _unlock(signed_in)
    words = "The Ostrander settlement figure is not to be repeated"
    made = signed_in.post("/documents", json={"title": "P", "content": words}, headers={"X-Workspace-ID": vault_space})
    assert made.status_code in (200, 201), made.text
    assert _save(signed_in, words.lower()) is True
    earlier = "An earlier wording about the Larkspur diagnosis and its cost"
    note = _make(signed_in, earlier, private=False)
    answer = signed_in.put(f"/entries/{note}", json={"content": "A different thing altogether now"})
    assert answer.status_code == 200
    answer = signed_in.post(f"/entries/{note}/privacy", json={"private": True})
    assert answer.status_code == 200
    assert _save(signed_in, earlier) is True


@pytest.mark.parametrize("how", ["another space", "binned", "purged", "unnamed", "private space, shut"])
def test_a_source_that_is_or_may_be_private_makes_the_save_private(signed_in, how):
    work = _space(signed_in, private=how == "private space, shut", name="Elsewhere")
    if how == "private space, shut":
        _unlock(signed_in)
    source = -1 if how == "unnamed" else _make(signed_in, private=how != "private space, shut", space=work)
    if how in ("binned", "purged"):
        answer = signed_in.delete(f"/entries/{source}", headers={"X-Workspace-ID": work})
        assert answer.status_code == 200
    if how == "purged":
        emptied = signed_in.post("/recycle-bin/empty", headers={"X-Workspace-ID": work})
        assert emptied.status_code == 200, emptied.text
    signed_in.post("/private-spaces/lock")
    assert _save(signed_in, "something else entirely", from_note_id=source) is True
    assert _save(signed_in, "something else again", from_ids=[source]) is True
    refused = signed_in.post("/documents", json={"title": "x", "content": "carried words", "from_note_id": source})
    assert refused.status_code in (400, 409, 422), refused.text
    split = signed_in.post("/entries/extract/preview", json={"text": "carried words", "source_entry_ids": [source]})
    assert split.status_code == 422, split.text


def test_private_words_are_not_split_into_readable_notes(signed_in):
    _make(signed_in)
    split = signed_in.post("/entries/extract/preview", json={"text": NOTE, "from_desk": True})
    assert split.status_code == 422, split.text


@pytest.mark.parametrize("words", [NOTE, "nothing of the sort, never written down"])
def test_a_shut_space_answers_the_same_for_its_words_and_any_other(signed_in, words):
    vault_space = _space(signed_in, private=True)
    _unlock(signed_in)
    _make(signed_in, private=False, space=vault_space)
    signed_in.post("/private-spaces/lock")
    said = _keep(signed_in, draft=words, noteId=None)
    assert sorted(said) == ["forked", "held", "id", "rev"] and said["held"] is True
    assert [d["draft"] for d in _held(signed_in)] == [words]
    assert _save(signed_in, words) is False


def test_a_draft_from_a_private_space_stays_behind_its_lock_and_is_never_written_over(signed_in):
    vault_space = _space(signed_in, private=True)
    _unlock(signed_in)
    _make(signed_in, private=False, space=vault_space)
    first = _keep(signed_in, draft=NOTE)
    signed_in.post("/private-spaces/lock")
    assert _held(signed_in) == []
    second = _keep(signed_in, draft="a second desk")
    assert second["held"] is True and second["id"] != first["id"]
    _unlock(signed_in)
    assert [d["draft"] for d in _held(signed_in)] == [NOTE, "a second desk"]


def test_two_windows_keep_both_drafts_and_the_second_is_told(signed_in):
    one = _keep(signed_in, draft="started here")
    two = _keep(signed_in, draft="TAB B", id=one["id"], base=one["rev"])
    assert two["forked"] is False
    stale = _keep(signed_in, draft="TAB A: forty minutes of writing", id=one["id"], base=one["rev"])
    assert stale["forked"] is True and stale["id"] != one["id"]
    assert [d["draft"] for d in _held(signed_in)] == ["TAB B", "TAB A: forty minutes of writing"]


def test_clearing_lets_go_only_of_what_this_window_read(signed_in):
    one = _keep(signed_in, draft="started here")
    other = _keep(signed_in, draft="changed elsewhere", id=one["id"], base=one["rev"])
    _keep(signed_in, clear=[[one["id"], one["rev"]]])
    assert [d["draft"] for d in _held(signed_in)] == ["changed elsewhere"]
    _keep(signed_in, clear=[[other["id"], other["rev"]]])
    assert _held(signed_in) == []


def test_a_draft_over_the_cap_is_refused_and_the_held_one_stays(signed_in):
    one = _keep(signed_in, draft="kept")
    over = signed_in.put("/kept-words", json={"held": {"desk:draft": json.dumps({"draft": "x" * 500_000, "id": one["id"], "base": one["rev"]})}})
    assert over.status_code == 413
    assert [d["draft"] for d in _held(signed_in)] == ["kept"]


def test_with_no_password_the_page_is_told_it_may_keep_the_desk(client):
    vault.close()
    done = client.put("/kept-words", json={"held": {"desk:draft": json.dumps({"draft": "mine"})}})
    assert done.json()["desk"] == {"held": False, "plain": True}


def test_words_from_a_private_note_are_not_written_into_a_readable_one(signed_in, session):
    secret = _make(signed_in)
    target = _make(signed_in, "A readable list", private=False)
    refused = signed_in.put(f"/entries/{target}", json={"content": "carried on", "from_desk": True, "from_note_id": secret})
    assert refused.status_code == 409, refused.text
    refused = signed_in.put(f"/entries/{target}", json={"content": f"A readable list\n{NOTE}", "from_desk": True})
    assert refused.status_code == 409, refused.text
    session.expire_all()
    assert session.get(Entry, target).content == "A readable list"
    allowed = signed_in.put(f"/entries/{target}", json={"content": "A readable list, longer", "from_desk": True})
    assert allowed.status_code == 200, allowed.text
    into_private = signed_in.put(f"/entries/{secret}", json={"content": f"{NOTE}. Done.", "from_desk": True, "from_note_id": secret})
    assert into_private.status_code == 200, into_private.text


def test_the_private_words_are_read_once_and_forgotten_at_a_lock(signed_in):
    _make(signed_in)
    _save(signed_in, "first")
    assert private_words._CACHE
    signed_in.post("/auth/lock")
    assert not private_words._CACHE


def test_text_read_from_a_private_notes_file_is_not_filed_as_a_readable_document(signed_in):
    secret = _make(signed_in)
    upload = signed_in.post(f"/entries/{secret}/files", files={"file": ("a.txt", b"words in a file", "text/plain")})
    assert upload.status_code in (200, 201), upload.text
    url = f"/files/{upload.json()['attachments'][0]['id']}"
    refused = signed_in.post("/documents", json={"title": "x", "content": "words in a file", "from_file": url})
    assert refused.status_code in (400, 409, 422), refused.text


def test_a_shut_vault_still_saves_words_that_name_no_private_note(signed_in):
    _make(signed_in)
    public = _make(signed_in, "A readable shopping list", private=False)
    vault.revoke_all()
    assert _save(signed_in, "Buy apples and pears") is False
    #: The desk's own copy is another matter: with something private and nothing to compare it with, it is not
    #: written readable (tests/test_desk_locked_words.py).
    assert _keep(signed_in, thoughts="Buy apples", draft="", noteId=public, fromNote=None, sources=[], versions=[])["unchecked"]
    on = signed_in.post("/entries", json={"content": "And plums", "from_desk": True, "from_note_id": public})
    assert on.status_code == 201, on.text


@pytest.mark.parametrize("named", ["noteId", "fromNote", "sources", "versions"])
def test_a_shut_vault_keeps_no_plain_draft_that_names_a_private_note(signed_in, named):
    secret = _make(signed_in)
    vault.revoke_all()
    desk = {"thoughts": "Words", "draft": "", "noteId": None, "fromNote": None, "sources": [], "versions": []}
    desk[named] = [{"id": secret, "text": "w"}] if named in ("sources", "versions") else secret
    kept = signed_in.put("/kept-words", json={"held": {"desk:draft": json.dumps(desk)}})
    assert kept.status_code == 409, kept.text
