"""The owner, 2026-12-13: "can I see more statistics? can there be a button
for it? also hyperlinked note hover popups in the chat dont have an icon like
other objects in the top left". Three things, read from the screenshots:

1. A chart of the notebook's counts in Chat ("Notes per week") gets a door to
   the Statistics page, the one surface that holds them all; and "more
   statistics", "show my stats" are the overview with its Statistics panel,
   model on and off (CHAT_PLAN decision 75).
2. A note link's peek has its kind's tile, as every other kind's does, and its
   title is the note's title (or first line), never title and body run together.
3. "You made one document today" beside a peek saying "4 days ago": a document
   that came from the other computer was stamped made on arrival while its
   edit kept the other computer's time. It keeps its own made day now, the
   peek says which date it reads, and "nothing written today" names what was
   made instead.

Source text for the front end (pytest cannot lay a card out; the sweep in
the report measured it); the rest asks the route and the sync with a fixed clock."""

from __future__ import annotations

import json
from datetime import datetime, timezone

import pytest
from sqlalchemy import select

from tessellate.ai import tools
from tessellate.core.database import Document
from tessellate.entry import manager
from tests._app_js import frontend_text
from tests._clock import pin_clock


def _stream(client, question):
    events = []
    with client.stream("POST", "/chat/stream", json={"question": question}) as response:
        for line in response.iter_lines():
            if line.strip():
                events.append(json.loads(line))
    return events


def _seed(session):
    for text, tags in (("Boiler pressure is low", ["home"]), ("Gym plan for the week", ["health"])):
        tools.execute_tool(session, "create_note", {"content": text, "tags": tags})
    session.commit()


STATS_ASKS = ["more statistics", "show my stats", "statistics", "can I see more statistics", "show me more stats", "show my statistics"]


@pytest.mark.parametrize("running", [False, True])
@pytest.mark.parametrize("question", STATS_ASKS)
def test_a_statistics_ask_is_the_overview_with_the_statistics_panel(ai_client, fake_ollama, session, question, running):
    fake_ollama.running = running
    _seed(session)
    events = _stream(ai_client, question)
    assert [e for e in events if e["type"] == "panel"] == [{"type": "panel", "panel": "statistics"}], question
    assert not [e for e in events if e["type"] == "tool"], question  # never a find for the word "stats"
    if not running:
        text = "".join(e.get("delta", "") for e in events if e["type"] == "answer")
        assert text.startswith("You have 2 notes"), text


@pytest.mark.parametrize("question", ["statistics lecture notes", "find my stats exam", "when is the stats exam"])
def test_a_note_about_statistics_is_still_a_question_about_notes(question):
    #: The recogniser moved to recognise_questions (the composer's import boundary); the rule is unchanged.
    from tessellate.ai import recognise_questions

    assert not recognise_questions.stats_is_subject(question)


def test_a_notebook_chart_in_chat_carries_a_door_to_statistics():
    js = frontend_text("ask-chart.js")
    draw = js[js.index("function drawAskChart"):js.index("const askChartMid")]
    assert "chart.statsDoor" in draw and "openStatistics()" in draw and '"ph:chart-bar Statistics"' in draw
    in_chat = js[js.index("drawAskChart.inChat ="):]
    assert "statsDoor: true" in in_chat[:400]
    #: The Ask box's chart is the notebook's counts too.
    ask = js[js.index("async function renderAskChart"):js.index("function drawAskChart")]
    assert "statsDoor: true" in ask
    #: The "Notes per week" strip (the owner's screenshot) and never inside Statistics itself.
    kit = frontend_text("reply-kit.js")
    timeline = kit[kit.index("function replyTimelinePanel"):]
    assert "statsDoor: true" in timeline[:900]
    assert "statsDoor" not in frontend_text("statistics.js")


def test_a_note_peek_has_its_tile_and_the_title_alone():
    js = frontend_text("citation-peek.js")
    peek = js[js.index("function openCitationPeek"):js.index("const evidence = evidenceBlock")]
    #: The note's title, or its first line; `noteLabel` of the whole content ran title into body.
    assert "noteNamePlain(content" in peek and "noteLabel({ content }" not in peek
    assert "entry?.title" in peek
    kinds = js[js.index("const KIND_PEEK"):js.index("const PROSE_TYPES")]
    for kind in ("note", "board", "map", "document", "diagram", "code", "image", "file", "recording"):
        assert f'"{kind}"' in kinds, kind
    #: A note peek without a citation number shows the note's tile.
    assert "KIND_PEEK.note" in peek
    #: The attached-file peek is the same card: its kind's tile too.
    attach = frontend_text("attachment-peek.js")
    assert "openCitationPeek.kinds" in attach and "glyph" in attach


