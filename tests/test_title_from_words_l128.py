"""'Title from its words' only fills a gap, and takes the note's own first sentence (L-general-128).

With no model the menu offered it on a note that had a title, and the route
wrote a line of the body over the heading the person had typed. `title_for`
also skipped the note's opening line when it stood alone above a blank line
(the reader takes that line as the note's name), so a two-paragraph note was
titled with its last line.
"""

from __future__ import annotations

from tests._app_js import frontend_text

from tessellate.ai import composer_voice
from tessellate.entry import manager


def test_the_title_is_the_first_sentence_not_the_last_line():
    assert composer_voice.title_for("first body sentence about violins.\n\nlast line here") == "First body sentence about violins"
    assert composer_voice.title_for("first body sentence about violins.") == "First body sentence about violins"
    assert composer_voice.title_for("# Typed title\n\nbody words here") == ""


def test_a_note_with_a_title_is_not_retitled_from_its_words(client, session):
    entry = manager.create_entry(session, "# My own title\n\nA body sentence that the old route wrote over it.")
    session.commit()
    before = entry.content
    reply = client.post(f"/entries/{entry.id}/generate-title")
    assert reply.status_code == 409, reply.text
    assert "title already" in reply.json()["detail"]
    session.refresh(entry)
    assert entry.content == before


def test_a_note_without_one_gets_its_first_sentence(client, session):
    entry = manager.create_entry(session, "first body sentence about violins.\n\nlast line here")
    session.commit()
    reply = client.post(f"/entries/{entry.id}/generate-title")
    assert reply.status_code == 200, reply.text
    assert reply.json()["title"] == "First body sentence about violins"


def test_a_note_of_one_line_is_not_given_itself_as_a_title(client, session):
    """Audit 2026-12-22 (a1): the card then said the same sentence twice."""
    entry = manager.create_entry(session, "Audit note alpha: buy stamps on Friday")
    session.commit()
    reply = client.post(f"/entries/{entry.id}/generate-title")
    assert reply.status_code == 422 and "only repeat it" in reply.json()["detail"]
    session.refresh(entry)
    assert entry.content == "Audit note alpha: buy stamps on Friday"


def test_a_title_from_its_words_stops_where_a_clause_does(client, session):
    entry = manager.create_entry(session, "Tax: self assessment is due 31 January, download the P60 and the interest certificates.")
    session.commit()
    made = client.post(f"/entries/{entry.id}/generate-title").json()
    assert made["title"] == "Tax: self assessment is due 31 January"


def test_the_menu_does_not_offer_it_on_a_titled_note():
    menus = frontend_text("entry-menu.js")
    assert "...(off && entry.title ? [] : [{" in menus
