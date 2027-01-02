"""Source text: where the notes sit and what the browser keeps are CSS and page state; the rest here is behaviour.

The margin whisper (L-ui-modernisation-8508): the margin reader, on by itself,
says an earlier note only when it bears on the paragraph, and says why."""

from __future__ import annotations

import json
import re
import shutil
import subprocess
from pathlib import Path

import pytest

from tests import _js_scope
from tests._app_js import shared_js

ROOT = Path(__file__).resolve().parents[1]
READER = (ROOT / "frontend" / "js" / "margin-reader.js").read_text(encoding="utf-8")
CSS = (ROOT / "frontend" / "css" / "library-lazy.css").read_text(encoding="utf-8")
needs_node = pytest.mark.skipif(not shutil.which("node"), reason="needs node")

SLUGS = "# Slugs ate half the lettuce\n\nIt was the wet week again. Copper tape around the raised bed, water in the morning."
SOIL = "# Soil test results\n\npH 6.4 for the raised bed, low in potassium. Wood ash in autumn."
PARAGRAPH = "Half the lettuce gone again. Before spring I want the raised bed protected and the soil sorted"


def _note(client, text: str) -> int:
    response = client.post("/entries", json={"content": text, "category": "Home"})
    assert response.status_code == 201, response.text
    return response.json()["id"]


def _read(client, paragraph: str, **more) -> list[dict]:
    response = client.post("/editor/read", json={"paragraph": paragraph, **more})
    assert response.status_code == 200, response.text
    return response.json()["cards"]


def test_two_notes_on_the_same_subject_are_both_whispered(client):
    slugs, soil = _note(client, SLUGS), _note(client, SOIL)
    _note(client, "The bus timetable changes in June.")
    assert {c["source_entry_id"] for c in _read(client, PARAGRAPH)} == {slugs, soil}


def test_a_whisper_says_what_the_note_adds_and_which_words_they_share(client):
    _note(client, SOIL)
    card = _read(client, PARAGRAPH)[0]
    assert card["source_title"] == "Soil test results"
    #: Not the title said again: the sentence under it.
    assert card["source_text"].startswith("pH 6.4 for the raised bed")
    assert "raised" in card["reason"] and "bed" in card["reason"]


@pytest.mark.parametrize("paragraph", [
    "Dinner was nice and the weather was better than expected, so we went for a walk.",
    "I have to send the thing before the end of the month and then get it checked.",
])
def test_everyday_words_in_common_are_not_a_whisper(client, paragraph):
    for place in ("archive", "library", "lab"):
        _note(client, f"The canal lock at the {place} went better than expected.")
        _note(client, f"The passport form at the {place} needs doing before the end of the month.")
    #: "The end of the month" is a day since `timewords` reads it, so its own date card may stand; no note is whispered.
    assert [card for card in _read(client, paragraph) if card["kind"] != "date"] == []


def test_one_shared_word_whispers_only_from_a_title(client):
    titled = _note(client, SLUGS)
    _note(client, "Ordered new boots. The shop also had slugs of brass in a jar.")
    assert [c["source_entry_id"] for c in _read(client, "The slugs are back this year.")] == [titled]


def test_a_long_paragraph_still_finds_the_note_it_is_about(client):
    blight = _note(client, "Tomato blight came in the wet August. Next year keep the leaves dry and grow Crimson Crush.")
    paragraph = (
        "We spent the whole afternoon talking about how the project might go. Nobody agreed on the plan, and the budget came up "
        "again. In the end we said we would try to grow tomatoes against the south wall, though blight is a worry, and that "
        "somebody should measure everything before we order anything."
    )
    assert blight in [c.get("source_entry_id") for c in _read(client, paragraph)]


@pytest.mark.usefixtures("open_vault")
def test_a_private_or_binned_note_is_never_whispered(client):
    private, binned, plain = (_note(client, SLUGS) for _ in range(3))
    done = client.post(f"/entries/{private}/privacy", json={"private": True})
    assert done.status_code == 200
    done = client.delete(f"/entries/{binned}")
    assert done.status_code < 300
    assert [c["source_entry_id"] for c in _read(client, PARAGRAPH)] == [plain]


def test_a_note_the_paragraph_already_links_is_not_whispered(client):
    _note(client, SLUGS)
    soil = _note(client, SOIL)
    assert [c["source_entry_id"] for c in _read(client, PARAGRAPH + ". See [[Slugs ate half the lettuce]].")] == [soil]


@pytest.mark.usefixtures("open_vault")
def test_a_private_note_being_written_is_never_shown_to_a_model(ai_client, fake_ollama):
    _note(ai_client, SLUGS)
    mine = _note(ai_client, "Mine: the raised bed and the lettuce.")
    done = ai_client.post(f"/entries/{mine}/privacy", json={"private": True})
    assert done.status_code == 200
    body = ai_client.post("/editor/read", json={"paragraph": PARAGRAPH, "entry_id": mine, "judge": True}).json()
    assert body["cards"] and body["judged"] is False


