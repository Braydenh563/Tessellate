"""Filing offers one record, not a category alone (L-general-604).

The deep audit (notes, N-10) measured filing with no model: a title-less note
kept `title null`, a near-duplicate of note 1 got `links []`, and the tags
offered were only topic-pack names, never "golf" for a golf note. Filing now
keeps, beside the category and the tag suggestions, a title for a title-less
note and the notes it is most like with a link type, each taken or dismissed
on the card (`filing_offer`).
"""

from __future__ import annotations

import json

from tessellate.core.database import Entry
from tessellate.entry import filing_offer

SEEDS = (
    "Pasta bake recipe with cheese and tomato",
    "Weekly budget: rent, food, bills",
    "Morning run 5k in the park, legs sore",
    "Read chapter 3 of the history book about Rome",
    "Guitar practice: chords G C D",
    "Dentist appointment Tuesday",
)
GOLF = (
    "Golf lesson today. Worked on my golf swing with the driver; the golf pro said keep the club face "
    "square. Putting drills on the green after."
)
GOLF_AGAIN = "Golf lesson again: golf swing with the driver, club face square, putting drills on the green."


def _notebook(client) -> None:
    for text in SEEDS:
        client.post("/entries", json={"content": text})


def _offer(note: dict) -> dict:
    """The reply leaves `filing_offer` out when it offers nothing."""
    return note.get("filing_offer") or {"title": "", "links": []}


def _settled(client, entry_id: int) -> dict:
    from tests.test_background_filing import _wait_settled

    _wait_settled(client, entry_id)
    return client.get(f"/entries/{entry_id}").json()


def test_a_golf_note_is_offered_golf_from_its_own_words(client):
    _notebook(client)
    made = client.post("/entries", json={"content": GOLF}).json()
    note = _settled(client, made["id"])
    assert "golf" in note["suggested_tags"], note["suggested_tags"]
    assert 1 <= len(note["suggested_tags"]) <= 3


def test_a_title_less_note_is_offered_a_title_from_its_first_sentence(client):
    _notebook(client)
    made = client.post("/entries", json={"content": GOLF}).json()
    note = _settled(client, made["id"])
    assert note["title"] is None
    assert _offer(note)["title"] == "Golf lesson today"


def test_a_note_with_a_title_or_a_one_liner_is_offered_none(client):
    titled = client.post("/entries", json={"content": "# Golf\n\n" + GOLF}).json()
    short = client.post("/entries", json={"content": "Dentist appointment Tuesday"}).json()
    for made in (titled, short):
        assert _offer(_settled(client, made["id"]))["title"] == ""


def test_a_near_duplicate_is_offered_the_first_note_with_a_link_type(client):
    _notebook(client)
    first = client.post("/entries", json={"content": GOLF}).json()
    _settled(client, first["id"])
    again = client.post("/entries", json={"content": GOLF_AGAIN}).json()
    links = _offer(_settled(client, again["id"]))["links"]
    assert [link["id"] for link in links][:1] == [first["id"]], links
    top = links[0]
    assert top["type"] == "related" and top["type_label"] == "Related"
    assert top["name"] == "Golf lesson today" and "golf" in top["why"].lower()


def test_a_follow_up_is_offered_as_continuing_the_note(client):
    _notebook(client)
    first = client.post("/entries", json={"content": GOLF}).json()
    _settled(client, first["id"])
    later = client.post(
        "/entries", json={"content": "Follow-up to the golf lesson: golf swing with the driver felt better, putting drills on the green."}
    ).json()
    links = _offer(_settled(client, later["id"]))["links"]
    assert links and links[0]["id"] == first["id"] and links[0]["type"] == "continues", links


def test_taking_the_title_writes_it_as_the_notes_heading(client):
    _notebook(client)
    made = client.post("/entries", json={"content": GOLF}).json()
    _settled(client, made["id"])
    after = client.post(f"/entries/{made['id']}/filing-offer", json={"take_title": True}).json()
    assert after["title"] == "Golf lesson today"
    assert after["content"].startswith("# Golf lesson today\n\n" + GOLF[:20])
    assert _offer(after)["title"] == ""


def test_taking_a_link_makes_it_with_its_type_and_dismissing_one_keeps_it_gone(client, session):
    _notebook(client)
    first = client.post("/entries", json={"content": GOLF}).json()
    _settled(client, first["id"])
    again = client.post("/entries", json={"content": GOLF_AGAIN}).json()
    _settled(client, again["id"])
    after = client.post(f"/entries/{again['id']}/filing-offer", json={"take_link": first["id"]}).json()
    made = [link for link in after["links"] if first["id"] in (link.get("id"), link.get("target_id"), link.get("entry_id"))]
    assert made and made[0]["link_type"] == "related", after["links"]
    assert first["id"] not in [link["id"] for link in _offer(after)["links"]]
    third = client.post("/entries", json={"content": GOLF_AGAIN + " Same again."}).json()
    offered = _offer(_settled(client, third["id"]))
    gone = offered["links"][0]["id"]
    dropped = client.post(f"/entries/{third['id']}/filing-offer", json={"drop_link": gone}).json()
    assert gone not in [link["id"] for link in _offer(dropped)["links"]]
    session.expire_all()
    kept = json.loads(session.get(Entry, third["id"]).filing_offer or "{}")
    assert gone in kept.get("dropped", []), kept


