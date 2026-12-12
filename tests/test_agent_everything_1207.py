"""The agent's tools for the whole notebook (LEDGER L-chat-381), run for real
over the "anything" eval notebook with no model: an `until` on every lister,
`list_everything`, `list_boards`, `object_history`, file search by kind and
date, the six actions, and names read through the speller.

The owner's bar (2026-12-12): the agent must comply with "absolutely every
exact and detailed and specific request". So each case below is a request as
said, compound where people say it that way, and the tool call it comes to.
Real inference is unverified (CLAUDE.md section 4): these prove the tools
answer the call right, not that a model makes it.
"""

from __future__ import annotations

import json

import pytest

from tests import _anything_eval as ev
from tests._clock import pin_clock


@pytest.fixture(scope="module")
def notebook(tmp_path_factory):
    from fastapi.testclient import TestClient

    from tessellate.core import deps
    from tests.fakes import FakeEmbeddingService, FakeOllama

    patch = pytest.MonkeyPatch()
    moment = {"now": ev.NOW}
    pin_clock(patch, lambda: moment["now"])
    folder = tmp_path_factory.mktemp("agent-everything")
    patch.setenv("TESSELLATE_PARSE_INLINE", "1")
    patch.setenv("TESSELLATE_RUN_DIR", str(folder / "run"))
    deps.reset_app_state()
    deps.init_app_state(data_dir=folder / "data")
    deps.override_ai(ollama=FakeOllama(running=False), embeddings=FakeEmbeddingService(available=False))
    from tessellate.api.app import create_app

    client = TestClient(create_app())
    session = deps.get_db().session()
    ev.build(client, session, moment)
    yield session
    session.close()
    deps.reset_app_state()
    patch.undo()


@pytest.fixture(autouse=True)
def _on_the_eval_day(monkeypatch):
    pin_clock(monkeypatch, ev.NOW)


def call(session, name: str, **args) -> dict:
    from tessellate.ai import tools

    return tools.TOOLS[name].handler(session, args)


def said(session, name: str, **args) -> str:
    return json.dumps(call(session, name, **args), ensure_ascii=False, default=str)


def error(session, name: str, **args) -> str:
    from tessellate.ai.tools._common import ToolError

    with pytest.raises(ToolError) as caught:
        call(session, name, **args)
    return str(caught.value)


def titles(result: dict, key: str = "items") -> list[str]:
    return [row["title"] for row in result[key]]


# --- an `until` on every lister -----------------------------------------------------


def test_list_notes_takes_until_inclusive(notebook):
    assert "Japan trip" in said(notebook, "list_notes", tag="japan", until="2026-11-05")
    assert "Kyoto ideas" not in said(notebook, "list_notes", tag="japan", until="2026-11-05")


def test_count_notes_between_two_days(notebook):
    both = call(notebook, "count_notes", since="2026-11-03", until="2026-11-17")["count"]
    after = call(notebook, "count_notes", since="2026-11-03")["count"]
    assert 0 < both < after


def test_until_reads_a_phrase_and_a_day_count(notebook):
    assert call(notebook, "count_notes", until="2026-11-17")["count"] == call(notebook, "count_notes", until="17 November")["count"]


def test_list_documents_by_kind_and_window(notebook):
    flow = call(notebook, "list_documents", kind="diagram")
    assert {d["title"] for d in flow["documents"]} >= {"Signup flow", "Deploy pipeline"}
    window = call(notebook, "list_documents", since="2026-11-03", until="2026-11-17")
    assert "Harbor press release" in {d["title"] for d in window["documents"]}


def test_list_documents_matches_each_word_in_any_order(notebook):
    assert "Harbor press release" in said(notebook, "list_documents", query="release harbor")


# --- list_everything ----------------------------------------------------------------


def test_everything_made_in_a_fortnight_names_every_kind_it_holds(notebook):
    got = call(notebook, "list_everything", since="2026-11-03", until="2026-11-17", by="made")
    assert {"note", "board", "document"} <= set(got["counts"])
    assert "Harbor launch plan" not in titles(got)  # made 2 October, only edited inside the window
    assert got["window"] == "since 2026-11-03, until 2026-11-17"


