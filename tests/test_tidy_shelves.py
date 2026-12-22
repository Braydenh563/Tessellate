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
    draft = _save(client, "Bread attempt four, unfinished.", is_draft=True)
    secret = _save(client, "Bread attempt five, secret.")
    token = client.post("/auth/setup", json={"password": "testpassword123"}).json()["token"]
    client.headers.update({"X-Auth-Token": token})
    made = client.post(f"/entries/{secret['id']}/privacy", json={"private": True})
    assert made.status_code == 200, made.text
    body, groups = _groups(client)

    assert {n["id"] for n in groups["Food & cooking"]["notes"]} == {n["id"] for n in saved}
    listed = {n["id"] for g in body["groups"] for n in g["notes"]}
    assert not listed & {draft["id"], secret["id"]}

    ids = [n["id"] for n in saved] + [draft["id"], secret["id"]]
    result = client.post("/tidy/shelves/apply", json={"groups": [{"name": "Baking", "ids": ids}]}).json()
    assert result["applied"] == 3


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


def _apply(client, *groups):
    body = {"groups": [{"name": name, "ids": [n["id"] for n in notes]} for name, notes in groups]}
    return client.post("/tidy/shelves/apply", json=body).json()


def _categories(client):
    return {n["id"]: n["category"] for n in client.get("/entries").json()}


def _rows(action=None):
    from sqlalchemy import select

    from tessellate.core import deps
    from tessellate.core.database import AuditLog

    with deps.get_db().session() as session:
        found = session.scalars(select(AuditLog).where(AuditLog.entity_type == "entry")).all()
        return [r.action for r in found if action in (None, r.action)]


def _state(entry_id):
    from tessellate.core import deps
    from tessellate.core.database import Entry

    with deps.get_db().session() as session:
        entry = session.get(Entry, entry_id)
        return entry.filing_state, entry.filing_proposal, bool(entry.user_filed)


def test_filed_notes_do_not_make_the_list_slow(client, monkeypatch):
    """The filer's per-note decision cost 29 s for 1500 notes: not used here."""
    from tessellate.ai import lexical_filing

    _save(client, "The usability test went well.", category="Booking app")
    for text in PILE:
        _save(client, text)
    calls = []
    real = lexical_filing.decide
    monkeypatch.setattr(lexical_filing, "decide", lambda *a, **k: calls.append(1) or real(*a, **k))

    shelves_read = client.get("/tidy/shelves")
    assert shelves_read.status_code == 200
    assert not calls


def test_an_existing_category_takes_only_notes_that_share_its_own_words(client):
    strangers = [
        _save(client, text)
        for text in ("Call Mum about Sunday lunch", "Kitchen tap is dripping", "Water the basil", "Plant the tomatoes")
    ]
    kin = _save(client, "Try more garlic and parmesan next time.")
    #: The category comes after, or the save itself would file them.
    for text in (
        "Pasta recipe: garlic, olive oil, basil and parmesan.",
        "Soup recipe: simmer the lentils with garlic and cumin for an hour.",
    ):
        _save(client, text, category="Recipes")

    _body, groups = _groups(client)

    taken = {n["id"] for n in groups.get("Recipes", {"notes": []})["notes"]}
    assert kin["id"] in taken
    assert not taken & {n["id"] for n in strangers}


def test_a_failure_part_way_moves_nothing(client, monkeypatch):
    from tessellate.entry import manager

    saved = [_save(client, text) for text in PILE[0:3]]
    real = manager.category_name_for

    def broken(session, entry):
        if entry.id == saved[2]["id"]:
            raise RuntimeError("disk full")
        return real(session, entry)

    monkeypatch.setattr(manager, "category_name_for", broken)
    try:
        client.post("/tidy/shelves/apply", json={"groups": [{"name": "Baking", "ids": [n["id"] for n in saved]}]})
    except RuntimeError:
        pass  # the planted failure, raised through the test client
    monkeypatch.setattr(manager, "category_name_for", real)

    assert set(_categories(client).values()) == {"Uncategorised"}


