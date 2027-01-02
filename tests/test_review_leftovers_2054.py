"""L-chat-2054: Add to review in a note's menu and a Cards due dashboard widget, over the existing /review routes."""

from __future__ import annotations

from tessellate.entry import manager
from tests._app_js import frontend_text

NOTE = "# Capitals\n\nQ: What is the capital of France?\nA: Paris\n\nQ: What is the capital of Italy?\nA: Rome\n"


def test_a_notes_cards_join_the_queue_once_and_the_summary_counts_them(client, session):
    note = manager.create_entry(session, NOTE)
    session.commit()
    first = client.post("/review/notes", json={"note_ids": [note.id]}).json()
    assert first["added"] == 2 and len(first["card_ids"]) == 2
    again = client.post("/review/notes", json={"note_ids": [note.id]}).json()
    assert again["added"] == 0
    assert client.get("/review/summary").json() == {"due": 2, "total": 2}
    client.post("/review/drop", json={"card_ids": first["card_ids"]})
    assert client.get("/review/summary").json() == {"due": 0, "total": 0}


def test_the_note_menu_offers_add_to_review_with_undo():
    menu = frontend_text("entry-menu.js")
    assert 'label: "ph:cards Add to review"' in menu
    body = menu.split("async function addToReview", 1)[1].split("\n  }\n", 1)[0]
    assert "/review/notes" in body and "pushUndo(" in body and "/review/drop" in body


def test_the_dashboard_has_an_opt_in_cards_due_widget_that_opens_the_review():
    dash = frontend_text("dashboard.js")
    assert '"cards"' in dash.split("const DASH_OPT_IN", 1)[1].split("\n", 1)[0]
    cards = frontend_text("dashboard-cards.js")
    body = cards.split("DASH_WIDGETS.cards.render", 1)[1].split("\n};", 1)[0]
    assert "dashFigures()" in body and "cards_due" in body and "ensureModule.review()" in body