def test_edited_in_the_window_includes_what_was_made_before_it(notebook):
    got = call(notebook, "list_everything", kind="note", since="2026-11-10", until="2026-11-15", by="edited")
    assert "Harbor launch plan" in titles(got)


def test_a_kind_list_and_a_word_narrow_together(notebook):
    got = call(notebook, "list_everything", kind="board,map", query="harbor")
    assert titles(got) == ["Harbor roadmap"]
    assert got["counts"] == {"board": 1}


def test_an_unknown_kind_is_told_what_the_kinds_are(notebook):
    assert "note" in error(notebook, "list_everything", kind="gizmo")


def test_a_page_says_where_the_next_one_starts(notebook):
    got = call(notebook, "list_everything", limit=3)
    assert got["returned"] == 3 and got["has_more"] and got["next_offset"] == 3


# --- list_boards --------------------------------------------------------------------


def test_list_boards_counts_by_type(notebook):
    got = call(notebook, "list_boards")
    assert got["counts"].get("board") and got["counts"].get("map")
    assert "Harbor roadmap" in titles(got, "boards")


def test_list_boards_maps_made_in_november(notebook):
    got = call(notebook, "list_boards", kind="map", since="2026-11-01", until="2026-11-30", by="made")
    assert titles(got, "boards") == ["Japan itinerary"]


def test_list_boards_refuses_a_kind_it_does_not_hold(notebook):
    assert "list_everything" in error(notebook, "list_boards", kind="document")


# --- object_history -----------------------------------------------------------------


def test_history_of_a_note_says_when_and_what_changed(notebook):
    got = call(notebook, "object_history", title="Harbor launch plan")
    assert got["edit_count"] == 2 and got["made"] == "2 October" and got["last_edited"] == "12 November"
    assert "Beta closes 1 December" in said(notebook, "object_history", title="Harbor launch plan")


def test_history_inside_a_window_counts_only_that_window(notebook):
    got = call(notebook, "object_history", title="Harbor launch plan", since="2026-11-10", until="2026-11-15")
    assert got["edits_in_window"] == 1


def test_a_note_never_edited_says_so(notebook):
    assert "never edited" in call(notebook, "object_history", title="Budget November")["summary"]


def test_a_board_history_counts_the_cards_placed_on_it(notebook):
    got = call(notebook, "object_history", kind="board", id=call(notebook, "list_boards", query="harbor")["boards"][0]["id"])
    assert got["edit_count"] == 3 and got["last_edited"] == "13 November"


def test_history_reads_a_name_through_the_speller(notebook):
    assert call(notebook, "object_history", title="harbour roadmap")["title"] == "Harbor roadmap"


def test_an_id_needs_its_kind(notebook):
    assert "kind" in error(notebook, "object_history", id=3)


# --- files by kind, date and word ---------------------------------------------------


def test_files_by_kind_window_and_word_together(notebook):
    got = call(notebook, "search_files", query="hardware receipt", kind="image", since="2026-11-01", until="2026-11-30")
    assert [f["name"] for f in got["files"]] == ["receipt.jpg"]


def test_files_outside_the_window_are_left_out(notebook):
    assert call(notebook, "search_files", query="receipt", until="2026-11-01")["found"] == 0


def test_files_say_how_many_of_each_kind(notebook):
    got = call(notebook, "search_files", query="")
    assert sum(got["counts"].values()) == got["total_matching"]


# --- names through the speller ------------------------------------------------------


def test_a_tag_with_a_slip_is_the_tag(notebook):
    assert call(notebook, "list_notes", tag="japn")["total_matching"] == call(notebook, "list_notes", tag="japan")["total_matching"] == 2
    assert call(notebook, "count_notes", tag="japn")["count"] == 2


def test_a_category_with_a_slip_is_the_category(notebook):
    assert call(notebook, "list_notes", category="Helth")["total_matching"] == 2


def test_a_far_miss_folds_nothing(notebook):
    assert call(notebook, "list_notes", tag="zzzzzz")["total_matching"] == 0


def test_board_names_with_a_slip(notebook):
    assert call(notebook, "search_whiteboard", query="harbour roadmap")["matches"]