def test_undo_leaves_a_note_the_person_has_since_moved(client):
    saved = [_save(client, text) for text in PILE[0:3]]
    result = _apply(client, ("Baking", saved))
    client.put(f"/entries/{saved[0]['id']}", json={"category": "Mine"})

    undone = client.post(f"/tidy/undo/{result['undo_id']}").json()

    assert undone["restored"] == 2
    after = _categories(client)
    assert after[saved[0]["id"]] == "Mine"
    assert after[saved[1]["id"]] == "Uncategorised"


def test_the_merge_reviews_undo_also_leaves_a_later_move(client):
    from tessellate.core import deps
    from tessellate.entry import tidy

    note = _save(client, "Ran 5k! 34 minutes.", category="Gym")
    client.put(f"/entries/{note['id']}", json={"category": "Mine"})
    with deps.get_db().session() as session:
        gym = client.get("/categories").json()
        mine = next(c["id"] for c in gym if c["name"] == "Mine")
        undo = {"moved": [{"id": note["id"], "category": "Gym", "user_filed": True, "to": mine + 1000}]}
        assert tidy._undo_moved(session, undo) == 0


def test_applying_teaches_no_correction_and_undo_restores_how_it_was_filed(client):
    from tessellate.core import deps
    from tessellate.core.database import Entry
    from tessellate.entry import manager

    saved = [_save(client, text) for text in PILE[0:3]]
    with deps.get_db().session() as session:
        for note in saved:
            entry = session.get(Entry, note["id"])
            entry.filing_state, entry.filing_proposal = manager.WORDS_FILED, "Recipes"
        session.commit()
    before = [_state(n["id"]) for n in saved]

    result = _apply(client, ("Baking", saved))
    assert [_state(n["id"])[0] for n in saved] == ["done"] * 3
    client.post(f"/tidy/undo/{result['undo_id']}")

    assert not _rows("correction")
    assert [_state(n["id"]) for n in saved] == before


def test_each_space_keeps_its_own_categories(client):
    space = client.post("/spaces", json={"name": "Uni"}).json()["id"]
    there = {"X-Workspace-ID": space}
    here = [_save(client, text) for text in PILE[0:3]]
    away = [client.post("/entries", json={"content": text}, headers=there).json() for text in PILE[0:3]]
    client.post("/entries", json={"content": "Leek soup, simmer an hour.", "category": "Food & cooking"}, headers=there)
    everywhere = {"X-Workspace-ID": "all"}

    body = client.get("/tidy/shelves", headers=everywhere).json()
    food = next(g for g in body["groups"] if g["name"] == "Food & cooking")
    #: Space "Uni" has it; the default space does not yet, so it is not "already yours".
    assert not food["existing"]

    result = client.post(
        "/tidy/shelves/apply",
        json={"groups": [{"name": "Food & cooking", "ids": [n["id"] for n in here + away]}]},
        headers=everywhere,
    ).json()
    assert result["made"] == 1
    client.post(f"/tidy/undo/{result['undo_id']}", headers=everywhere)

    default = client.get("/categories", headers={"X-Workspace-ID": "default"}).json()
    assert "Food & cooking" not in {c["name"] for c in default}
    assert "Food & cooking" in {c["name"] for c in client.get("/categories", headers=there).json()}


def test_sensitive_notes_wait_whichever_pass_placed_them(client):
    texts = [
        "My doctor says I am diabetic. Booking flow can wait.",
        "Ring the clinic about the biopsy results.",
        "Booking flow shipped to staging.",
        "Booking flow: Sam agrees, no accounts.",
        "Ran 5k! 34 minutes.",
    ]
    saved = [_save(client, text) for text in texts]
    _body, groups = _groups(client)

    waiting = {n["id"] for g in groups.values() for n in g["notes"] if n["sensitive"]}
    placed = {n["id"] for g in groups.values() for n in g["notes"]}
    assert {saved[0]["id"], saved[1]["id"]} & placed <= waiting
    assert waiting and saved[4]["id"] not in waiting


