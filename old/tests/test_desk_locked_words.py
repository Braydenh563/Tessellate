"""With the vault shut, words that cannot be compared are never taken for ordinary ones: the desk's draft is private,
plain or unchecked. A draft judged private with the key open stays private; an unchecked one is never written
readable by itself; an explicit save goes through and says it was not checked."""

from __future__ import annotations

import json

from tessellate.core import vault
from tests.test_desk_private_words import NOTE, PARA, _make, signed_in  # noqa: F401


def _put(client, **desk):
    desk = {"noteId": None, "fromNote": None, "sources": [], "versions": [], **desk}
    return client.put("/kept-words", json={"held": {"desk:draft": json.dumps(desk)}})


def test_pasted_words_with_no_id_are_not_plain_while_shut(signed_in):  # noqa: F811
    _make(signed_in, PARA)
    vault.revoke_all()
    for draft in (PARA, "nothing anyone wrote before"):
        said = _put(signed_in, draft=draft)
        assert said.status_code == 200, said.text
        assert said.json()["desk"] == {"held": False, "unchecked": True}


def test_a_draft_judged_private_stays_private_while_shut(signed_in):  # noqa: F811
    _make(signed_in, PARA)
    assert _put(signed_in, draft=PARA).status_code == 200
    vault.revoke_all()
    assert _put(signed_in, draft=PARA + "\nOne more line of my own.").status_code == 409
    saved = signed_in.post("/entries", json={"content": PARA, "from_desk": True})
    assert saved.status_code >= 400, saved.text


def test_a_draft_judged_private_by_its_source_stays_private_without_the_id(signed_in):  # noqa: F811
    secret = _make(signed_in, PARA)
    words = "Translated words that match nothing written anywhere else"
    assert _put(signed_in, draft=words, fromNote=secret).status_code == 200
    vault.revoke_all()
    assert _put(signed_in, draft=words).status_code == 409


def test_an_explicit_save_while_shut_goes_through_and_says_it_was_not_checked(signed_in):  # noqa: F811
    _make(signed_in, NOTE)
    public = _make(signed_in, "A readable list", private=False)
    vault.revoke_all()
    made = signed_in.post("/entries", json={"content": "Buy apples", "from_desk": True})
    assert made.status_code == 201, made.text
    assert made.json()["private_unchecked"] is True
    on = signed_in.put(f"/entries/{public}", json={"content": "A readable list\nand pears", "from_desk": True})
    assert on.status_code == 200, on.text
    assert on.json()["private_unchecked"] is True
    typed = signed_in.post("/entries", json={"content": "typed in Capture"})
    assert typed.json().get("private_unchecked", False) is False


def test_nothing_is_unchecked_while_open_or_with_nothing_private(signed_in):  # noqa: F811
    answer = signed_in.post("/entries", json={"content": "a", "from_desk": True})
    assert answer.json().get("private_unchecked", False) is False
    vault.revoke_all()
    assert _put(signed_in, draft="b").json()["desk"]["plain"]
    answer = signed_in.post("/entries", json={"content": "c", "from_desk": True})
    assert answer.json().get("private_unchecked", False) is False


def test_what_was_judged_is_remembered_as_digests_only(signed_in):  # noqa: F811
    from tessellate.entry import private_words

    _make(signed_in, PARA)
    _put(signed_in, draft=PARA)
    assert private_words._JUDGED
    assert not any("bracknell" in str(one).lower() for one in private_words._JUDGED)
