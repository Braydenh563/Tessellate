"""Every way to link two notes, led by the one on the asking surface (hub, 2026-12-01).

The owner asked the Guide "How do I link two notes?" on the Graph: the answer
named only typing [[ in a note and its button was Notes. The answer now lists
each way in one line, the asking tab's own first, and on the Graph the button
starts the graph's link gesture.
"""

from __future__ import annotations

from tessellate.ai import help_chat
from tessellate.ai.help_topics_more import TOPIC_META
from tests._app_js import frontend_text

ASKED = "How do I link two notes?"


def _lines(reply: dict) -> list[str]:
    return [line for line in reply["content"].splitlines() if line.strip()]


def test_asked_from_the_graph_the_answer_names_the_graph_way_first() -> None:
    reply = help_chat.offline_answer(ASKED, tab="graph")
    first = _lines(reply)[0]
    assert "Graph" in first and "Link" in first and "Alt" in first
    assert reply["content"].index("Graph") < reply["content"].index("[[")


def test_asked_from_the_graph_the_button_starts_the_graph_link_gesture() -> None:
    reply = help_chat.offline_answer(ASKED, tab="graph")
    assert reply["badges"][0] == {"label": "Start a link", "tab": "graph", "start": "link"}


def test_asked_anywhere_else_it_leads_with_the_editor_and_lists_every_way() -> None:
    for tab in (None, "notes"):
        reply = help_chat.offline_answer(ASKED, tab=tab)
        lines = _lines(reply)
        assert "[[" in lines[0]
        bullets = [line for line in lines if line.startswith("- ")]
        assert len(bullets) == len(TOPIC_META["links"]["ways"]) - 1
        assert reply["badges"][0]["tab"] == "notes"


def test_each_way_is_one_line_in_sentence_case_with_no_em_dash() -> None:
    ways = TOPIC_META["links"]["ways"]
    assert len(ways) >= 6
    for _id, _tab, line in ways:
        assert "\n" not in line and chr(0x2014) not in line and line[0].isupper() and line.endswith(".")


def test_other_link_questions_keep_their_own_answer() -> None:
    reply = help_chat.offline_answer("What is a link type?", tab="graph")
    assert "Other ways" not in reply["content"]
    assert "Start a link" not in [b["label"] for b in reply["badges"]]


def test_the_model_is_given_the_graph_way_first_when_asked_from_the_graph() -> None:
    messages, _ = help_chat._prompt_for(ASKED, None, "graph", None)
    told = "\n".join(m["content"] for m in messages if m["role"] == "system").partition("Every way")[2]
    graph = next(line for _id, tab, line in TOPIC_META["links"]["ways"] if tab == "graph")
    editor = next(line for _id, tab, line in TOPIC_META["links"]["ways"] if tab == "notes")
    assert told.index(graph) < told.index(editor)


def test_the_guide_button_starts_link_mode_and_the_first_click_picks_the_source() -> None:
    assert 'link.start === "link"' in frontend_text("help-chat.js")
    assert 'linkSource === "pick"' in frontend_text("note-panels.js")