def test_garden_jobs_are_not_cooking_and_an_oven_temperature_is(client):
    saved = [
        _save(client, text)
        for text in ("Water the basil", "Plant the tomatoes", "Roast chicken at 200C", "Simmer the leek soup for an hour.")
    ]
    _body, groups = _groups(client)

    assert _texts(groups["Garden"], saved) == {"Water the basil", "Plant the tomatoes"}
    assert _texts(groups["Food & cooking"], saved) == {"Roast chicken at 200C", "Simmer the leek soup for an hour."}


def test_a_category_named_for_part_of_a_subject_takes_it(client):
    _save(client, "Leg day: squats and lunges.", category="Fitness")
    for text in ("Ran 5k! 34 minutes.", "Ran 4k. Left calf sore afterwards."):
        _save(client, text)
    _body, groups = _groups(client)

    assert "Health & fitness" not in groups
    assert groups["Fitness"]["existing"]
    assert len(groups["Fitness"]["notes"]) == 2


def test_the_count_is_the_whole_pile_even_past_the_cap(client, monkeypatch):
    from tessellate.entry import shelves

    monkeypatch.setattr(shelves, "MAX_NOTES", 3)
    for text in PILE[0:5]:
        _save(client, text)
    body, _groups_ = _groups(client)

    assert body["unfiled"] == 5
    assert body["left"] == 5 - body["grouped"]


def test_a_note_the_person_placed_is_not_refiled_by_the_background_job(client, monkeypatch):
    from tessellate.core import deps
    from tessellate.core.database import Entry
    from tessellate.entry import filing_background

    note = _save(client, "Bread attempt one: dense.", category="Baking")
    with deps.get_db().session() as session:
        entry = session.get(Entry, note["id"])
        entry.filing_state, entry.user_filed = "pending", True
        workspace = entry.workspace_id
        session.commit()
    monkeypatch.setattr(filing_background, "_file_entry_now", lambda *a, **k: ("Elsewhere", 90, "semantic-match"))

    filing_background._file_entry_in_background(note["id"], workspace)

    assert _categories(client)[note["id"]] == "Baking"


def test_a_category_named_from_a_phrase_keeps_the_capitals_the_notes_write(client):
    for text in [
        "Jordan Ellis lent a ladder.",
        "Lunch with Jordan Ellis again.",
        "A postcard from Jordan Ellis arrived.",
    ]:
        _save(client, text)
    _body, groups = _groups(client)

    assert "Jordan Ellis" in groups


def test_a_verb_or_a_bare_word_makes_no_category_name(client):
    for text in [
        "Owe Jordan £10 for the cinema.",
        "Owe Jordan a coffee.",
        "Owe Jordan the charger.",
        "Owe Priya a lift.",
        "Owe Priya some change.",
        "Owe Priya a drink.",
        "Allotment number is 12.",
        "Ticket number for the allotment number board.",
        "Gave out the allotment number twice.",
    ]:
        _save(client, text)
    body, _ = _groups(client)

    words = {w.casefold() for g in body["groups"] for w in g["name"].split()}
    assert not words & {"owe", "number"}


def test_the_card_is_read_once_until_a_note_changes(client, monkeypatch):
    """Audit 1222 (b2, c2): every open worked the pile out from nothing, 7 s at 3,000 notes."""
    from tessellate.entry import shelves

    for text in PILE:
        _save(client, text)
    built = []
    real = shelves.suggest
    monkeypatch.setattr(shelves, "suggest", lambda session: built.append(1) or real(session))
    first = client.get("/tidy/shelves").json()
    assert client.get("/tidy/shelves").json() == first
    assert built == [1]
    _save(client, "Bread attempt four: the best yet.")
    after = client.get("/tidy/shelves").json()
    assert built == [1, 1]
    assert after["unfiled"] == first["unfiled"] + 1


