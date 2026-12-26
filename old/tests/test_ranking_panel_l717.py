"""A ranked count draws as cards, and its leader's notes are Matching records (L-chat-717)."""

from __future__ import annotations

import json
from pathlib import Path

from tessellate.ai import tools
from tests._app_js import frontend_text

ROOT = Path(__file__).resolve().parents[1]


def _events(client, question):
    out = []
    with client.stream("POST", "/chat/stream", json={"question": question}) as response:
        for line in response.iter_lines():
            if line.strip():
                out.append(json.loads(line))
    return out


def _seed(session):
    for text, tags in (("Boiler pressure is low", ["home"]), ("Fix the gate", ["home"]), ("Gym plan", ["health"])):
        tools.execute_tool(session, "create_note", {"content": text, "tags": tags})
    session.commit()


def test_most_used_tags_carry_a_ranking_panel_not_a_bar_chart(ai_client, fake_ollama, session):
    fake_ollama.running = False
    _seed(session)
    events = _events(ai_client, "what are my most common tags")
    panels = [e for e in events if e.get("type") == "panel" and e.get("panel") == "ranking"]
    assert len(panels) == 1
    rows = panels[0]["rows"]
    assert rows[0]["label"] == "home" and rows[0]["count"] == 2 and 0.6 < rows[0]["share"] < 0.7
    assert rows[0]["newest"]
    assert not [e for e in events if e.get("type") == "chart"]


def test_the_leaders_notes_are_matching_records(ai_client, fake_ollama, session):
    fake_ollama.running = False
    _seed(session)
    metas = [e for e in _events(ai_client, "what are my most common tags") if e.get("type") == "meta"]
    rows = [r for m in metas for r in m.get("raw_results") or []]
    assert {r.get("id") for r in rows}  # not "No matching records"


def test_the_frontend_draws_the_panel_as_buttons_that_open_the_notes():
    js = frontend_text("js/reply-ranking.js")
    assert "ranking: rankingPanel" in js
    body = js[js.index("function rankingPanel") :][:2500]
    assert 'document.createElement("button")' in body and "filterNotesByTag" in body and "showCategoryNotes" in body
    assert "style=" not in body


def test_the_words_give_each_count_and_say_how_many_the_cards_hold_beyond_them():
    """"How many notes per category" is answered in the words too, not only on the cards."""
    from tessellate.ai import stats_ranked

    assert stats_ranked.each([("Uni", 3), ("Hobbies", 2), ("Personal", 2)]) == "Uni (3), Hobbies (2) and Personal (2), 7 in all"
    assert stats_ranked.each([("Uni", 3)]) == "Uni (3)"
    many = stats_ranked.each([(f"C{i}", 1) for i in range(11)])
    assert many.endswith("C7 (1) and 3 more, 11 in all") and "C8" not in many
