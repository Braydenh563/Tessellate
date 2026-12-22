"""Categories proposed for the unfiled pile (`entry/shelves.py`).

A new notebook has nothing for the no-model filer to learn from, so every note
waits in Uncategorised. These cover what is offered, what is left alone, and
that one Undo puts the notebook back as it was.
"""

from __future__ import annotations

PILE = [
    "Bread attempt one: dense, under-proved. Try a longer second rise.",
    "Bread attempt two: much better crust. Crumb still tight.",
    "Bread attempt three: finally. Open crumb.",
    "Booking flow questions: do we need accounts at all?",
    "Booking flow: Sam agrees, no accounts.",
    "Booking flow shipped to staging.",
    "Ran 5k! 34 minutes.",
    "Ran 4k. Left calf sore afterwards.",
    "Wrap Mum's teapot.",
    "Spoke to Dad. He sounds well.",
    "Properly cold outside and the room was tight for space.",
    "A finally quiet afternoon in the spare room.",
]


def _save(client, content, **extra):
    response = client.post("/entries", json={"content": content, **extra})
    assert response.status_code == 201, response.text
    return response.json()


def _groups(client):
    body = client.get("/tidy/shelves").json()
    return body, {g["name"]: g for g in body["groups"]}


def _texts(group, saved):
    by_id = {n["id"]: n["content"] for n in saved}
    return {by_id[n["id"]] for n in group["notes"]}


def test_the_pile_groups_by_subject_phrase_and_series(client):
    saved = [_save(client, text) for text in PILE]
    body, groups = _groups(client)

    assert _texts(groups["Food & cooking"], saved) == set(PILE[0:3])
    assert _texts(groups["Booking flow"], saved) == set(PILE[3:6])
    assert _texts(groups["Health & fitness"], saved) == set(PILE[6:8])
    assert _texts(groups["Family & friends"], saved) == set(PILE[8:10])
    #: Everyday words ("tight", "room", "finally") join nothing.
    assert body["grouped"] == 10
    assert body["left"] == 2
    assert all(note["why"] for group in body["groups"] for note in group["notes"])
    #: Reading changes nothing.
    assert {n["category"] for n in client.get("/entries").json()} == {"Uncategorised"}


def test_only_the_sensitive_note_is_left_for_the_person_to_tick(client):
    for text in ["Ran 5k! 34 minutes.", "Dentist on Thursday about the chipped molar."]:
        _save(client, text)
    _body, groups = _groups(client)

    ticks = {n["title"]: n["sensitive"] for n in groups["Health & fitness"]["notes"]}
    assert sorted(ticks.values()) == [False, True]
    assert ticks[next(t for t in ticks if t.startswith("Dentist"))]


def test_private_and_draft_notes_are_left_out(client):
    saved = [_save(client, text) for text in PILE[0:3]]
    _save(client, "Bread attempt four, secret.", is_draft=True)
    body, groups = _groups(client)

    assert {n["id"] for n in groups["Food & cooking"]["notes"]} == {n["id"] for n in saved}
    assert body["unfiled"] == 3


def test_apply_makes_the_categories_and_one_undo_removes_them(client):
    saved = [_save(client, text) for text in PILE]
    _body, groups = _groups(client)
    chosen = [
        {"name": "Baking", "ids": [n["id"] for n in groups["Food & cooking"]["notes"]]},
        {"name": "Booking flow", "ids": [n["id"] for n in groups["Booking flow"]["notes"]]},
    ]

    result = client.post("/tidy/shelves/apply", json={"groups": chosen}).json()

    assert result["applied"] == 6 and result["made"] == 2
    assert result["message"] == "Made 2 categories and filed 6 notes"
    after = {n["id"]: n["category"] for n in client.get("/entries").json()}
    assert [after[n["id"]] for n in saved[0:6]] == ["Baking"] * 3 + ["Booking flow"] * 3

    undone = client.post(f"/tidy/undo/{result['undo_id']}").json()

    assert undone["restored"] == 6
    assert {n["category"] for n in client.get("/entries").json()} == {"Uncategorised"}
    names = {c["name"] for c in client.get("/categories").json()}
    assert not {"Baking", "Booking flow"} & names


def test_apply_leaves_a_note_filed_since_the_list_was_read(client):
    saved = [_save(client, text) for text in PILE[0:3]]
    client.put(f"/entries/{saved[0]['id']}", json={"category": "Kept"})

    result = client.post("/tidy/shelves/apply", json={"groups": [{"name": "Baking", "ids": [n["id"] for n in saved]}]}).json()

    assert result["applied"] == 2
    assert {n["id"]: n["category"] for n in client.get("/entries").json()}[saved[0]["id"]] == "Kept"


def test_an_existing_category_takes_the_notes_under_its_own_spelling(client):
    _save(client, "Leek and potato soup, simmer for an hour.", category="Food & Cooking")
    _save(client, "Bread attempt two: much better crust. Crumb still tight.")
    _body, groups = _groups(client)

    assert groups["Food & Cooking"]["existing"]


def test_a_new_note_files_itself_once_the_categories_exist(client):
    for text in PILE[0:3]:
        _save(client, text)
    _body, groups = _groups(client)
    client.post(
        "/tidy/shelves/apply",
        json={"groups": [{"name": "Food & cooking", "ids": [n["id"] for n in groups["Food & cooking"]["notes"]]}]},
    )

    later = _save(client, "Bread attempt four: crumb and crust both right.")

    assert later["category"] == "Food & cooking"


def test_one_shared_word_does_not_put_a_note_in_an_existing_category(client):
    for text in ("The usability test went well.", "Booked the room for the second test.", "Test notes are in the folder."):
        _save(client, text, category="Booking app")
    stranger = _save(client, "Burnt cheesecake test: 210C for 35 minutes.")

    _body, groups = _groups(client)

    assert stranger["id"] not in {n["id"] for n in groups.get("Booking app", {"notes": []})["notes"]}