def test_a_note_is_cleaned_once_however_many_phrases_it_holds(client, monkeypatch):
    """The wait was `lexical_filing.clean` run on a note again for each phrase it shares (49,225 calls at 3,000 notes),
    phrases that place nothing included; and one write must not have the whole pile read again."""
    from tessellate.ai import lexical_filing
    from tessellate.core import text_memo
    from tessellate.entry import shelves

    for n in range(6):
        _save(client, f"Copper kettle harbour lantern orchard violin meadow, sample {n}.")
    text_memo.forget()
    cleaned = []
    real = lexical_filing.clean
    counted = text_memo.lru(100)(lambda text: cleaned.append(text) or real(text))
    monkeypatch.setattr(shelves, "_clean", counted)
    client.get("/tidy/shelves")
    assert len(cleaned) == 6
    _save(client, "Copper kettle harbour lantern orchard violin meadow, sample 7.")
    client.get("/tidy/shelves")
    assert len(cleaned) == 7


def test_a_tag_the_person_gave_is_the_first_evidence_for_a_shelf(client):
    """Audit 2026-12-22 (a1): seven notes tagged #reading were filed under Money for "stocks"."""
    saved = [
        _save(client, "Thinking in Systems: stocks and flows, a stock changes slowly", tags=["reading"]),
        _save(client, "Notes on feedback loops: a balancing loop steers at a goal", tags=["reading"]),
        _save(client, "Planted garlic in bed 2 and broad beans in bed 3", tags=["garden"]),
        _save(client, "Netting over the south wall before the frost", tags=["garden"]),
        _save(client, "Harbor standup: Maya is stuck on the ferry rate limits", tags=["work", "harbor"]),
        _save(client, "Harbor will use the cheaper of the two providers", tags=["harbor"]),
    ]
    _body, groups = _groups(client)

    assert _texts(groups["Books"], saved) == {n["content"] for n in saved[0:2]}
    assert _texts(groups["Garden"], saved) == {n["content"] for n in saved[2:4]}
    assert _texts(groups["Harbor"], saved) == {n["content"] for n in saved[4:6]}
    assert set(groups) == {"Books", "Garden", "Harbor"}
    assert groups["Harbor"]["notes"][0]["why"] == "You tagged it #harbor"


def test_a_tag_goes_where_its_filed_notes_already_are(client):
    for text in ("Harbor kickoff with the ferry people", "Harbor invoice sent"):
        _save(client, text, tags=["harbor"], category="Clients")
    new = _save(client, "Seat picker drops the second passenger", tags=["harbor"])
    _body, groups = _groups(client)

    assert set(groups) == {"Clients"} and groups["Clients"]["existing"]
    assert [n["id"] for n in groups["Clients"]["notes"]] == [new["id"]]


def test_a_tag_for_what_a_note_is_for_makes_no_shelf(client):
    for text in ("Properly cold outside today", "The spare room was tight for space"):
        _save(client, text, tags=["todo", "important"])
    groups = client.get("/tidy/shelves").json()["groups"]
    assert groups == []


def test_one_stray_subject_does_not_name_a_series(client):
    """"App idea: a shared shopping list" put two unrelated app ideas under Errands."""
    for text in (
        "App idea: a shared shopping list that sorts itself by aisle",
        "App idea: birdsong recorder that names the bird",
        "App idea: a kettle timer that learns how you take it",
    ):
        _save(client, text)
    _body, groups = _groups(client)
    assert "Errands" not in groups


def test_triage_of_a_ticket_queue_is_not_health(client):
    for text in ("Support backlog triage: close tickets older than 90 days", "Support rota for January: Priya week one"):
        _save(client, text)
    _body, groups = _groups(client)
    assert "Health & fitness" not in groups
