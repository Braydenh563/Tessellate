"""Source text: the last test reads chat.js, whose title and chip label render only in a browser (measured on a run
server, see LEDGER L-chat-773). L-chat-773: the empty Chat greets with the persona's own line and one fact from the notebook, its title
names a persona without "your", and its starters come from the person's own tags and are asked in Chat."""

from __future__ import annotations

from tests._app_js import app_js_text


def _save(client, content, **extra):
    response = client.post("/entries", json={"content": content, **extra})
    assert response.status_code == 201
    return response.json()


def test_an_empty_notebook_has_no_fact(client):
    assert client.get("/chat/welcome").json()["fact"] == ""


def test_the_fact_names_the_newest_note(client):
    _save(client, "Golf lesson\nKeep the left arm straight.")
    said = client.get("/chat/welcome").json()
    assert said["fact"] == "Your newest note is “Golf lesson”.", said
    # The fact is pressable: it says which note it opens.
    newest = client.get("/entries").json()
    newest = (newest.get("items") or newest.get("entries") if isinstance(newest, dict) else newest)[0]
    assert said["opens"] == {"kind": "note", "id": newest["id"]}, said
    assert set(said) == {"line", "fact", "opens"}


def test_starters_ask_about_the_persons_own_tags(client):
    _save(client, "Birdie is one under par.", tags=["golf"])
    picks = client.get("/chat/suggestions").json()
    assert "What have I saved about golf?" in picks, picks


def test_the_page_asks_in_chat_and_names_the_persona_plainly():
    js = app_js_text()
    assert "Chat with your ${activePersona}" not in js
    assert "Chat with ${activePersona}" in js
    assert 'fetch("/chat/welcome")' in js or 'apiJson("/chat/welcome")' in js
    assert '"Try in Ask:"' not in js
