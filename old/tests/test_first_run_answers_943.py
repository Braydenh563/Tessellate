"""A first-run answer is recorded only when a write says it is one (L-world-class-943).

The ask-once questions (check for updates, download search by meaning) were
settled as an answer whenever a general `PUT /preferences` carried one of their
switches: a settings file imported into a fresh notebook, a restored zip, or the
sweep harness writing the default, and the question never came. Now a write
says so (`answered: "update" | "semantic"`), the only writer of `*_choice_made`
besides `POST /update/choice`; the notice's buttons and the Settings switches send it.
"""

from __future__ import annotations

from tests._app_js import frontend_text

FLAGS = ("update_choice_made", "semantic_choice_made")


def _flags(client) -> dict:
    prefs = client.get("/preferences").json()
    return {flag: prefs[flag] for flag in FLAGS}


def test_a_general_write_of_the_switches_answers_nothing(client):
    for body in ({"semantic_auto_install": False}, {"update_check_enabled": False}, {"auto_update_enabled": False}):
        reply = client.put("/preferences", json=body)
        assert reply.status_code == 200, body
    assert _flags(client) == {flag: False for flag in FLAGS}


def test_a_settings_file_imported_into_a_fresh_notebook_answers_nothing(client):
    exported = client.get("/preferences/export").json()
    reply = client.post("/preferences/import", json=exported)
    assert reply.status_code == 200, reply.text
    assert _flags(client) == {flag: False for flag in FLAGS}


def test_an_answer_is_said_and_records_one_question(client):
    reply = client.put("/preferences", json={"semantic_auto_install": False, "answered": "semantic"})
    assert reply.status_code == 200
    assert reply.json()["semantic_choice_made"] is True
    assert _flags(client)["update_choice_made"] is False
    reply = client.put("/preferences", json={"answered": "update"})
    assert reply.json()["update_choice_made"] is True
    refused = client.put("/preferences", json={"answered": "anything"})
    assert refused.status_code == 422


def test_the_notice_and_the_settings_switches_answer_through_the_route():
    notice = frontend_text("semantic-notice.js")
    assert 'answered: "semantic"' in notice
    controls = frontend_text("settings-controls.js")
    for key, question in (
        ("semantic_auto_install", "semantic"),
        ("update_check_enabled", "update"),
        ("auto_update_enabled", "update"),
    ):
        handler = controls.split(f'setPreference("{key}"')[1][:200]
        assert f'firstRunAnswered("{question}")' in handler, key