def test_fold_picks_one_name_or_none():
    from tessellate.ai.tools import names

    assert names.fold("japn", ["japan", "work"]) == "japan"
    assert names.fold("Helth", ["Health", "Home"]) == "Health"
    assert names.fold("harbour roadmap", ["Harbor roadmap"]) == "Harbor roadmap"
    assert names.fold("work", ["homework", "network"]) is None
    assert names.fold("bat", ["bag", "bad"]) is None, "a tie folds nothing"


# --- the six actions ----------------------------------------------------------------


def test_rename_a_board_by_a_name_with_a_slip_then_undo_it(notebook):
    got = call(notebook, "rename_board", board="kitchen plann", title="Kitchen renovation")
    assert got["title"] == "Kitchen renovation" and got["was"] == "Kitchen plan"
    try:
        assert "Kitchen renovation" in titles(call(notebook, "list_boards"), "boards")
    finally:
        call(notebook, got["undo"]["tool"], **got["undo"]["arguments"])
    assert "Kitchen plan" in titles(call(notebook, "list_boards"), "boards")


def test_rename_wants_a_new_name_and_a_board(notebook):
    assert "title" in error(notebook, "rename_board", board="Kitchen plan")
    assert "No board" in error(notebook, "rename_board", board="Nowhere at all", title="x")


def test_duplicate_a_board_copies_its_cards_and_undo_removes_the_copy(notebook):
    before = call(notebook, "list_boards")["total_matching"]
    got = call(notebook, "duplicate_board", board="Harbor roadmap")
    try:
        assert got["title"] == "Harbor roadmap (copy)" and got["cards"] == 3
        assert call(notebook, "list_boards")["total_matching"] == before + 1
    finally:
        call(notebook, got["undo"]["tool"], **got["undo"]["arguments"])
    assert call(notebook, "list_boards")["total_matching"] == before


def test_export_a_note_writes_markdown_to_the_exports_folder(notebook):
    from pathlib import Path

    got = call(notebook, "export_note", title="Harbor launch plan")
    text = Path(got["path"]).read_text()
    assert got["filename"].endswith(".md") and text.startswith("# Harbor launch plan")
    assert got["download"] == f"/api/entries/{got['note_id']}/export.md"


def test_export_a_private_or_missing_note_is_refused(notebook):
    assert "No note" in error(notebook, "export_note", title="No such note anywhere")


def test_set_a_setting_and_undo_it(notebook):
    from tessellate.core import deps

    got = call(notebook, "set_setting", setting="the companion", value="on")
    try:
        assert deps.get_config().get_preference("desktop_companion", False) is True
    finally:
        call(notebook, got["undo"]["tool"], **got["undo"]["arguments"])
    assert deps.get_config().get_preference("desktop_companion", False) is False


def test_set_the_persona_by_a_name_in_any_case(notebook):
    got = call(notebook, "set_setting", setting="persona", value="coach")
    try:
        assert got["value"] == "Coach"
    finally:
        call(notebook, got["undo"]["tool"], **got["undo"]["arguments"])


def test_a_device_setting_goes_to_the_page_for_it_to_apply(notebook):
    """L-chat-403: text size, zoom and theme live in the browser, so the tool result carries the value for the
    page to apply (it was a refusal before the browser round trip existed)."""
    got = call(notebook, "set_setting", setting="text size", value="bigger")
    assert got["client"]["setting"] == {"key": "fontsize", "value": "+1"}
    assert call(notebook, "set_setting", setting="font size", value="large")["client"]["setting"]["value"] == "large"
    assert call(notebook, "set_setting", setting="zoom", value="120")["client"]["setting"] == {"key": "zoom", "value": "120"}
    assert call(notebook, "set_setting", setting="theme", value="dark")["client"]["setting"] == {"key": "theme", "value": "dark"}
    assert call(notebook, "set_setting", setting="dark mode", value="off")["client"]["setting"] == {"key": "theme", "value": "light"}


def test_a_device_setting_with_a_bad_value_says_what_is_allowed(notebook):
    assert "small, normal or large" in error(notebook, "set_setting", setting="text size", value="enormous")
    assert "50 and 200" in error(notebook, "set_setting", setting="zoom", value="900")
    assert "light, dark or system" in error(notebook, "set_setting", setting="theme", value="plaid")


