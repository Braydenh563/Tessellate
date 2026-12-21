"""L-chat-389 to 392: acts on boards, exports, settings and study, run in Chat, the
popup and Ask alike. Each act reads from a sentence, waits for Confirm, and its
Undo puts the notebook back. Fixed clock throughout."""

from __future__ import annotations

from datetime import datetime

import pytest

from tessellate.ai import acts, app_acts, commands
from tessellate.core import deps
from tessellate.core.database import Document, Entry
from tessellate.entry import manager
from tests._clock import pin_clock

NOW = datetime(2026, 11, 20, 12, 0)


@pytest.fixture(autouse=True)
def _suite_clock(monkeypatch):
    pin_clock(monkeypatch, NOW)


def _board(client, name: str, kind: str = "board") -> int:
    made = client.post("/whiteboard/boards", json={"name": name, "type": kind})
    assert made.status_code == 201, made.text
    return made.json()["id"]


def _confirm(session, said: str) -> tuple[dict, dict]:
    parsed = acts.parse(said, NOW)
    assert parsed is not None, said
    planned = acts.preview(session, parsed)
    assert planned.get("card"), (said, planned)
    return planned, commands.run(session, planned["card"]["steps"])


@pytest.mark.parametrize(
    ("said", "intent"),
    [
        ("rename the Kitchen plan board to Kitchen renovation", "board_rename"),
        ("duplicate the Harbor roadmap board", "board_copy"),
        ("clone the Garden mind map", "board_copy"),
        ("export the Harbor launch plan as markdown", "note_export"),
        ("download the boiler note", "note_export"),
        ("delete the Deploy pipeline diagram", "delete_document"),
        ("make a mind map called Garden layout", "make_map"),
        ("schedule a study session for Saturday at 2pm", "reminder"),
        ("turn off the companion", "set_setting"),
        ("make the text bigger", "set_setting"),
        ("change my persona to Coach", "set_setting"),
        ("change my persona to Coch", "set_setting"),
        ("use the Coach persona from now on", "set_setting"),
        ("turn off spell check", "set_setting"),
        ("turn off the night run", "set_setting"),
        ("review my flashcards", "study_open"),
        ("add example notes", "seed_examples"),
        ("try the sample notebook", "seed_examples"),
    ],
)
def test_the_sentence_is_read_as_the_act(said, intent):
    parsed = acts.parse(said, NOW)
    assert parsed and parsed["intent"] == intent, parsed


@pytest.mark.parametrize(
    "said",
    ["rename the note on the board to Plan", "how do I rename a board", "turn off the light", "schedule is full today", "what is a mind map called"],
)
def test_other_sentences_are_not_taken(said):
    parsed = acts.parse(said, NOW)
    assert not parsed or parsed["intent"] not in app_acts.INTENTS, parsed


def test_a_board_rename_waits_for_confirm_and_undo_puts_the_name_back(client, session):
    board = _board(client, "Kitchen plan")
    planned = acts.preview(session, acts.parse("rename the Kitchen plan board to Kitchen renovation", NOW))
    assert "Kitchen renovation" in planned["card"]["label"]
    session.expire_all()
    assert "Kitchen plan" in session.get(Entry, board).content  # nothing changed yet
    done = commands.run(session, planned["card"]["steps"])
    session.expire_all()
    assert session.get(Entry, board).content.startswith("# Kitchen renovation")
    commands.run(session, [{"name": s["name"], "arguments": s["arguments"]} for s in done["undo"]])
    session.expire_all()
    assert session.get(Entry, board).content.startswith("# Kitchen plan")


def test_a_board_copy_is_made_and_undo_bins_it(client, session):
    _board(client, "Harbor roadmap")
    before = {e.id for e in session.query(Entry).filter(Entry.deleted_at.is_(None))}
    _planned, done = _confirm(session, "duplicate the Harbor roadmap board")
    session.expire_all()
    made = {e.id for e in session.query(Entry).filter(Entry.deleted_at.is_(None))} - before
    assert len(made) == 1
    assert "(copy)" in session.get(Entry, next(iter(made))).content
    commands.run(session, [{"name": s["name"], "arguments": s["arguments"]} for s in done["undo"]])
    session.expire_all()
    assert {e.id for e in session.query(Entry).filter(Entry.deleted_at.is_(None))} == before


def test_a_board_that_is_not_there_is_said_so(client, session):
    planned = acts.preview(session, acts.parse("rename the Nowhere board to Somewhere", NOW))
    assert "card" not in planned and "Nowhere" in planned["line"]


def test_an_export_names_the_note_and_opens_its_download(client, session):
    note = manager.create_entry(session, "# Harbor launch plan\n\nShip on 14 December.")
    session.commit()
    planned, done = _confirm(session, "export the Harbor launch plan as markdown")
    assert "Harbor launch plan" in planned["card"]["label"] and "markdown" in planned["card"]["label"]
    assert done["ok"] and done["open"] == {"kind": "export", "id": note.id, "path": f"/entries/{note.id}/export.md"}
    assert done["undo"] == []


def test_an_export_of_something_unknown_is_said(client, session):
    planned = acts.preview(session, acts.parse("export the Missing note as markdown", NOW))
    assert "card" not in planned and "Missing" in planned["line"]