def test_a_private_document_being_written_is_never_shown_to_a_model(ai_client, fake_ollama, session):
    from tessellate.core.database import Document

    _note(ai_client, SLUGS)
    mine = ai_client.post("/documents", json={"title": "Mine", "content": "The raised bed."}).json()["id"]
    session.get(Document, mine).is_private = True
    session.commit()
    body = ai_client.post("/editor/read", json={"paragraph": PARAGRAPH, "document_id": mine, "judge": True}).json()
    assert body["cards"] and body["judged"] is False


@pytest.mark.usefixtures("open_vault")
def test_a_private_page_being_written_reaches_no_meaning_model_either(client, monkeypatch):
    from tessellate.ai import margin

    seen = []
    real = margin.read
    monkeypatch.setattr(margin, "read", lambda *a, embeddings=None, **k: seen.append(embeddings) or real(*a, embeddings=embeddings, **k))
    monkeypatch.setattr("tessellate.core.deps.get_embeddings", lambda: "the meaning model")
    mine = _note(client, "Mine: the raised bed and the lettuce.")
    done = client.post(f"/entries/{mine}/privacy", json={"private": True})
    assert done.status_code == 200
    monkeypatch.setattr(margin, "_candidates", lambda *_a: {})
    _read(client, PARAGRAPH)
    _read(client, PARAGRAPH, entry_id=mine)
    assert seen == ["the meaning model", None]


def test_a_date_gone_by_offers_no_reminder(client):
    assert _read(client, "We planted the hedge along the lane last year and it took.") == []
    assert [c["kind"] for c in _read(client, "The hedge man is booked, tomorrow at noon.")] == ["date"]


# --- the page -------------------------------------------------------------------


def _function(name: str) -> str:
    text = _js_scope.unwrapped(READER)
    start = re.search(rf"\n(?:async )?function {name}\(", text).start() + 1
    return text[start : text.index("\n}\n", start) + 2]


def _run(script: str):
    run = subprocess.run([shutil.which("node"), "-e", shared_js() + script], capture_output=True, text=True, timeout=60)
    assert run.returncode == 0, run.stderr
    return json.loads(run.stdout)


@needs_node
def test_what_was_hidden_is_kept_for_that_document_alone_and_capped():
    out = _run(
        """
        const store = {};
        const prefs = { json: (k, d) => store[k] ? JSON.parse(store[k]) : d, setJSON: (k, v) => { store[k] = JSON.stringify(v); } };
        const MARGIN_HIDDEN_KEY = "margin-not-this";
        const marginState = { place: "" };
        const marginDismissed = new Set();
        let currentDoc = { id: 4 };
        const marginNote = () => null;
        """
        + _function("marginLoadPlace")
        + _function("marginSavePlace")
        + """
        marginLoadPlace(); marginDismissed.add(9); marginSavePlace();
        currentDoc = { id: 5 }; marginLoadPlace(); const other = [...marginDismissed];
        for (let id = 100; id < 160; id++) { currentDoc = { id }; marginLoadPlace(); marginDismissed.add(1); marginSavePlace(); }
        currentDoc = { id: 4 }; const places = Object.keys(JSON.parse(store[MARGIN_HIDDEN_KEY])).length;
        store[MARGIN_HIDDEN_KEY] = JSON.stringify({ "document:4": [9] }); marginLoadPlace();
        console.log(JSON.stringify({ other, places, back: [...marginDismissed] }));
        """
    )
    assert out == {"other": [], "places": 40, "back": [9]}


def test_the_whisper_is_on_until_switched_off():
    assert 'applyMarginReader(kept !== "0")' in READER


def test_the_text_never_moves_for_it():
    """A row the text shares is never given to it: out of the flow beside the words, or in the foot's empty room."""
    assert re.search(r"\.doc-margin:not\(\.is-line\) \{\s*position: absolute;", CSS)
    line = re.search(r"\.doc-margin\.is-line \{(.*?)\}", CSS, re.S).group(1)
    assert "flex: 1 1 0" in line and "min-width: 0" in line
    #: Nothing in the file takes the caret but the way back to it and the cite that was pressed.
    assert READER.count("scrollIntoView") == 0


def test_a_key_reaches_it_and_the_key_is_in_the_one_table():
    wiring = (ROOT / "frontend" / "js" / "settings-wiring.js").read_text(encoding="utf-8")
    run = (ROOT / "frontend" / "js" / "shortcut-run.js").read_text(encoding="utf-8")
    assert re.search(r'marginNote: \{ keys: "Alt\+M"', wiring) and "marginGo" in run and "window.marginGo" in READER


def test_the_reader_keeps_to_the_page_it_is_on():
    assert "marginState.note?.surface?.offsetParent" in _function("marginNote"), "a form left open on another tab waits"
    assert "marginClear()" in _function("marginAsk").split("marginLoadPlace")[0], "back from a blank line, the notes come back"
    assert "place !== marginState.place" in _function("marginCard"), "Undo puts it back on the page it was hidden from"
    assert "card.paragraph" in _function("marginRemind"), "a date keeps the words it was read in"


def test_it_turns_off_from_where_it_shows_and_says_the_way_back():
    assert "Turn off the margin reader" in _function("marginRender")
    assert '["Undo", () => marginState.on || marginToggle()]' in _function("marginToggle")
    off = _function("marginAsk").split("reply.off")[1]
    assert "marginClear()" in off.split("return")[0], "switched off in Settings, the notes leave the page"