def test_a_document_peek_says_which_date_it_reads(client, session):
    made = Document(title="windows-playtest", content="Playtest notes", file_type="md",
                    created_at=datetime(2026, 12, 9, 9, 0), updated_at=datetime(2026, 12, 13, 8, 0))
    session.add(made)
    session.commit()
    got = client.get(f"/documents/{made.id}").json()
    assert got["created_at"].startswith("2026-12-09") and got["updated_at"].startswith("2026-12-13")
    js = frontend_text("citation-peek.js")
    #: Moved: a document's read is its own function, which `kindPeekSource` hands `docs` addresses to.
    source = js[js.index("async function documentPeekSource"):js.index("async function kindPeekSource")]
    assert "made: doc?.created_at" in source and "edited: doc?.updated_at" in source
    assert 'if (path === "docs") return documentPeekSource(id, label);' in js
    peek = js[js.index("function citationPeekFacts"):js.index("function linkPeek")]
    assert "`made ${" in js and "`edited ${" in js and "citationPeekWhen(" in peek


def test_a_document_from_the_other_computer_keeps_the_day_it_was_made(app_state, tmp_path, monkeypatch):
    from tessellate.core import vault
    from tessellate.entry import sync_pull
    from tests.test_sync_segments import Link, Notebook

    a, b = Notebook(tmp_path, "a"), Notebook(tmp_path, "b")
    monkeypatch.setattr(sync_pull, "_transport", lambda: Link(a))
    try:
        doc = Document(title="windows-playtest", content="Playtest notes",
                       created_at=datetime(2026, 12, 9, 9, 0), updated_at=datetime(2026, 12, 9, 9, 30))
        a.session.add(doc)
        a.session.commit()
        assert sync_pull.pull(b.session, b.dir)["error"] == ""
        b.session.expire_all()
        [copy] = b.session.scalars(select(Document)).all()
        #: The columns read back as aware UTC.
        assert copy.created_at == datetime(2026, 12, 9, 9, 0, tzinfo=timezone.utc)
        assert copy.updated_at == datetime(2026, 12, 9, 9, 30, tzinfo=timezone.utc)
    finally:
        for book in (a, b):
            book.session.close()
        vault.close()


def _ask(client, question):
    body = {"question": question, "history": [], "answer_from": "notes", "use_tools": False}
    with client.stream("POST", "/chat/stream", json=body) as response:
        return "".join(e.get("delta", "") for line in response.iter_lines() if line.strip()
                       and (e := json.loads(line))["type"] == "answer")


def test_nothing_written_today_names_the_document_made_today(client, session, monkeypatch):
    pin_clock(monkeypatch, datetime(2026, 12, 13, 10, 0, tzinfo=timezone.utc))
    manager.create_entry(session, "Uni is done!! :D\nJust finished my final assignment.", "Life", []).created_at = datetime(2026, 11, 11, 9, 0)
    doc = Document(title="windows-playtest", content="Playtest notes", file_type="md",
                   created_at=datetime(2026, 12, 13, 8, 0), updated_at=datetime(2026, 12, 13, 8, 0))
    session.add(doc)
    session.commit()
    text = _ask(client, "what did I write today")
    #: Both said at once: no notes that day, and the document that was.
    assert "no notes today" in text, text
    assert f"[**windows-playtest**](#/docs/{doc.id})" in text and "one document" in text, text
    #: The activity recap says the same day for the same document.
    recap = _ask(client, "what did I do today")
    assert "windows-playtest" in recap and "made" in recap.lower(), recap


def test_a_document_edited_today_but_made_before_is_said_as_edited(client, session, monkeypatch):
    pin_clock(monkeypatch, datetime(2026, 12, 13, 10, 0, tzinfo=timezone.utc))
    manager.create_entry(session, "Uni is done!! :D", "Life", []).created_at = datetime(2026, 11, 11, 9, 0)
    session.add(Document(title="windows-playtest", content="Playtest notes", file_type="md",
                         created_at=datetime(2026, 12, 9, 8, 0), updated_at=datetime(2026, 12, 13, 8, 0)))
    session.commit()
    text = _ask(client, "what did I write today")
    assert "edited one document" in text and "made" not in text, text