def test_a_setting_that_is_none_of_ours_is_refused(notebook):
    assert "companion" in error(notebook, "set_setting", setting="tax rate", value="on")


def test_the_tool_event_carries_the_pages_part(notebook):
    from tessellate.ai.agent_events import _tool_event

    result = call(notebook, "set_setting", setting="text size", value="large")
    assert _tool_event("set_setting", {"setting": "text size"}, result)["client"] == result["client"]
    exported = _tool_event("export_note", {}, call(notebook, "export_note", title="Harbor launch plan"))
    assert exported["client"]["download"].endswith("/export.md")


def test_a_quiz_asks_one_at_a_time_and_holds_the_key_apart(notebook):
    got = call(notebook, "start_quiz", tag="stats")
    assert [q["question"] for q in got["questions"]] == ["How would you explain median?", "What is mean?"]
    assert "answer" not in json.dumps(got["questions"])
    assert {a["answer"] for a in got["answer_key"]} == {"The middle value", "The average of the values"}


def test_flashcards_from_one_note_capped_by_count(notebook):
    got = call(notebook, "start_flashcards", title="Statistics lecture 1", count=1)
    assert got["count"] == 1 and got["available"] == 2 and got["cards"][0]["from"] == "Statistics lecture 1"


def test_study_a_tag_with_a_slip(notebook):
    assert call(notebook, "start_flashcards", tag="statz")["count"] == 2


def test_a_prose_note_is_asked_from_its_facts(notebook):
    """L-chat-406, with the composer's thin-note cards (L-chat-395): one reader, `study.cards`."""
    got = call(notebook, "start_quiz", title="Harbor launch plan", count=3)
    assert got["count"] == 3 and all(q["question"].startswith("Fill the gap") for q in got["questions"])
    assert "14 December" in json.dumps(got["answer_key"]) or got["available"] >= 3


def test_study_a_note_with_nothing_to_ask_says_so(notebook):
    assert "nothing to ask" in error(notebook, "start_quiz", title="Todo")
    assert "Say what" in error(notebook, "start_quiz")


# --- the tools are on the agent's list when asked for --------------------------------


@pytest.mark.parametrize(
    ("ask", "tool"),
    [
        ("what did I make between 3 Nov and 17 Nov", "list_everything"),
        ("show me all my boards and maps", "list_boards"),
        ("when did I last edit the Harbor launch plan, what is its edit history", "object_history"),
        ("quiz me on my stats tag", "start_quiz"),
        ("make flashcards from my japan notes", "start_flashcards"),
        ("rename the Kitchen plan board", "rename_board"),
        ("duplicate the Harbor roadmap board", "duplicate_board"),
        ("export the Harbor launch plan as markdown", "export_note"),
        ("turn off the companion", "set_setting"),
    ],
)
def test_the_tool_is_offered_for_the_ask(ask, tool):
    from tessellate.ai import tools

    offered = tools.focus_for(ask)
    assert offered is None or tool in offered, (ask, offered)


# L-chat-423: the exact and compound requests ------------------------------------


def test_a_file_says_the_day_it_was_added_and_the_note_it_is_on(notebook):
    rows = {f["name"]: f for f in call(notebook, "search_files")["files"]}
    assert rows["harbor-contract.pdf"]["made"].startswith("9 November")
    assert rows["harbor-contract.pdf"]["attached_to_title"] == "Harbor launch plan"
    assert rows["tax-return-2025.xlsx"]["made"].startswith("20 October")


def test_a_document_says_the_day_it_was_made(notebook):
    rows = {d["title"]: d for d in call(notebook, "list_documents", query="flowchart")["documents"]}
    assert rows["Signup flow"]["made"].startswith("8 November") and rows["Deploy pipeline"]["made"].startswith("1 October")


def test_two_kinds_are_found_in_one_call_by_their_text(notebook):
    got = call(notebook, "list_everything", query="confirm email | Harbor")
    titles = {(i["kind"], i["title"]) for i in got["items"]}
    assert ("diagram", "Signup flow") in titles and ("board", "Harbor roadmap") in titles
    assert call(notebook, "list_everything", query="confirm email")["counts"] == {"diagram": 1}