def test_a_diagram_is_binned_by_its_name(client, session):
    session.add(Document(title="Deploy pipeline", content="flowchart LR\n  a --> b", file_type="mmd"))
    session.commit()
    planned = acts.preview(session, acts.parse("delete the Deploy pipeline diagram", NOW))
    assert "Deploy pipeline" in planned["card"]["label"] and planned["card"]["steps"][0]["name"] == "delete_document"


def test_a_study_session_is_a_reminder_with_its_words(session):
    parsed = acts.parse("schedule a study session for Saturday at 2pm", NOW)
    assert parsed["intent"] == "reminder" and "study session" in parsed["text"] and parsed["time_given"]


@pytest.mark.parametrize(
    ("said", "key", "value", "word", "start"),
    [
        ("turn off spell check", "spelling_variant", "off", "spell check", "auto"),
        ("turn on spell check", "spelling_variant", "auto", "spell check", "off"),
        ("turn on the night run", "autonomous_tasks_enabled", True, "night run", False),
        ("turn off grammar check", "grammar_check", False, "grammar check", True),
        ("turn on the desktop companion", "desktop_companion", True, "desktop companion", False),
        ("change my persona to Coch", "active_persona", "Coach", "Coach", "Atlas"),
    ],
)
def test_a_server_setting_changes_on_confirm_and_undo_restores_it(session, said, key, value, word, start):
    config = deps.get_config()
    config.set_preference(key, start)
    config.set_preference("autonomous_tasks_enabled", False)
    config.set_preference("desktop_companion", False)
    config.set_preference("grammar_check", True)
    before = config.get_preference(key, None)
    planned = acts.preview(session, acts.parse(said, NOW))
    assert word.lower() in planned["card"]["label"].lower()
    assert config.get_preference(key, None) == before  # the card changed nothing
    done = commands.run(session, planned["card"]["steps"])
    assert done["ok"] and config.get_preference(key, None) == value
    commands.run(session, [{"name": s["name"], "arguments": s["arguments"]} for s in done["undo"]])
    assert config.get_preference(key, None) == before


def test_a_page_setting_is_acknowledged_for_the_page_to_apply(session):
    planned = acts.preview(session, acts.parse("turn off the companion", NOW))
    step = planned["card"]["steps"][0]
    assert step["name"] == "set_setting" and step["arguments"]["store"] == "page" and step["arguments"]["key"] == "avatar-buddy"
    done = commands.run(session, planned["card"]["steps"])
    assert done["ok"] and done["undo"][0]["arguments"]["store"] == "page"
    bigger = acts.preview(session, acts.parse("make the text bigger", NOW))["card"]["steps"][0]["arguments"]
    assert bigger["key"] == "fontsize" and bigger["value"] == "+1"


def test_a_persona_that_does_not_exist_lists_the_ones_that_do(session):
    planned = acts.preview(session, acts.parse("change my persona to Zzzzqx", NOW))
    assert "card" not in planned and "Coach" in planned["line"]


def test_every_new_act_waits_for_confirm():
    for intent in app_acts.INTENTS:
        assert acts.ACTS[intent].confirm, intent


def test_study_phrasings_are_restated_for_the_quiz_reader():
    from tessellate.ai import study_say

    assert study_say.restate("make flashcards from my stats tag") == "make flashcards from my stats notes"
    assert study_say.restate("make a quiz from the Kyoto ideas note") == "quiz me on the Kyoto ideas note"
    assert study_say.restate("quiz me on my stats notes") == "quiz me on my stats notes"
    assert study_say.restate("what is a tag") == "what is a tag"


def test_ask_runs_an_act_in_place_with_its_card(client, session):
    _board(client, "Kitchen plan")
    with client.stream("POST", "/chat/stream", json={"question": "rename the Kitchen plan board to Kitchen renovation", "history": [], "use_tools": False, "notes_only": True}) as response:
        import json

        events = [json.loads(line) for line in response.iter_lines() if line.strip()]
    cards = [e for e in events if e.get("type") in ("act", "confirm")]
    assert cards and "Kitchen renovation" in json.dumps(cards[0])
    said = "".join(e.get("delta", "") for e in events if e.get("type") == "answer")
    assert "say it in Chat" not in said


def test_ask_still_looks_up_what_is_a_question(client, session):
    manager.create_entry(session, "# Boiler\n\nService in March.")
    session.commit()
    with client.stream("POST", "/chat/stream", json={"question": "when is the boiler service", "history": [], "use_tools": False, "notes_only": True}) as response:
        import json

        events = [json.loads(line) for line in response.iter_lines() if line.strip()]
    assert not [e for e in events if e.get("type") in ("act", "confirm")]


def test_example_notes_are_added_after_confirm_and_undo_bins_them(client, session):
    planned, done = _confirm(session, "add example notes")
    assert "example notes" in planned["card"]["label"].lower()
    session.expire_all()
    live = session.query(Entry).filter(Entry.deleted_at.is_(None)).count()
    assert live == 8 and "Added 8 example notes" in done["label"]
    again = acts.preview(session, acts.parse("add example notes", NOW))
    assert "card" not in again and "already" in again["line"]
    commands.run(session, [{"name": s["name"], "arguments": s["arguments"]} for s in done["undo"]])
    session.expire_all()
    assert session.query(Entry).filter(Entry.deleted_at.is_(None)).count() == 0