def test_a_note_already_linked_is_offered_the_others_not_the_one_it_links(client, session):
    """`links_for_entry` gives (link, other) pairs; reading them as links raised
    for every note that already had one, so it was never offered anything."""
    _notebook(client)
    first = client.post("/entries", json={"content": GOLF}).json()
    _settled(client, first["id"])
    second = client.post("/entries", json={"content": GOLF_AGAIN}).json()
    _settled(client, second["id"])
    client.post(f"/entries/{second['id']}/filing-offer", json={"take_link": first["id"]})
    session.expire_all()
    entry = session.get(Entry, second["id"])
    offered = [link["id"] for link in filing_offer.related(session, entry, entry.content)]
    assert first["id"] not in offered, offered


def test_dismissing_the_title_keeps_the_note_as_it_was(client):
    _notebook(client)
    made = client.post("/entries", json={"content": GOLF}).json()
    _settled(client, made["id"])
    after = client.post(f"/entries/{made['id']}/filing-offer", json={"drop_title": True}).json()
    assert after["content"] == GOLF and _offer(after)["title"] == ""


def test_a_link_offer_to_a_note_since_binned_is_not_shown(client):
    _notebook(client)
    first = client.post("/entries", json={"content": GOLF}).json()
    _settled(client, first["id"])
    again = client.post("/entries", json={"content": GOLF_AGAIN}).json()
    _settled(client, again["id"])
    client.delete(f"/entries/{first['id']}")
    links = _offer(client.get(f"/entries/{again['id']}").json())["links"]
    assert first["id"] not in [link["id"] for link in links]


def test_the_model_titles_a_note_it_filed(session, monkeypatch):
    from tessellate.ai import drafter

    entry = Entry(content=GOLF)
    session.add(entry)
    session.flush()
    monkeypatch.setattr(drafter, "suggest_title", lambda text, mm, ollama: "Golf swing lesson")
    offer = filing_offer.derive(session, entry, "llm")
    assert offer["title"] == "Golf swing lesson"
    monkeypatch.setattr(drafter, "suggest_title", lambda text, mm, ollama: "")
    assert filing_offer.derive(session, entry, "llm")["title"] == "Golf lesson today"


def test_a_private_note_gets_no_offer(session):
    entry = Entry(content=GOLF, is_private=True)
    session.add(entry)
    session.flush()
    assert filing_offer.derive(session, entry, None) is None


def test_a_long_first_sentence_gives_its_clause_and_never_ends_on_a_small_word():
    assert filing_offer.own_title(
        "Bought new golf balls at the shop today, and some tees for the weekend round with Sam."
    ) == "Bought new golf balls at the shop today"
    assert filing_offer.own_title(
        "Thinking about how the quarterly planning cycle at the office keeps slipping every single time we try"
    ) == "Thinking about how the quarterly planning"


def test_a_note_of_one_sentence_is_its_own_title():
    assert filing_offer.own_title("Read chapter 3 of the history book about Rome and Carthage.") == ""



def test_undoing_a_taken_title_or_link_puts_the_note_back_and_offers_it_again(client):
    _notebook(client)
    first = client.post("/entries", json={"content": GOLF}).json()
    _settled(client, first["id"])
    again = client.post("/entries", json={"content": GOLF_AGAIN}).json()
    before = _settled(client, again["id"])
    path = f"/entries/{again['id']}/filing-offer"
    client.post(path, json={"take_title": True})
    undone = client.post(path, json={"restore_title": True, "unlink": True}).json()
    assert undone["content"] == before["content"]
    assert _offer(undone)["title"] == "Golf lesson again"
    taken = client.post(path, json={"take_link": first["id"]}).json()
    made = lambda note: [link for link in note.get("links", []) if first["id"] in (link.get("id"), link.get("target_id"), link.get("entry_id"))]  # noqa: E731
    assert made(taken), taken["links"]
    undone = client.post(path, json={"restore_link": first["id"], "unlink": True}).json()
    assert not made(undone), undone.get("links")
    assert first["id"] in [link["id"] for link in _offer(undone)["links"]]


def test_undoing_a_dismissal_offers_it_again(client):
    _notebook(client)
    first = client.post("/entries", json={"content": GOLF}).json()
    _settled(client, first["id"])
    again = client.post("/entries", json={"content": GOLF_AGAIN}).json()
    _settled(client, again["id"])
    path = f"/entries/{again['id']}/filing-offer"
    client.post(path, json={"drop_title": True, "drop_link": first["id"]})
    back = client.post(path, json={"restore_title": True, "restore_link": first["id"]}).json()
    assert _offer(back)["title"] == "Golf lesson again"
    assert first["id"] in [link["id"] for link in _offer(back)["links"]]
